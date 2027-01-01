"""Business logic shared by several routes (kept out of the route functions so each can be tested alone)."""
from __future__ import annotations

import uuid
from datetime import date

from cac.api import state
from cac.config import get_settings
from cac.graph import build_graph
from cac.output import preview_from_state, to_structured
from cac.rag_client import NullRagClient
from cac.transcript import parse_transcript


class ServiceError(ValueError):
    """A problem the caller can fix (bad input, missing key). Routes turn it into HTTP 400."""


def run_compliance(transcript: str, *, call_id: str = "adhoc", entity: str = "commercial_bank",
                   call_date: str = "2027-01-15", use_llm: bool = True, use_rag: bool = True,
                   call_type: str = "outbound_sales", start_time: str | None = None, caller_number: str | None = None) -> dict:
    """Run the LangGraph evaluator on one transcript.

    Returns {"status": "complete", "structured": ...} or, when a finding needs a human decision,
    {"status": "awaiting_review", "thread_id": ..., "pending": [...], "structured": <preview>}.
    """
    try:
        call = parse_transcript(transcript, call_id=call_id, call_date=date.fromisoformat(call_date), entity_type=entity,
                                call_type=call_type, start_time=start_time or None, caller_number=caller_number or None)
    except ValueError as exc:
        raise ServiceError(str(exc)) from exc
    if use_llm and not get_settings().groq_api_key:
        raise ServiceError("GROQ_API_KEY is missing. Untick 'Use Groq LLM' or add the key to .env")

    rag = state.rag_client() if use_rag else NullRagClient()
    thread = f"{call_id}-{uuid.uuid4().hex[:6]}"
    graph = build_graph(rag, offline=isinstance(rag, NullRagClient), review=True,
                        llm_client=state.llm_client() if use_llm else None)
    config = {"configurable": {"thread_id": thread}}
    with state.llm_lock:
        out = graph.invoke({"call": call.model_dump(mode="json")}, config)

    if "__interrupt__" in out:
        state.park_review(thread, graph, config)
        pending = out["__interrupt__"][0].value["pending"]
        return {"status": "awaiting_review", "thread_id": thread, "pending": pending,
                "structured": preview_from_state(graph.get_state(config).values)}
    return {"status": "complete", "structured": to_structured(out["report"])}
