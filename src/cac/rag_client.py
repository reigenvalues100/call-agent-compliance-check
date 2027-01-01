"""RagClient: thin HTTP adapter over the bundled `rag_service/` `/api/search`.

Known gaps in that service (REQUIREMENTS RAG-1/2): no `as_of` date and no category filter.
We therefore filter by document client-side and apply effective-date logic in the rulebook.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from cac.rulebook import norm
from cac.schemas import Rule


@dataclass
class Passage:
    chunk_id: str
    doc_number: str
    section_ref: str | None
    text: str
    score: float


class RagClient(Protocol):
    def search(self, query: str, top_k: int = 8) -> list[Passage]: ...
    def health(self) -> dict: ...


class HttpRagClient:
    def __init__(self, base_url: str, timeout: float = 30.0, transport: httpx.BaseTransport | None = None):
        self._c = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)

    def health(self) -> dict:
        r = self._c.get("/api/health")
        r.raise_for_status()
        return r.json()

    def search(self, query: str, top_k: int = 8) -> list[Passage]:
        r = self._c.post("/api/search", json={"query": query[:1000], "top_k": top_k, "mode": "hybrid_rerank"})
        r.raise_for_status()
        return [
            Passage(x["chunk_id"], x["doc_number"], x.get("section_ref"), x["text"], x["score"])
            for x in r.json()["results"]
        ]


class NullRagClient:
    """Offline stand-in: retrieval is skipped and findings say so."""

    def search(self, query: str, top_k: int = 8) -> list[Passage]:
        return []

    def health(self) -> dict:
        return {"status": "offline"}


def passage_supports_rule(passage: Passage, rule: Rule) -> bool:
    """Does this retrieved chunk contain the rule's source passage? (verbatim anchor, then token overlap)"""
    text = norm(passage.text)
    q = norm(rule.source_quote)
    if q[:70] in text or q in text:
        return True
    toks = set(re.findall(r"[a-z0-9]{4,}", rule.source_quote.lower()))
    ptoks = set(re.findall(r"[a-z0-9]{4,}", passage.text.lower()))
    return bool(toks) and passage.doc_number == rule.doc_number and len(toks & ptoks) / len(toks) >= 0.8


def retrieve_for_rules(rag: RagClient, claim_query: str, rules: list[Rule], claim_text: str, top_k: int = 8,
                       max_extra: int = 8) -> list[Passage]:
    """Passages that should contain the passage behind every rule in `rules`.

    One broad query per claim (cheap, finds the general area) and then, for each rule whose source passage did not come back,
    a rule-specific query (requirement + the agent's words). A category such as consent_absent maps to 8+ rules, so a single
    top-k query can never return all of them; the second step closes that gap.
    """
    passages = list(rag.search(claim_query, top_k))
    seen = {p.chunk_id for p in passages}
    for rule in [r for r in rules if not any(passage_supports_rule(p, r) for p in passages)][:max_extra]:
        for p in rag.search(f"{rule.requirement} {claim_text}"[:1000], top_k):
            if p.chunk_id not in seen:
                seen.add(p.chunk_id)
                passages.append(p)
    return passages
