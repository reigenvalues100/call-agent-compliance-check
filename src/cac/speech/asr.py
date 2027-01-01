"""ASR providers: Groq Whisper (API, default) and faster-whisper (local, optional).

Both return the same dict: {"text", "words":[{"word","start","end"}], "segments":[...], "duration", "model", "provider"}.
Results are cached on disk by (file hash, model, language) so re-evaluations cost no quota.

NOTE for real call data: audio sent to Groq leaves the machine. The bundled dataset is synthetic; do not send
real customer audio to an external API without a data-processing basis (see REQUIREMENTS NF-5).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import httpx

GROQ_ASR_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MIME = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".flac": "audio/flac", ".m4a": "audio/mp4"}


class AsrError(RuntimeError):
    pass


class GroqWhisper:
    provider = "groq"

    def __init__(self, api_key: str, cache_dir: Path, model: str = "whisper-large-v3-turbo", *,
                 transport: httpx.BaseTransport | None = None, sleep=time.sleep, max_retries: int = 4):
        if not api_key:
            raise AsrError("GROQ_API_KEY is not set")
        self.model, self.cache_dir, self._sleep, self.max_retries = model, Path(cache_dir) / "asr", sleep, max_retries
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._http = httpx.Client(timeout=300, transport=transport, headers={"Authorization": f"Bearer {api_key}"})
        self.last_headers: dict = {}

    def transcribe(self, path: str | Path, language: str | None = "en") -> dict:
        p = Path(path)
        data = p.read_bytes()
        key = hashlib.sha256(data + f"|{self.model}|{language}".encode()).hexdigest()
        cache = self.cache_dir / f"{key}.json"
        if cache.exists():
            out = json.loads(cache.read_text(encoding="utf-8"))
            out["cached"] = True
            return out
        if len(data) > 24 * 1024 * 1024:
            raise AsrError("file larger than Groq's 25 MB upload limit")
        form: dict = {"model": self.model, "response_format": "verbose_json", "temperature": "0",
                      "timestamp_granularities[]": ["word", "segment"]}
        if language:
            form["language"] = language
        delay = 3.0
        for attempt in range(self.max_retries + 1):
            r = self._http.post(GROQ_ASR_URL, data=form,
                                files={"file": (p.name, data, MIME.get(p.suffix.lower(), "application/octet-stream"))})
            self.last_headers = {h.replace("x-ratelimit-", ""): v for h, v in r.headers.items() if h.startswith("x-ratelimit")}
            if r.status_code == 429 and attempt < self.max_retries:
                self._sleep(float(r.headers.get("retry-after", delay)))
                delay *= 2
                continue
            if r.status_code >= 400:
                raise AsrError(f"Groq ASR HTTP {r.status_code}: {r.text[:200]}")
            j = r.json()
            out = {
                "text": j.get("text", "").strip(),
                "words": [{"word": w["word"], "start": float(w["start"]), "end": float(w["end"])} for w in j.get("words", [])],
                "segments": [{"start": float(s["start"]), "end": float(s["end"]), "text": s["text"].strip()}
                             for s in j.get("segments", [])],
                "duration": float(j.get("duration") or 0.0), "model": self.model, "provider": self.provider,
                "language": j.get("language"), "cached": False,
            }
            cache.write_text(json.dumps(out), encoding="utf-8")
            return out
        raise AsrError("retries exhausted")


class FasterWhisper:  # optional, local; requires `pip install faster-whisper` (not installed in this env)
    provider = "faster-whisper"

    def __init__(self, model: str = "small", compute_type: str = "int8"):
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise AsrError("faster-whisper is not installed (pip install faster-whisper)") from exc
        self.model = model
        self._m = WhisperModel(model, device="cpu", compute_type=compute_type)

    def transcribe(self, path: str | Path, language: str | None = "en") -> dict:
        segs, info = self._m.transcribe(str(path), language=language, word_timestamps=True, vad_filter=True)
        words, segments = [], []
        for s in segs:
            segments.append({"start": s.start, "end": s.end, "text": s.text.strip()})
            words += [{"word": w.word.strip(), "start": w.start, "end": w.end} for w in (s.words or [])]
        return {"text": " ".join(s["text"] for s in segments), "words": words, "segments": segments,
                "duration": info.duration, "model": self.model, "provider": self.provider,
                "language": info.language, "cached": False}
