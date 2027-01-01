"""Health, status and background-job polling."""
from fastapi import APIRouter, HTTPException

from cac.api import state
from cac.config import get_settings
from cac.evalcore import load_dataset
from cac.rulebook import load_rules
from cac.speech.diarize import diarizer_status
from cac.speech.pipeline import list_audio_calls

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/status")
def status():
    st = get_settings()
    return {"rag": state.rag_alive(), "groq_key_present": bool(st.groq_api_key), "diarizers": diarizer_status(),
            "audio_calls": len(list_audio_calls()), "dataset_calls": len(load_dataset()),
            "rulebook_rules": len(load_rules()), "models": {"judge": st.llm_model_judge, "asr": "whisper-large-v3-turbo"}}


@router.get("/jobs/{job_id}")
def job(job_id: str):
    j = state.get_job(job_id)
    if not j:
        raise HTTPException(404, "unknown job")
    return j
