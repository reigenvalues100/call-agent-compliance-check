"""Compliance agent: analyse a transcript, resolve human review, list dataset calls."""
from typing import Optional

from fastapi import APIRouter, HTTPException
from langgraph.types import Command
from pydantic import BaseModel, Field

from cac.api import state
from cac.api.services import ServiceError, run_compliance
from cac.evalcore import entity_for, load_dataset
from cac.output import to_structured

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.get("/calls")
def calls():
    keys = ("call_id", "language", "product", "institution_type", "call_type", "overall_status")
    return [{k: r[k] for k in keys} for r in load_dataset()]


@router.get("/call/{call_id}")
def call(call_id: str):
    keys = ("call_id", "language", "product", "institution", "institution_type", "call_type", "overall_status",
            "risk_score", "transcript", "annotations")
    for r in load_dataset():
        if r["call_id"] == call_id:
            return {**{k: r[k] for k in keys}, "entity": entity_for(r["institution_type"])}
    raise HTTPException(404, "call not in dataset_100.jsonl")


class AnalyzeRequest(BaseModel):
    transcript: str = Field(..., min_length=10)
    call_id: str = "adhoc"
    entity: str = Field("commercial_bank", pattern="^(commercial_bank|nbfc)$")
    call_date: str = "2027-01-15"
    use_llm: bool = True
    use_rag: bool = True
    call_type: str = Field("outbound_sales", pattern="^(outbound_sales|collections)$")
    caller_number: Optional[str] = Field(None, max_length=20, pattern=r"^[+0-9 ()-]*$")   # number the agent called from
    start_time: Optional[str] = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")   # local call start, HH:MM


@router.post("/analyze")
def analyze(req: AnalyzeRequest):
    try:
        return run_compliance(req.transcript, call_id=req.call_id, entity=req.entity, call_date=req.call_date,
                              use_llm=req.use_llm, use_rag=req.use_rag, call_type=req.call_type, start_time=req.start_time, caller_number=req.caller_number)
    except ServiceError as exc:
        raise HTTPException(400, str(exc))


class ReviewRequest(BaseModel):
    thread_id: str
    decisions: dict[str, dict]


@router.post("/review")
def review(req: ReviewRequest):
    session = state.take_review(req.thread_id)
    if not session:
        raise HTTPException(404, "unknown or already-resolved review thread")
    graph, config = session
    out = graph.invoke(Command(resume=req.decisions), config)
    return {"status": "complete", "structured": to_structured(out["report"])}
