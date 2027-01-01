"""Shared server state: service clients, background jobs and the RAG sub-process.

Everything the route modules need lives here so that `main.py` stays a thin wiring file.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

import httpx

from cac.config import ROOT, get_settings
from cac.llm import GroqClient
from cac.rag_client import HttpRagClient, NullRagClient
from cac.speech.asr import GroqWhisper

log = logging.getLogger("cac.api")

RAG_DIR = ROOT / "rag_service"   # vendored retrieval service (self-contained; no sibling repo needed)
UPLOAD_DIR = ROOT / ".cache" / "uploads"

# One lock serialises LLM-heavy work: Groq's free tier is rate-limited and the clients are not thread-safe.
llm_lock = threading.Lock()

_clients: dict = {"llm": None, "asr": None}
_rag_proc: subprocess.Popen | None = None
_jobs: dict[str, dict] = {}
_review_sessions: dict[str, tuple] = {}   # thread_id -> (compiled graph, config) while paused for human review


# ------------------------------------------------------------------ clients
def llm_client() -> GroqClient:
    if _clients["llm"] is None:
        st = get_settings()
        _clients["llm"] = GroqClient(st.groq_api_key, st.cache_dir, tpm_budget=st.llm_tpm_budget)
    return _clients["llm"]


def asr_client() -> GroqWhisper:
    if _clients["asr"] is None:
        st = get_settings()
        _clients["asr"] = GroqWhisper(st.groq_api_key, st.cache_dir)
    return _clients["asr"]


def rag_client():
    """HTTP client for the RAG service, or a null client (rules-only) when it is down."""
    return HttpRagClient(get_settings().rag_url) if rag_alive()["up"] else NullRagClient()


# ------------------------------------------------------------------ RAG sub-process
def rag_alive() -> dict:
    try:
        r = httpx.get(get_settings().rag_url + "/api/health", timeout=3)
        return {"up": r.status_code == 200, "info": r.json()}
    except Exception as exc:
        return {"up": False, "error": type(exc).__name__}


def start_rag_if_needed() -> None:
    """Start the sibling RAG repo on the configured port (set CAC_AUTOSTART_RAG=0 to disable)."""
    global _rag_proc
    if os.environ.get("CAC_AUTOSTART_RAG", "1") == "0" or rag_alive()["up"] or not RAG_DIR.exists():
        return
    env = {**os.environ, "DATABASE_URL": "sqlite:///./data/regrag_real.db", "PYTHONIOENCODING": "utf-8"}
    port = get_settings().rag_url.rsplit(":", 1)[-1]
    _rag_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", port], cwd=RAG_DIR, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log.info("started RAG service (pid %s) on port %s", _rag_proc.pid, port)
    for _ in range(40):
        time.sleep(0.5)
        if rag_alive()["up"]:
            return
    log.warning("RAG service did not become healthy in 20 s")


def stop_rag_if_started() -> None:
    """Stop the RAG process only if this server started it."""
    if _rag_proc and _rag_proc.poll() is None:
        _rag_proc.terminate()


# ------------------------------------------------------------------ background jobs
ProgressFn = Callable[[int, int, str], None]


def run_job(fn: Callable[[ProgressFn], dict]) -> str:
    """Run `fn(progress)` in a daemon thread; poll via GET /api/jobs/{id}."""
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "status": "running", "progress": {"done": 0, "total": 0, "current": ""}, "result": None, "error": None}
    _jobs[jid] = job

    def progress(done: int, total: int, current: str) -> None:
        job["progress"] = {"done": done, "total": total, "current": current}

    def target() -> None:
        try:
            job["result"] = fn(progress)
            job["status"] = "done"
        except Exception as exc:
            log.exception("job %s failed", jid)
            job["status"], job["error"] = "error", f"{type(exc).__name__}: {exc}"

    threading.Thread(target=target, daemon=True).start()
    return jid


def get_job(jid: str) -> dict | None:
    return _jobs.get(jid)


# ------------------------------------------------------------------ human-review sessions
def park_review(thread_id: str, graph, config) -> None:
    _review_sessions[thread_id] = (graph, config)


def take_review(thread_id: str):
    return _review_sessions.pop(thread_id, None)
