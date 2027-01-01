"""Retrieval evaluation over the whole rulebook: can the RAG index surface the passage behind each rule?

    python -m evaluation.run_rag_eval [--rag-url http://127.0.0.1:8000] [--tag baseline]

A rule counts as *retrieved* at k when one of the top-k chunks contains the rule's source quote
(`cac.rag_client.passage_supports_rule`, the same test the judge uses). Three query styles:
  coverage     the rule's exact quote           -> is the passage in the index at all, and ranked first?
  requirement  the rule's requirement sentence  -> easy paraphrase
  claim_hint   the judge's query hint for the rule's first claim category -> one broad query per claim (hardest; capped
               because a category maps to many rules but only top-k chunks come back)
  pipeline     claim_hint, then a rule-specific follow-up query -> what the judge actually does (`retrieve_for_rules`)
Results are written to evaluation/results/rag_retrieval_<tag>.json.
"""
from __future__ import annotations

import argparse
import json

from cac.config import ROOT, get_settings
from cac.judge import QUERY_HINTS
from cac.rag_client import HttpRagClient, passage_supports_rule, retrieve_for_rules
from cac.rulebook import load_rules

KS = (1, 3, 5)
STYLES = ("coverage", "requirement", "claim_hint", "pipeline")


def _query(rule, style: str) -> str:
    if style == "coverage":
        return rule.source_quote
    if style == "requirement":
        return rule.requirement
    return QUERY_HINTS.get(rule.categories[0], rule.requirement) if rule.categories else rule.requirement


def run(rag_url: str, top_k: int = max(KS)) -> dict:
    client = HttpRagClient(rag_url, timeout=180.0)   # neural rerankers are slow on CPU
    per_rule, ranks = [], {s: [] for s in STYLES}
    for rule in load_rules():
        row = {"rule_id": rule.rule_id, "regulator": rule.regulator}
        for style in STYLES:
            if style in ("claim_hint", "pipeline") and not rule.categories:
                row[style] = None          # metadata-only rules have no claim category to query by
                continue
            if style == "pipeline":
                passages = retrieve_for_rules(client, _query(rule, "claim_hint"), [rule], rule.requirement, top_k)
            else:
                passages = client.search(_query(rule, style), top_k)
            rank = next((i for i, p in enumerate(passages, 1) if passage_supports_rule(p, rule)), None)
            row[style] = rank
            ranks[style].append(rank)
        per_rule.append(row)
    summary = {"rules": len(per_rule)}
    for style, rs in ranks.items():
        n = len(rs)
        summary[style] = {f"hit@{k}": round(sum(1 for r in rs if r and r <= k) / n, 3) for k in KS}
        summary[style]["mrr"] = round(sum(1 / r for r in rs if r) / n, 3)
        summary[style]["found"] = round(sum(1 for r in rs if r) / n, 3)   # surfaced anywhere in what the judge receives
        summary[style]["n"] = n
    by_reg = {}
    for reg in sorted({r["regulator"] for r in per_rule}):
        rs = [r["requirement"] for r in per_rule if r["regulator"] == reg]
        by_reg[reg] = {"n": len(rs), "requirement_hit@3": round(sum(1 for x in rs if x and x <= 3) / len(rs), 3)}
    return {"summary": summary, "by_regulator": by_reg, "per_rule": per_rule}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rag-url", default=get_settings().rag_url)
    ap.add_argument("--tag", default="baseline")
    a = ap.parse_args()
    result = run(a.rag_url)
    (ROOT / "evaluation" / "results" / f"rag_retrieval_{a.tag}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"summary": result["summary"], "by_regulator": result["by_regulator"]}, indent=1))
    missed = [r["rule_id"] for r in result["per_rule"] if r["coverage"] is None]
    print("rules whose exact quote is NOT in the top-5 for their own quote:", missed or "none")
