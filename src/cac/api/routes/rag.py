"""Regulations: search the RBI corpus, ask a question, browse the rulebook."""
from datetime import date
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from cac.api import state
from cac.config import get_settings
from cac.rulebook import load_documents, load_rules, usable
from cac.schemas import CLAIM_TYPES

router = APIRouter(prefix="/api/rag", tags=["regulations"])


class RagRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(6, ge=1, le=20)
    mode: str = Field("hybrid_rerank", pattern="^(bm25|dense|hybrid|hybrid_rerank)$")
    include_deprecated: bool = False
    entity: Optional[str] = None


def _require_rag() -> None:
    if not state.rag_alive()["up"]:
        raise HTTPException(503, "The regulations service is not running")


def _governance(doc_number: str) -> dict:
    d = load_documents().get(doc_number, {})
    return {"status": d.get("status", "unknown"), "applicability": d.get("applicability", []), "note": d.get("notes", "")}


@router.post("/search")
def search(req: RagRequest):
    _require_rag()
    r = httpx.post(get_settings().rag_url + "/api/search", timeout=30, json={
        "query": req.query, "top_k": req.top_k * (3 if req.entity else 1), "mode": req.mode,
        "include_deprecated": req.include_deprecated})
    r.raise_for_status()
    data = r.json()
    results = []
    for hit in data["results"]:
        gov = _governance(hit["doc_number"])
        if req.entity and gov["applicability"] and req.entity not in gov["applicability"]:
            continue
        results.append({**hit, "governance": gov})
    data["results"] = results[: req.top_k]
    return data


@router.post("/answer")
def answer(req: RagRequest):
    _require_rag()
    r = httpx.post(get_settings().rag_url + "/api/chat", timeout=60, json={
        "message": req.query, "top_k": req.top_k, "mode": req.mode, "include_deprecated": req.include_deprecated})
    r.raise_for_status()
    j = r.json()
    return {"answer": j["answer"], "provider": j["usage"].get("provider"), "notices": j["notices"],
            "faithfulness": j["faithfulness"],
            "citations": [{"n": c["n"], "doc_number": c["doc_number"], "section_ref": c.get("section_ref"),
                           "snippet": c["snippet"]} for c in j["citations"]]}


@router.get("/rules")
def rules(category: Optional[str] = None, entity: Optional[str] = None, call_date: Optional[str] = None,
          regulator: Optional[str] = None):
    as_of = date.fromisoformat(call_date) if call_date else date.today()
    out = []
    for r in load_rules():
        if (category and category not in r.categories) or (entity and entity not in r.applicability) \
                or (regulator and regulator != r.regulator):
            continue
        out.append({"rule_id": r.rule_id, "regulator": r.regulator, "call_types": r.call_types, "detection": r.detection_type,
                    "doc_number": r.doc_number, "document": r.document, "paragraph": r.paragraph,
                    "requirement": r.requirement, "quote": r.source_quote, "categories": r.categories,
                    "applicability": r.applicability, "severity": r.severity, "effective_from": str(r.effective_from),
                    "in_force": r.effective_from <= as_of, "usable": usable(r), "validated": r.validated, "notes": r.notes})
    return {"as_of": str(as_of), "claim_types": CLAIM_TYPES, "rules": out}
