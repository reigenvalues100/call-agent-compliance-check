"""Measurement endpoints: speech accuracy (WER / CER / DER) and compliance accuracy (precision / recall / F1)."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from cac.api import state
from cac.config import get_settings
from cac.evalcore import run_dataset_eval
from cac.speech.asr import AsrError
from cac.speech.diarize import DiarizeError, get_diarizer
from cac.speech.pipeline import evaluate_call, list_audio_calls

router = APIRouter(prefix="/api", tags=["benchmarks"])
VARIANT = "^(telephony|clean)$"
DIARIZER = "^(ecapa|agglomerative|none)$"
ROLES = "^(llm|heuristic)$"
BATCH_ROW_KEYS = ("call_id", "audio_file", "wer", "cer", "der", "missed", "false_alarm", "confusion", "duration_s")
TUNING_CALLS = "CALL_00001/03/05/08"


# ------------------------------------------------------------------ speech
class SpeechRequest(BaseModel):
    call_id: str
    variant: str = Field("telephony", pattern=VARIANT)
    diarizer: str = Field("ecapa", pattern=DIARIZER)
    language: Optional[str] = "en"
    roles: str = Field("llm", pattern=ROLES)


def _score_one(req: SpeechRequest) -> dict:
    diarizer = None if req.diarizer == "none" else get_diarizer(req.diarizer)
    settings = get_settings()
    use_llm = req.roles == "llm" and bool(settings.groq_api_key)
    with state.llm_lock:
        return evaluate_call(req.call_id, req.variant, state.asr_client(), diarizer, language=req.language,
                             role_llm=state.llm_client() if use_llm else None, role_model=settings.llm_model_extract)


@router.get("/speech/calls")
def speech_calls():
    return list_audio_calls()


@router.post("/speech/eval")
def speech_eval(req: SpeechRequest):
    try:
        return _score_one(req)
    except (AsrError, DiarizeError, FileNotFoundError) as exc:
        raise HTTPException(400, f"{type(exc).__name__}: {exc}")


class SpeechBatchRequest(BaseModel):
    variant: str = Field("telephony", pattern=VARIANT)
    diarizer: str = Field("ecapa", pattern=DIARIZER)
    english_only: bool = True
    limit: int = 0
    roles: str = Field("llm", pattern=ROLES)


def _mean(rows: list[dict], key: str):
    values = [r[key] for r in rows if r.get(key) is not None]
    return round(sum(values) / len(values), 4) if values else None


@router.post("/speech/batch")
def speech_batch(req: SpeechBatchRequest):
    has_audio = "has_telephony" if req.variant == "telephony" else "has_clean"
    calls = [c for c in list_audio_calls() if c[has_audio] and (c["language"] == "English" or not req.english_only)]
    if req.limit:
        calls = calls[: req.limit]

    def work(progress):
        rows, errors = [], []
        for i, c in enumerate(calls):
            progress(i, len(calls), c["call_id"])
            try:
                r = _score_one(SpeechRequest(call_id=c["call_id"], variant=req.variant, diarizer=req.diarizer, roles=req.roles))
            except Exception as exc:   # one bad call must not lose the whole batch
                errors.append({"call_id": c["call_id"], "error": f"{type(exc).__name__}: {exc}"})
                continue
            roles = r.get("roles") or {}
            rows.append({k: r.get(k) for k in BATCH_ROW_KEYS}
                        | {"language": c["language"], "format": c["telephony_format"],
                           "role_correct": roles.get("correct"), "role_method": roles.get("method")})
        progress(len(calls), len(calls), "done")
        correct = [x["role_correct"] for x in rows if x.get("role_correct") is not None]
        return {"rows": rows, "errors": errors, "n": len(rows), "mean": {k: _mean(rows, k) for k in ("wer", "cer", "der")},
                "role_accuracy": round(sum(correct) / len(correct), 3) if correct else None, "role_n": len(correct),
                "note": f"Diarizer settings were tuned on {TUNING_CALLS}; exclude them for held-out numbers."}

    return {"job_id": state.run_job(work), "calls": len(calls)}


# ------------------------------------------------------------------ compliance
class ComplianceEvalRequest(BaseModel):
    split: str = Field("dev", pattern="^(dev|test|all)$")
    scope: str = Field("outbound_sales", pattern="^(outbound_sales|all)$")
    use_llm: bool = False
    limit: int = 0
    call_date: str = "2027-01-15"


@router.post("/agent/eval")
def agent_eval(req: ComplianceEvalRequest):
    if req.use_llm and not get_settings().groq_api_key:
        raise HTTPException(400, "GROQ_API_KEY missing")

    def work(progress):
        with state.llm_lock:
            return run_dataset_eval(split=req.split, scope=req.scope, llm=req.use_llm,
                                    llm_client=state.llm_client() if req.use_llm else None,
                                    call_date=date.fromisoformat(req.call_date), limit=req.limit, progress=progress)

    return {"job_id": state.run_job(work)}
