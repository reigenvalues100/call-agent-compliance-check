"""Dataset evaluation against transcripts/dataset_100.jsonl (taxonomy-independent), shared by CLI and API.

Predicted call status comes from the structured output (NON_COMPLIANT / INSUFFICIENT_EVIDENCE / COMPLIANT) and is
scored against the dataset's `overall_status`: 3-class confusion + per-class P/R/F1 + macro-F1, plus the binary
"review-queue" view (NON_COMPLIANT or INSUFFICIENT_EVIDENCE vs not) and annotated-violation turn recall.

Split: within the selected calls (sorted by id) every 3rd call is DEV, the rest TEST. Tune on dev only.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from typing import Callable

from cac.config import ROOT
from cac.output import overall_status, to_structured
from cac.run import analyze_call
from cac.transcript import parse_transcript

JSONL = ROOT / "transcripts" / "dataset_100.jsonl"
BANK_TYPES = {"Commercial Bank", "Small Finance / Payments Bank"}
CLASSES = ["NON_COMPLIANT", "INSUFFICIENT_EVIDENCE", "COMPLIANT"]


def entity_for(institution_type: str) -> str:
    return "commercial_bank" if institution_type in BANK_TYPES else "nbfc"


def load_dataset() -> list[dict]:
    if not JSONL.exists():
        return []
    return [json.loads(l) for l in JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]


def to_seconds(ts: str) -> int:
    p = [int(x) for x in ts.split(":")]
    return p[0] * 60 + p[1] if len(p) == 2 else p[0] * 3600 + p[1] * 60 + p[2]


def select(records: list[dict], scope: str, split: str) -> list[dict]:
    recs = [r for r in sorted(records, key=lambda r: r["call_id"])
            if scope == "all" or r["call_type"] == "Outbound Sales"]
    if split != "all":
        recs = [r for i, r in enumerate(recs) if (i % 3 == 0) == (split == "dev")]
    return recs


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def predict(record: dict, *, llm: bool, llm_client, call_date: date, offline: bool = True, model: str | None = None) -> dict:
    call = parse_transcript(record["transcript"], call_id=record["call_id"], call_date=call_date,
                            entity_type=entity_for(record["institution_type"]), call_type="outbound_sales")
    rep = analyze_call(call, offline=offline, review="none", llm=llm, llm_client=llm_client, llm_model=model)
    return to_structured(rep)


def summarise(rows: list[dict]) -> dict:
    """rows: [{gold, pred, language, gold_ts:[...], flagged_ts:[...]}]"""
    def block(rs: list[dict]) -> dict:
        n = len(rs)
        conf = {g: {p: 0 for p in CLASSES} for g in CLASSES}
        for r in rs:
            conf[r["gold"]][r["pred"]] += 1
        per = {}
        for c in CLASSES:
            tp = conf[c][c]
            fp = sum(conf[g][c] for g in CLASSES if g != c)
            fn = sum(conf[c][p] for p in CLASSES if p != c)
            per[c] = {**_prf(tp, fp, fn), "support": sum(conf[c].values())}
        gold_pos = [r["gold"] == "NON_COMPLIANT" for r in rs]
        pred_q = [r["pred"] != "COMPLIANT" for r in rs]  # review-queue view
        pred_nc = [r["pred"] == "NON_COMPLIANT" for r in rs]
        tp_q = sum(g and p for g, p in zip(gold_pos, pred_q)); fp_q = sum((not g) and p for g, p in zip(gold_pos, pred_q))
        fn_q = sum(g and (not p) for g, p in zip(gold_pos, pred_q))
        tp_n = sum(g and p for g, p in zip(gold_pos, pred_nc)); fp_n = sum((not g) and p for g, p in zip(gold_pos, pred_nc))
        fn_n = sum(g and (not p) for g, p in zip(gold_pos, pred_nc))
        ann = sum(len(r["gold_ts"]) for r in rs)
        hit = sum(any(abs(g - f) <= 1 for f in r["flagged_ts"]) for r in rs for g in r["gold_ts"])
        return {
            "calls": n, "accuracy": round(sum(r["gold"] == r["pred"] for r in rs) / n, 3) if n else None,
            "macro_f1": round(sum(per[c]["f1"] for c in CLASSES) / len(CLASSES), 3),
            "per_class": per, "confusion": conf,
            "binary_non_compliant_strict": {**_prf(tp_n, fp_n, fn_n), "tp": tp_n, "fp": fp_n, "fn": fn_n},
            "binary_review_queue": {**_prf(tp_q, fp_q, fn_q), "tp": tp_q, "fp": fp_q, "fn": fn_q},
            "annotated_violations": ann, "turn_recall": round(hit / ann, 3) if ann else None,
        }
    out = {"ALL": block(rows)}
    for lang in sorted({r["language"] for r in rows}):
        out[lang] = block([r for r in rows if r["language"] == lang])
    return out


def run_dataset_eval(*, split: str = "dev", scope: str = "outbound_sales", llm: bool = False, llm_client=None,
                     call_date: date = date(2027, 1, 15), model: str | None = None, limit: int = 0,
                     progress: Callable[[int, int, str], None] | None = None) -> dict:
    recs = select(load_dataset(), scope, split)
    if limit:
        recs = recs[:limit]
    rows, errors = [], []
    for i, rec in enumerate(recs):
        if progress:
            progress(i, len(recs), rec["call_id"])
        try:
            out = predict(rec, llm=llm, llm_client=llm_client, call_date=call_date, model=model)
        except Exception as exc:  # never lose the whole run for one bad call
            errors.append({"call_id": rec["call_id"], "error": f"{type(exc).__name__}: {exc}"})
            continue
        if out["run"].get("llm_error"):
            errors.append({"call_id": rec["call_id"], "error": "LLM fallback: " + out["run"]["llm_error"]})
        flagged = [to_seconds(a["timestamp"]) for a in out["annotations"] if a["verdict"] in ("VIOLATION", "INSUFFICIENT_EVIDENCE")
                   and a["severity"] in ("HIGH", "CRITICAL")]
        rows.append({"call_id": rec["call_id"], "language": rec["language"], "gold": rec["overall_status"],
                     "pred": out["overall_status"], "risk": out["risk_score"],
                     "gold_ts": [to_seconds(a["timestamp"]) for a in rec["annotations"] if a["verdict"] == "VIOLATION"],
                     "flagged_ts": flagged})
    if progress:
        progress(len(recs), len(recs), "done")
    return {
        "config": {"split": split, "scope": scope, "mode": "llm" if llm else "rules", "model": model,
                   "call_date": str(call_date), "source": "transcripts/dataset_100.jsonl"},
        "metrics": summarise(rows) if rows else {}, "errors": errors,
        "llm_usage": dict(llm_client.usage) if llm_client else None,
        "per_call": [{k: r[k] for k in ("call_id", "language", "gold", "pred", "risk")} for r in rows],
        "caveats": ["Labels are synthetic and not human-verified.",
                    "Entity inferred from institution type; calls judged as of the configured call date.",
                    "Small samples: treat differences of a few points as noise."],
    }
