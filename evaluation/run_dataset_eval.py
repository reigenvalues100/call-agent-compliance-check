"""Evaluate the pipeline on the 100-call synthetic dataset in ./transcripts (taxonomy-independent).

    python -m evaluation.run_dataset_eval [--scope outbound_sales|all] [--entity-default nbfc]

Metrics
  call level : predicted NON_COMPLIANT (any violation, or high/critical needs_review = "flagged")
               vs the dataset's overall_status; precision / recall / F1 / accuracy.
  turn level : annotated VIOLATION timestamps matched by a flagged finding on the same turn (+-1 s).
               Recall only - unannotated flagged turns are not counted as false positives because the
               annotations are sparse (per-call violation highlights, not exhaustive).
Reported separately for English and Hinglish: the offline rules are English-only by design.

Caveats: labels are synthetic and were not human-verified; their `regulatory_reference` is illustrative.
Calls are judged as of 2027-01-15 (bank amendment in force), an assumption.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import date

from cac.config import ROOT
from cac.run import analyze

DATA = ROOT / "transcripts"
BANK_TYPES = {"Commercial Bank", "Small Finance / Payments Bank"}


def entity_for(institution_type: str) -> str:
    return "commercial_bank" if institution_type in BANK_TYPES else "nbfc"


def ts_to_s(ts: str) -> int:
    parts = [int(x) for x in ts.split(":")]
    return parts[0] * 60 + parts[1] if len(parts) == 2 else parts[0] * 3600 + parts[1] * 60 + parts[2]


def flagged(f: dict) -> bool:
    return f["verdict"] == "violation" or (f["verdict"] == "needs_review" and f["severity"] in ("high", "critical"))


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", default="outbound_sales", choices=["outbound_sales", "all"])
    ap.add_argument("--call-date", default="2027-01-15")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--split", default="all", choices=["dev", "test", "all"],
                    help="deterministic split of the selected calls: every 3rd call (by id) is DEV, rest TEST. "
                         "Tune on dev only; report test once.")
    ap.add_argument("--llm", action="store_true", help="Groq single-pass analyzer instead of keyword rules")
    ap.add_argument("--model", default=None)
    a = ap.parse_args()

    llm_client = None
    if a.llm:
        from cac.config import get_settings
        from cac.llm import GroqClient
        st = get_settings()
        llm_client = GroqClient(st.groq_api_key, st.cache_dir, tpm_budget=st.llm_tpm_budget)
    files = sorted((DATA / "annotations").glob("CALL_*.json"))
    if a.limit:
        files = files[: a.limit]
    selected = []
    for f in files:
        meta = json.loads(f.read_text(encoding="utf-8"))
        if a.scope == "outbound_sales" and meta["call_type"] != "Outbound Sales":
            continue
        selected.append((f, meta))
    if a.split != "all":
        selected = [x for i, x in enumerate(selected) if (i % 3 == 0) == (a.split == "dev")]
    agg: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    llm_errors = 0
    misses: list[tuple] = []
    for f, meta in selected:
        rep = analyze(
            str(DATA / meta["transcript_file"]), entity=entity_for(meta["institution_type"]),
            call_date=date.fromisoformat(a.call_date), offline=True, review="none",
            llm=a.llm, llm_model=a.model, llm_client=llm_client,
        )
        if rep["run"].get("llm_error"):
            llm_errors += 1
            print(f"[llm error] {meta['call_id']}: {rep['run']['llm_error']}", file=sys.stderr)
        flags = [x for x in rep["findings"] if flagged(x)]
        gold_pos = meta["overall_status"] == "NON_COMPLIANT"
        pred_pos = bool(flags)
        for key in (meta["language"], "ALL"):
            g = agg[key]
            g["calls"] += 1
            g["tp"] += gold_pos and pred_pos
            g["fp"] += (not gold_pos) and pred_pos
            g["fn"] += gold_pos and not pred_pos
            g["tn"] += (not gold_pos) and not pred_pos
            flagged_s = [ts_to_s(x["ts"]) for x in flags]
            for ann in meta["annotations"]:
                if ann["verdict"] != "VIOLATION":
                    continue
                g["ann_violations"] += 1
                hit = any(abs(ts_to_s(ann["timestamp"]) - s) <= 1 for s in flagged_s)
                g["ann_hit"] += hit
                if not hit and key == "ALL":
                    misses.append((meta["call_id"], meta["language"], ann["timestamp"], ann["category"]))
    out = {}
    for key, g in agg.items():
        tp, fp, fn, tn = g["tp"], g["fp"], g["fn"], g["tn"]
        out[key] = {
            "calls": g["calls"], **prf(tp, fp, fn),
            "call_accuracy": round((tp + tn) / g["calls"], 3),
            "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
            "annotated_violation_turn_recall": round(g["ann_hit"] / g["ann_violations"], 3) if g["ann_violations"] else None,
            "annotated_violations": g["ann_violations"],
        }
    out["_run"] = {"mode": "llm" if a.llm else "rules", "model": a.model, "split": a.split, "scope": a.scope,
                   "llm_errors": llm_errors, "llm_usage": dict(llm_client.usage) if llm_client else None}
    print(json.dumps(out, indent=2))
    print(f"\nSample of missed annotated violations ({len(misses)} total):")
    for m in misses[:12]:
        print("  ", m)


if __name__ == "__main__":
    main()
