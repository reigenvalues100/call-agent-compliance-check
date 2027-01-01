"""CLI:  python -m cac.run data/transcripts/call_001.txt --entity commercial_bank --call-date 2027-01-15"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from langgraph.types import Command

from cac.config import ROOT, get_settings
from cac.graph import build_graph
from cac.llm import GroqClient
from cac.rag_client import HttpRagClient, NullRagClient
from cac.transcript import load_transcript_file


def _make_rag(offline: bool):
    if offline:
        return NullRagClient()
    try:
        rag = HttpRagClient(get_settings().rag_url)
        rag.health()
        return rag
    except Exception as exc:
        print(f"[warn] RAG service unreachable ({type(exc).__name__}); running offline.", file=sys.stderr)
        return NullRagClient()


def analyze_call(call, *, offline: bool, review: str, thread: str | None = None, rag=None,
                 llm: bool = False, llm_client=None, llm_model: str | None = None) -> dict:
    """Run the LangGraph pipeline on a parsed Call and return the report dict (auto-resolving HITL per `review`)."""
    if rag is None:
        rag = _make_rag(offline)
    if llm and llm_client is None:
        st = get_settings()
        llm_client = GroqClient(st.groq_api_key, st.cache_dir, tpm_budget=st.llm_tpm_budget)
    app = build_graph(rag, offline=offline, review=review != "none",
                      llm_client=llm_client if llm else None, llm_model=llm_model)
    cfg = {"configurable": {"thread_id": thread or call.call_id}}
    out = app.invoke({"call": call.model_dump(mode="json")}, cfg)
    while "__interrupt__" in out:
        payload = out["__interrupt__"][0].value
        decisions = {}
        for p in payload["pending"]:
            if review == "auto":
                decisions[p["claim_id"]] = {"action": "approve", "note": "auto-approved (demo)"}
            else:
                print(f"\n[{p['ts']}] {p['claim_type']} | {p['verdict']} | {p['severity']}\n  {p['claim_text']}\n  {p['rationale']}")
                a = input("  (a)pprove / (r)eject / (e)dit-to-compliant ? ").strip().lower()[:1] or "a"
                decisions[p["claim_id"]] = {"action": {"a": "approve", "r": "reject", "e": "edit"}.get(a, "approve"),
                                            "verdict": "compliant" if a == "e" else None}
        out = app.invoke(Command(resume=decisions), cfg)
    return out["report"]


def analyze(path: str, *, entity: str, call_date: date, offline: bool, review: str, thread: str | None = None,
            start_time: str | None = None, rag=None, llm: bool = False, llm_client=None, llm_model: str | None = None) -> dict:
    call = load_transcript_file(path, call_date=call_date, entity_type=entity, start_time=start_time)
    return analyze_call(call, offline=offline, review=review, thread=thread, rag=rag,
                        llm=llm, llm_client=llm_client, llm_model=llm_model)


def print_report(rep: dict) -> None:
    print(f"\n=== {rep['call_id']} | entity={rep['entity_type']} | call_date={rep['call_date']} ===")
    print(f"Risk score: {rep['risk_score']}/100 ({rep['risk_band']})   verdicts: {rep['summary']['verdicts']}")
    print(f"PII items masked: {rep['summary']['pii_items_masked']}   RAG hit-rate (in-force rules): "
          f"{rep['summary']['in_force_rule_retrieval_hit_rate']}   judge: {rep['run']['judge']}")
    if rep["run"].get("llm_error"):
        print(f"[warn] LLM failed, used rules fallback: {rep['run']['llm_error']}")
    if rep["run"].get("llm"):
        m = rep["run"]["llm"]
        print(f"LLM: {m['model']} kept {m['kept']}/{m['raw_findings']} findings, dropped {m['dropped']}, "
              f"tokens in/out {m['usage']['prompt_tokens']}/{m['usage']['completion_tokens']}")
    for f in rep["findings"]:
        print(f"\n[{f['ts']}] {f['claim_type']:<18} {f['verdict']:<13} {f['severity']:<8} conf={f['confidence']} review={f['review_status']}")
        print(f"   \"{f['claim_text'][:110]}\"")
        print(f"   why: {f['rationale']}")
        for e in f["evidence"]:
            tag = "IN FORCE" if e["in_force"] else f"from {e['effective_from']}"
            r = {True: "retrieved", False: "NOT retrieved", None: "n/a"}[e["retrieved"]]
            print(f"   - {e['paragraph']} ({e['doc_number']}, {tag}, RAG: {r})")
        for n in f["notices"]:
            print(f"   ! {n}")
    print(f"\n{rep['summary']['disclaimer']}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("--entity", default="commercial_bank", choices=["commercial_bank", "nbfc"])
    ap.add_argument("--call-date", default=str(date.today()))
    ap.add_argument("--start-time", default=None, help="HH:MM local call start, for the calling-hours rule")
    ap.add_argument("--offline", action="store_true", help="skip the RAG service")
    ap.add_argument("--review", default="auto", choices=["auto", "interactive", "none"])
    ap.add_argument("--llm", action="store_true", help="use Groq single-pass analyzer (falls back to rules on failure)")
    ap.add_argument("--model", default=None)
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args()
    rep = analyze(a.transcript, entity=a.entity, call_date=date.fromisoformat(a.call_date),
                  offline=a.offline, review=a.review, start_time=a.start_time, llm=a.llm, llm_model=a.model)
    print_report(rep)
    out = Path(a.json_out) if a.json_out else ROOT / "runs" / f"{rep['call_id']}_{a.entity}_{a.call_date}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"JSON report: {out}")


if __name__ == "__main__":
    main()
