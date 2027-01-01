"""Minimal Groq client (OpenAI-compatible endpoint).

Features: disk cache (re-runs are free), 429 backoff, token accounting, and a sliding-window throttle that keeps
us under the free tier's tokens-per-minute cap (limits observed on this key: 8000 TPM and 100 requests per
window, shared across models - re-check with the `x-ratelimit-*` response headers).
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from pathlib import Path

import httpx

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


class LlmError(RuntimeError):
    pass


class GroqClient:
    def __init__(self, api_key: str, cache_dir: Path, *, transport: httpx.BaseTransport | None = None,
                 max_retries: int = 4, sleep=time.sleep, clock=time.monotonic,
                 token_budget: int | None = None, tpm_budget: int | None = None):
        if not api_key:
            raise LlmError("GROQ_API_KEY is not set")
        self._http = httpx.Client(timeout=120, transport=transport,
                                  headers={"Authorization": f"Bearer {api_key}"})
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_retries, self._sleep, self._clock = max_retries, sleep, clock
        self.usage = {"calls": 0, "cache_hits": 0, "prompt_tokens": 0, "completion_tokens": 0, "throttle_wait_s": 0.0}
        self.token_budget = token_budget
        self.tpm_budget = tpm_budget
        self._window: deque[tuple[float, int]] = deque()  # (time, tokens)
        self.last_headers: dict = {}

    # -- throttle ---------------------------------------------------------
    def _wait_for_capacity(self, est_tokens: int) -> None:
        if not self.tpm_budget:
            return
        while True:
            now = self._clock()
            while self._window and now - self._window[0][0] >= 60:
                self._window.popleft()
            used = sum(t for _, t in self._window)
            if used + est_tokens <= self.tpm_budget or not self._window:
                return
            wait = 60 - (now - self._window[0][0]) + 0.5
            self.usage["throttle_wait_s"] += wait
            self._sleep(wait)

    def chat_json(self, model: str, system: str, user: str, *, temperature: float = 0.0,
                  max_tokens: int = 1800, reasoning_effort: str | None = None) -> dict:
        body: dict = {
            "model": model, "temperature": temperature, "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if reasoning_effort and model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = reasoning_effort
        key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        f = self.cache_dir / f"{key}.json"
        if f.exists():
            self.usage["cache_hits"] += 1
            return json.loads(f.read_text(encoding="utf-8"))
        if self.token_budget is not None and \
                self.usage["prompt_tokens"] + self.usage["completion_tokens"] >= self.token_budget:
            raise LlmError("token budget exhausted")
        est = int((len(system) + len(user)) / 3.2) + max_tokens
        self._wait_for_capacity(est)
        delay = 2.0
        for attempt in range(self.max_retries + 1):
            r = self._http.post(GROQ_URL, json=body)
            self.last_headers = {h.replace("x-ratelimit-", ""): v for h, v in r.headers.items()
                                 if h.startswith("x-ratelimit")}
            if r.status_code == 429 and attempt < self.max_retries:
                self._sleep(max(float(r.headers.get("retry-after", delay)), 0))
                delay *= 2
                continue
            if r.status_code >= 400:
                raise LlmError(f"Groq HTTP {r.status_code}: {r.text[:200]}")
            data = r.json()
            u = data.get("usage", {})
            used = u.get("prompt_tokens", 0) + u.get("completion_tokens", 0)
            self._window.append((self._clock(), used))
            self.usage["calls"] += 1
            self.usage["prompt_tokens"] += u.get("prompt_tokens", 0)
            self.usage["completion_tokens"] += u.get("completion_tokens", 0)
            try:
                out = json.loads(data["choices"][0]["message"]["content"])
            except (KeyError, ValueError, TypeError) as exc:
                raise LlmError(f"Invalid JSON from model: {exc}") from exc
            f.write_text(json.dumps(out), encoding="utf-8")
            return out
        raise LlmError("retries exhausted")
