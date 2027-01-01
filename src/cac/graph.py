"""LangGraph workflow (REQ W-1..W-7):

    mask_pii -> extract_claims -> judge -> score -> (hitl | report)

`hitl` pauses via langgraph `interrupt` until a reviewer decision arrives (resume with Command(resume=...)).
State holds plain dicts so any checkpointer can serialise it.
"""
from __future__ import annotations

import time
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from cac.claims import extract_claims
from cac.judge import RulesJudge
from cac.llm_analyzer import analyze_with_llm
from cac.pii import mask_call
from cac.rag_client import NullRagClient, RagClient
from cac.risk import needs_hitl, number_matches, risk_score, within_window
from cac.rulebook import applicable_metadata_rules, applicable_rules, required_call_data
from cac.schemas import Call, Claim, Evidence, Finding, Report


class State(TypedDict, total=False):
    call: dict
    pii_removed: list
    claims: list
    findings: list
    risk_score: int
    risk_band: str
    reviews: dict
    llm_findings: list
    llm_meta: dict
    llm_error: str
    report: dict
    timings: dict
    skipped_checks: list


def build_graph(rag: RagClient | None = None, *, offline: bool = False, checkpointer: Any = None, review: bool = True,
                llm_client: Any = None, llm_model: str | None = None):
    rag = rag or NullRagClient()
    judge = RulesJudge(rag, offline=offline or isinstance(rag, NullRagClient))

    def _timed(state: State, name: str, t0: float) -> dict:
        t = dict(state.get("timings", {}))
        t[name] = round((time.perf_counter() - t0) * 1000, 2)
        return t

    def mask_pii(state: State) -> dict:
        t0 = time.perf_counter()
        masked, removed = mask_call(Call(**state["call"]))
        return {"call": masked.model_dump(mode="json"), "pii_removed": removed,
                "timings": _timed(state, "mask_pii", t0)}

    def extract(state: State) -> dict:
        t0 = time.perf_counter()
        call = Call(**state["call"])
        if llm_client is not None:
            try:
                fs, meta = analyze_with_llm(call, llm_client, None if offline else rag, model=llm_model)
                return {"llm_findings": [f.model_dump(mode="json") for f in fs],
                        "claims": [{"claim_id": f.claim_id, "turn_id": f.turn_id} for f in fs],
                        "llm_meta": meta, "timings": _timed(state, "llm_analyze", t0)}
            except Exception as exc:  # LLM down / bad output: fall back to the deterministic path
                fallback = {"llm_error": f"{type(exc).__name__}: {exc}"}
        else:
            fallback = {}
        claims = extract_claims(call)
        return {"claims": [c.model_dump(mode="json") for c in claims], "timings": _timed(state, "extract", t0), **fallback}

    def judge_node(state: State) -> dict:
        t0 = time.perf_counter()
        call = Call(**state["call"])
        ts = {t.turn_id: t.ts for t in call.turns}
        if state.get("llm_findings") is not None:
            findings = [Finding(**f) for f in state["llm_findings"]]
        else:
            findings = [judge.judge(call, Claim(**c), ts[c["turn_id"]]) for c in state["claims"]]
        # deterministic metadata rule: calling hours. Every applicable calling_hours rule carries its own time window
        # (RBI 85N(4) 09-19 for sales, RBI recovery 08-19 for collections, TRAI promotional 10-21).
        if call.start_time:   # the deterministic start-time check is authoritative; transcript-text guesses about hours are dropped
            findings = [f for f in findings if f.claim_type != "calling_hours"]
        in_force, upcoming = applicable_rules(call, "calling_hours")
        candidates = [(r, r in in_force) for r in in_force + upcoming if r.time_window]
        broken = [(r, live) for r, live in candidates if within_window(call.start_time, r.time_window) is False]
        if broken:
            live_rules = [r for r, live in broken if live]
            findings.append(Finding(
                claim_id=f"{call.call_id}:meta:calling_hours", turn_id=0, ts="00:00",
                claim_type="calling_hours", claim_text=f"Call placed at {call.start_time}",
                verdict="violation" if live_rules else "needs_review",
                severity=max((r.severity for r, _ in broken), key=lambda s: ["low", "medium", "high", "critical"].index(s)),
                confidence=0.9,
                rationale="Call start time " + str(call.start_time) + " is outside the permitted window of "
                          + "; ".join(f"{r.regulator} {r.paragraph} ({r.time_window[0]}-{r.time_window[1]})" for r, _ in broken)
                          + ", with no recorded customer request.",
                evidence=[Evidence(rule_id=r.rule_id, doc_number=r.doc_number, paragraph=r.paragraph,
                                   quote=r.source_quote, in_force=live, effective_from=r.effective_from)
                          for r, live in broken],
                judge="metadata"))
        # numbering-series rules (TRAI 140 for promotional calls, 1600 for service/transactional): need the calling number
        wrong_series = [r for r in applicable_metadata_rules(call)
                        if r.number_prefixes and call.caller_number and not number_matches(call.caller_number, r.number_prefixes)]
        if wrong_series:
            findings.append(Finding(
                claim_id=f"{call.call_id}:meta:calling_number", turn_id=0, ts="00:00",
                claim_type="calling_number", claim_text=f"Call placed from {call.caller_number}",
                verdict="violation", severity=max((r.severity for r in wrong_series), key=lambda s: ["low", "medium", "high", "critical"].index(s)),
                confidence=0.9,
                rationale="Calling number " + str(call.caller_number) + " is not in the required series: "
                          + "; ".join(f"{r.regulator} {r.paragraph} ({'/'.join(r.number_prefixes)}xx)" for r in wrong_series) + ".",
                evidence=[Evidence(rule_id=r.rule_id, doc_number=r.doc_number, paragraph=r.paragraph, quote=r.source_quote,
                                   in_force=True, effective_from=r.effective_from) for r in wrong_series],
                judge="metadata"))
        # checks that could not run because the call data was not supplied (listed, never silently dropped)
        have = {"call start time": call.start_time, "calling number": call.caller_number}
        skipped = [{"rule_id": r.rule_id, "regulator": r.regulator, "paragraph": r.paragraph, "needs": required_call_data(r)}
                   for r in applicable_metadata_rules(call) if required_call_data(r) and not have.get(required_call_data(r))]
        for f in findings:
            f.needs_hitl = needs_hitl(f)
            f.review_status = "pending" if f.needs_hitl else "not_required"
        return {"findings": [f.model_dump(mode="json") for f in findings], "skipped_checks": skipped,
                "timings": _timed(state, "judge", t0)}

    def score(state: State) -> dict:
        t0 = time.perf_counter()
        fs = [Finding(**f) for f in state["findings"]]
        s, band = risk_score(fs)
        return {"risk_score": s, "risk_band": band, "timings": _timed(state, "score", t0)}

    def route(state: State) -> str:
        pending = any(f["review_status"] == "pending" for f in state["findings"])
        return "hitl" if (pending and review) else "report"

    def hitl(state: State) -> dict:
        pending = [f for f in state["findings"] if f["review_status"] == "pending"]
        decisions = interrupt({
            "message": "Human review required",
            "pending": [{k: f[k] for k in ("claim_id", "ts", "claim_type", "verdict", "severity", "confidence", "claim_text", "rationale")}
                        for f in pending],
        })
        findings = []
        for f in state["findings"]:
            d = decisions.get(f["claim_id"]) if f["review_status"] == "pending" else None
            if d:
                action = d.get("action", "approve")
                f = {**f, "review_status": {"approve": "approved", "edit": "edited", "reject": "rejected"}[action],
                     "reviewer_note": d.get("note", "")}
                if action == "edit" and d.get("verdict"):
                    f["verdict"] = d["verdict"]
            findings.append(f)
        return {"findings": findings, "reviews": decisions}

    def report(state: State) -> dict:
        call = Call(**state["call"])
        fs = [Finding(**f) for f in state["findings"]]
        s, band = risk_score(fs)
        by_verdict: dict[str, int] = {}
        for f in fs:
            by_verdict[f.verdict] = by_verdict.get(f.verdict, 0) + 1
        retrieved = [e.retrieved for f in fs for e in f.evidence if e.in_force and e.retrieved is not None]
        rep = Report(
            call_id=call.call_id, call_date=call.call_date, entity_type=call.entity_type,
            risk_score=s, risk_band=band, findings=fs,
            summary={
                "turns": len(call.turns), "claims": len(state["claims"]), "verdicts": by_verdict,
                "pii_items_masked": len(state.get("pii_removed", [])),
                "in_force_rule_retrieval_hit_rate": (round(sum(retrieved) / len(retrieved), 3) if retrieved else None),
                "skipped_checks": state.get("skipped_checks", []),
                "disclaimer": "Decision support only; not legal advice. Covers the RBI, TRAI and DPDP rules in the rulebook only.",
            },
            run={"timings_ms": state.get("timings", {}), "offline": judge.offline,
                 "judge": "llm" if state.get("llm_findings") is not None else judge.name,
                 "llm": state.get("llm_meta"), "llm_error": state.get("llm_error")},
        )
        return {"report": rep.model_dump(mode="json")}

    g = StateGraph(State)
    for name, fn in [("mask_pii", mask_pii), ("extract", extract), ("judge", judge_node),
                     ("score", score), ("hitl", hitl), ("report", report)]:
        g.add_node(name, fn)
    g.add_edge(START, "mask_pii")
    g.add_edge("mask_pii", "extract")
    g.add_edge("extract", "judge")
    g.add_edge("judge", "score")
    g.add_conditional_edges("score", route, {"hitl": "hitl", "report": "report"})
    g.add_edge("hitl", "report")
    g.add_edge("report", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())
