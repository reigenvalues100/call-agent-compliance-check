"""Evaluate the text pipeline against labelled transcripts (REQ EV-6 / EV-8, first cut).

    python -m evaluation.run_text_eval [--offline]

Metrics (claim level, keyed by (turn_id, claim_type)):
  claim precision / recall / F1         - did we find the labelled claims, and nothing extra?
  verdict accuracy on matched claims    - verdict agrees with label
  rule recall on matched claims         - labelled rules appear in the finding's evidence
  rag hit-rate (in-force rules)         - did retrieval surface the rule's passage? (RAG-backed runs only)
With one labelled call these numbers are a smoke test, not a benchmark.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from cac.config import ROOT
from cac.run import analyze

ENTITY = "commercial_bank"
CALL_DATE = date(2027, 1, 15)  # labels assume the 2026 amendment is in force


def evaluate(label_file: Path, offline: bool) -> dict:
    labels = json.loads(label_file.read_text(encoding="utf-8"))
    tpath = ROOT / "data" / "transcripts" / f"{labels['call_id']}.txt"
    rep = analyze(str(tpath), entity=ENTITY, call_date=CALL_DATE, offline=offline, review="auto")
    exp = {(e["turn_id"], e["claim_type"]): e for e in labels["expected"]}
    got = {(f["turn_id"], f["claim_type"]): f for f in rep["findings"]}
    tp = set(exp) & set(got)
    fp, fn = set(got) - set(exp), set(exp) - set(got)
    p = len(tp) / (len(tp) + len(fp)) if got else 0.0
    r = len(tp) / (len(tp) + len(fn)) if exp else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    verdict_ok = sum(got[k]["verdict"] == exp[k]["verdict"] for k in tp)
    rules_total = sum(len(exp[k]["rules"]) for k in tp)
    rules_hit = sum(
        len(set(exp[k]["rules"]) & {e["rule_id"] for e in got[k]["evidence"] if e["in_force"]}) for k in tp
    )
    return {
        "call_id": labels["call_id"], "expected": len(exp), "found": len(got),
        "claim_precision": round(p, 3), "claim_recall": round(r, 3), "claim_f1": round(f1, 3),
        "verdict_accuracy_on_matched": round(verdict_ok / len(tp), 3) if tp else None,
        "rule_recall_on_matched": round(rules_hit / rules_total, 3) if rules_total else None,
        "rag_hit_rate_in_force": rep["summary"]["in_force_rule_retrieval_hit_rate"],
        "risk": f"{rep['risk_score']} ({rep['risk_band']})",
        "missed": sorted(fn), "extra": sorted(fp),
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    for lf in sorted((ROOT / "data" / "labels").glob("*.json")):
        print(json.dumps(evaluate(lf, a.offline), indent=2))


if __name__ == "__main__":
    main()
