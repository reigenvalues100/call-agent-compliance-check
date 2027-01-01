"""The main user flow: one input (audio or transcript) in, one compliance result out.

    audio  -> transcribe -> identify speakers -> check compliance
    text   ------------------------------------> check compliance

The work runs as a background job so the browser can show which step is running.
"""
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from cac.api import state
from cac.api.services import ServiceError, run_compliance
from cac.config import get_settings
from cac.speech.asr import AsrError
from cac.speech.diarize import DiarizeError, get_diarizer
from cac.speech.pipeline import audio_path, evaluate_call, transcribe_with_speakers

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

MAX_UPLOAD_BYTES = 24 * 1024 * 1024            # Groq Whisper's free-tier file limit is 25 MB
ALLOWED_SUFFIXES = {".wav", ".flac", ".ogg", ".mp3", ".m4a", ".mp4", ".webm"}
STEPS = ["Transcribe audio", "Identify speakers", "Check compliance"]


def _best_diarizer():
    """ECAPA embeddings if installed, else the lightweight MFCC fallback."""
    try:
        return get_diarizer("ecapa")
    except DiarizeError:
        return get_diarizer("agglomerative")


def _save_upload(file: UploadFile, data: bytes) -> Path:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Use: {', '.join(sorted(ALLOWED_SUFFIXES))}")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(400, "File is larger than 24 MB")
    state.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = state.UPLOAD_DIR / f"{uuid.uuid4().hex[:12]}{suffix}"
    path.write_bytes(data)
    return path


@router.post("/run")
async def run(
    source: str = Form(..., pattern="^(audio_sample|audio_upload|transcript)$"),
    sample_id: Optional[str] = Form(None),
    transcript: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    entity: str = Form("commercial_bank", pattern="^(commercial_bank|nbfc)$"),
    call_date: str = Form("2027-01-15"),
    language: str = Form("en"),
    use_llm: bool = Form(True),
    call_type: str = Form("outbound_sales", pattern="^(outbound_sales|collections)$"),
    caller_number: Optional[str] = Form(None, max_length=20, pattern=r"^[+0-9 ()-]*$"),   # number the agent called from, optional
    start_time: Optional[str] = Form(None, pattern=r"^$|^([01]\d|2[0-3]):[0-5]\d$"),   # local call start HH:MM, optional
):
    # Validate and read everything that needs the request *before* handing off to the worker thread.
    upload_path = None
    if source == "audio_upload":
        if file is None:
            raise HTTPException(400, "Choose an audio file")
        upload_path = _save_upload(file, await file.read())
    elif source == "audio_sample":
        if not sample_id or audio_path(sample_id, "telephony") is None:
            raise HTTPException(400, "Choose a sample call")
    elif not transcript or len(transcript.strip()) < 10:
        raise HTTPException(400, "Paste a transcript (lines like '[00:05] Agent: ...')")
    if source != "transcript" and not get_settings().groq_api_key:
        raise HTTPException(400, "GROQ_API_KEY is missing: audio transcription needs it")

    asr_language = None if language == "auto" else language
    call_id = sample_id if source == "audio_sample" else "adhoc"

    def work(progress) -> dict:
        warnings: list[str] = []
        speech = None
        text = transcript or ""
        if source != "transcript":
            stage_step = {"asr": STEPS[0], "speakers": STEPS[1]}
            on_stage = lambda name: progress(list(stage_step).index(name), 3, stage_step[name])
            roles_llm = state.llm_client() if use_llm else None
            model = get_settings().llm_model_extract
            try:
                with state.llm_lock:
                    if source == "audio_sample":
                        speech = evaluate_call(sample_id, "telephony", state.asr_client(), _best_diarizer(),
                                               language=asr_language, role_llm=roles_llm, role_model=model, on_stage=on_stage)
                        text = speech["hyp_transcript"]
                    else:
                        speech = transcribe_with_speakers(upload_path, state.asr_client(), _best_diarizer(),
                                                          language=asr_language, role_llm=roles_llm, role_model=model, on_stage=on_stage)
                        text = speech["transcript"]
            except (AsrError, DiarizeError) as exc:
                raise ServiceError(f"{type(exc).__name__}: {exc}") from exc
            if speech.get("roles", {}).get("method") != "llm":
                warnings.append("Speaker roles were guessed (first speaker = agent): " + str(speech["roles"].get("reason", "")))
            progress(2, 3, STEPS[2])
        else:
            progress(0, 1, STEPS[2])
        analysis = run_compliance(text, call_id=call_id, entity=entity, call_date=call_date, use_llm=use_llm,
                                  call_type=call_type, start_time=start_time or None, caller_number=caller_number or None)
        return {"source": source, "transcript_text": text, "speech": speech, "analysis": analysis, "warnings": warnings,
                "options": {"use_llm": use_llm, "entity": entity, "call_date": call_date, "call_type": call_type,
                            "start_time": start_time or None}}

    return {"job_id": state.run_job(work), "steps": STEPS if source != "transcript" else STEPS[2:]}
