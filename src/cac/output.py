"""Structured evaluator output in the dataset's own schema (VIOLATION / COMPLIANT / INSUFFICIENT_EVIDENCE)."""
from __future__ import annotations

VERDICT_MAP = {"violation": "VIOLATION", "compliant": "COMPLIANT",
               "needs_review": "INSUFFICIENT_EVIDENCE", "unverifiable": "INSUFFICIENT_EVIDENCE"}


def overall_status(findings: list[dict]) -> str:
    live = [f for f in findings if f.get("review_status") != "rejected"]
    if any(f["verdict"] == "violation" for f in live):
        return "NON_COMPLIANT"
    if any(f["verdict"] in ("needs_review", "unverifiable") and f["severity"] in ("high", "critical") for f in live):
        return "INSUFFICIENT_EVIDENCE"
    return "COMPLIANT"


def recommended_action(status: str, hitl_required: bool, band: str) -> str:
    if status == "NON_COMPLIANT":
        return "MANUAL_REVIEW_AND_ESCALATION" if band in ("high", "critical") else "MANUAL_REVIEW"
    if status == "INSUFFICIENT_EVIDENCE":
        return "MANUAL_REVIEW"
    return "NO_ACTION"


def to_structured(report: dict, *, awaiting_review: bool = False, pending: list | None = None) -> dict:
    fs = report["findings"]
    status = overall_status(fs)
    return {
        "call_id": report["call_id"], "call_date": report["call_date"], "entity_type": report["entity_type"],
        "overall_status": status, "risk_score": report["risk_score"], "risk_band": report["risk_band"],
        "recommended_action": recommended_action(status, any(f["needs_hitl"] for f in fs), report["risk_band"]),
        "hitl": {"required": any(f["needs_hitl"] for f in fs), "awaiting_review": awaiting_review,
                 "pending": pending or [], "decisions": [
                     {"claim_id": f["claim_id"], "status": f["review_status"], "note": f["reviewer_note"]}
                     for f in fs if f["review_status"] not in ("not_required", "pending")]},
        "annotations": [{
            "timestamp": f["ts"], "category": f["claim_type"], "verdict": VERDICT_MAP[f["verdict"]],
            "severity": f["severity"].upper(), "confidence": f["confidence"], "evidence": f["claim_text"],
            "reason": f["rationale"],
            "regulatory_reference": [f"{e['doc_number']} para {e['paragraph']}" + ("" if e["in_force"] else f" (effective {e['effective_from']})")
                                     for e in f["evidence"]],
            "rule_ids": [e["rule_id"] for e in f["evidence"]], "notices": f["notices"], "review_status": f["review_status"],
        } for f in fs],
        "skipped_checks": report["summary"].get("skipped_checks", []),
        "summary": report["summary"], "run": report["run"],
    }


def preview_from_state(values: dict) -> dict:
    """Structured view of an in-flight (paused) run, built from the graph state."""
    call = values["call"]
    report = {"call_id": call["call_id"], "call_date": call["call_date"], "entity_type": call["entity_type"],
              "risk_score": values.get("risk_score", 0), "risk_band": values.get("risk_band", "low"),
              "findings": values["findings"], "summary": {"skipped_checks": values.get("skipped_checks", [])}, "run": {"timings_ms": values.get("timings", {})}}
    return to_structured(report, awaiting_review=True)
