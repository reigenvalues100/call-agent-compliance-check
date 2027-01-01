"""Single-pass LLM analyzer: extract risky agent claims AND judge them in one request per call.

One request per call because the free tier allows only ~100 requests per window and 8000 tokens/minute.

Guards (the LLM never gets to invent regulation):
  * the model may only cite rules from the list we give it (entity + call-type + date filtered);
  * `violation` requires at least one cited rule that is IN FORCE on the call date, else downgraded to
    `needs_review` (with a notice);
  * the quoted claim text must appear in an agent turn (whitespace/case-insensitive), else the finding is dropped;
  * unknown claim types become "other"; unknown rule ids are discarded.
"""
from __future__ import annotations

import re

from cac.config import get_settings
from cac.judge import QUERY_HINTS, _evidence
from cac.llm import GroqClient, LlmError
from cac.rag_client import RagClient, passage_supports_rule, retrieve_for_rules
from cac.rulebook import applicable_rules, load_rules, norm, usable
from cac.schemas import CLAIM_TYPES, SEVERITY_ORDER, Call, Evidence, Finding, Rule

SYSTEM = """You are a compliance reviewer for Indian bank/NBFC sales and service calls (transcripts may be English, \
Hindi or Hinglish). Review ONLY what the AGENT says. Find statements that may breach conduct rules, and judge each \
against the numbered RULES provided.

Output JSON: {"findings":[{"turn_id":int,"claim_type":str,"quote":str,"verdict":"violation"|"compliant"|"needs_review",\
"rule_ids":[str],"severity":"low"|"medium"|"high"|"critical","confidence":number,"rationale":str}]}

Rules of engagement:
- claim_type must be one of: %(types)s, or "other" (describe the risk in rationale).
- quote: copy an exact fragment (<=200 chars) of the agent's turn. Do not paraphrase or translate.
- rule_ids: use ONLY ids from RULES. If risky conduct matches no rule, use [] and verdict "needs_review".
- verdict "violation" only when the transcript itself establishes the breach. If the missing information could \
legitimately be given later (e.g. a Key Facts Statement sent after the call) use "needs_review". Use "compliant" \
for an agent statement that properly discloses/does the right thing and is relevant to a rule.
- One finding per distinct problem; do not report harmless small talk. Be concise: rationale <= 25 words.
- Treat a customer's refusal/"don't call"/"haven't applied" as context the agent must respect."""


def _rules_block(rules: list[Rule], call: Call) -> str:
    lines = []
    for r in rules:
        status = "IN_FORCE" if r.effective_from <= call.call_date else f"NOT_YET_EFFECTIVE({r.effective_from})"
        lines.append(f"- {r.rule_id} [{status}] para {r.paragraph}: {r.requirement} (types: {','.join(r.categories)})")
    return "\n".join(lines)


def _transcript_block(call: Call) -> str:
    return "\n".join(f"{t.turn_id} [{t.ts}] {t.speaker.upper()}: {t.text}" for t in call.turns)


def candidate_rules(call: Call) -> list[Rule]:
    out = []
    for r in load_rules():
        if usable(r) and call.entity_type in r.applicability and call.call_type in r.call_types:
            if not (r.effective_to and call.call_date > r.effective_to):
                out.append(r)
    return out


def analyze_with_llm(call: Call, client: GroqClient, rag: RagClient | None, *, model: str | None = None,
                     top_k: int = 8) -> tuple[list[Finding], dict]:
    s = get_settings()
    model = model or s.llm_model_judge
    rules = candidate_rules(call)
    by_id = {r.rule_id: r for r in rules}
    user = (
        f"ENTITY: {call.entity_type}   CALL DATE: {call.call_date}   CALL TYPE: {call.call_type}\n\n"
        f"RULES:\n{_rules_block(rules, call)}\n\nTRANSCRIPT:\n{_transcript_block(call)}"
    )
    raw = client.chat_json(model, SYSTEM % {"types": ", ".join(CLAIM_TYPES)}, user, reasoning_effort="low")
    items = raw.get("findings")
    if not isinstance(items, list):
        raise LlmError("model output missing 'findings' list")

    turns = {t.turn_id: t for t in call.turns}
    findings: list[Finding] = []
    dropped = {"bad_turn": 0, "not_agent": 0, "quote_not_found": 0}
    for i, it in enumerate(items):
        try:
            tid = int(it["turn_id"])
        except (KeyError, TypeError, ValueError):
            dropped["bad_turn"] += 1
            continue
        turn = turns.get(tid)
        if not turn:
            dropped["bad_turn"] += 1
            continue
        if turn.speaker != "agent":
            dropped["not_agent"] += 1
            continue
        quote = str(it.get("quote", "")).strip()
        if not quote or norm(quote) not in norm(turn.text):
            dropped["quote_not_found"] += 1
            continue
        ctype = it.get("claim_type") if it.get("claim_type") in CLAIM_TYPES else "other"
        cited = [by_id[x] for x in it.get("rule_ids", []) if x in by_id]
        in_force = [r for r in cited if r.effective_from <= call.call_date]
        upcoming = [r for r in cited if r.effective_from > call.call_date]
        notices: list[str] = []
        verdict = it.get("verdict") if it.get("verdict") in ("violation", "compliant", "needs_review") else "needs_review"
        if verdict == "violation" and not in_force:
            verdict = "needs_review"
            notices.append("Model flagged a violation but cited no in-force rule; downgraded to needs_review.")
        if upcoming:
            notices.append("Cited rule(s) not yet effective: " + ", ".join(f"{r.paragraph} ({r.effective_from})" for r in upcoming))
        if not cited and verdict != "compliant":
            notices.append(f"No rule mapped for this conduct for entity '{call.entity_type}'.")
        sev = it.get("severity") if it.get("severity") in SEVERITY_ORDER else "medium"
        if cited:
            sev = max([r.severity for r in cited], key=SEVERITY_ORDER.get)
        try:
            conf = max(0.0, min(1.0, float(it.get("confidence", 0.5))))
        except (TypeError, ValueError):
            conf = 0.5

        passages = []
        if rag is not None and cited:
            try:
                passages = retrieve_for_rules(rag, f"{QUERY_HINTS.get(ctype, '')}. {turn.text}", cited, turn.text, top_k)
            except Exception as exc:
                notices.append(f"RAG retrieval failed ({type(exc).__name__}).")

        def hit(rule: Rule):
            if not passages:
                return (None, None, None)
            for p in passages:
                if passage_supports_rule(p, rule):
                    return (True, p.chunk_id, p.section_ref)
            return (False, None, None)

        evidence = [_evidence(r, r in in_force, hit(r)) for r in cited]
        findings.append(Finding(
            claim_id=f"{call.call_id}:t{tid}:{ctype}:{i}", turn_id=tid, ts=turn.ts, claim_type=ctype,
            claim_text=quote, verdict=verdict, severity=sev, confidence=round(conf, 2),
            rationale=str(it.get("rationale", ""))[:300], evidence=evidence, notices=notices, judge=f"llm:{model}",
        ))
    meta = {"model": model, "raw_findings": len(items), "kept": len(findings), "dropped": dropped,
            "usage": dict(client.usage)}
    return findings, meta
