"""Decide which diarized speaker is the AGENT (caller from the institution) and which is the CUSTOMER (recipient).

Acoustic clustering only yields anonymous labels (spk0 / spk1). The LLM reads what each label says and decides.
One request per call. Falls back to "first speaker = agent" if the LLM is unavailable or answers inconsistently.
Privacy: the transcript text is sent to the LLM provider; use only for data you may send (the bundled data is synthetic).
"""
from __future__ import annotations

SYSTEM = """You are given a phone-call transcript between two speakers whose names were anonymised as speaker labels.
Decide which label is the AGENT (the person calling on behalf of a bank / NBFC / finance company, who is selling, \
verifying, explaining products or collecting) and which is the CUSTOMER (the person receiving or making an enquiry \
call as a private individual). The call may be outbound or inbound, English / Hindi / Hinglish. Transcription errors \
and mid-sentence speaker switches are possible; judge by overall content, not by who spoke first.

Reply with JSON only: {"agent":"<label>","customer":"<label>","confidence":<0..1>,"reason":"<=20 words"}"""


def build_prompt(turns: list[dict], max_chars: int = 3500) -> str:
    lines, used = [], 0
    for t in turns:
        line = f"[{t['label'].upper()}] {t['text']}"
        if used + len(line) > max_chars:
            break
        lines.append(line)
        used += len(line)
    return "TRANSCRIPT:\n" + "\n".join(lines)


def heuristic_roles(turns: list[dict]) -> dict[str, str]:
    """First speaker = agent (agents normally open the call)."""
    labels = list(dict.fromkeys(t["label"] for t in turns))
    return {l: ("agent" if i == 0 else "customer") for i, l in enumerate(labels)}


def assign_roles(turns: list[dict], client=None, model: str | None = None) -> tuple[dict[str, str], dict]:
    """Return ({label: 'agent'|'customer'}, info). `turns` carry raw diarization labels."""
    labels = list(dict.fromkeys(t["label"] for t in turns))
    info: dict = {"method": "heuristic", "reason": "first speaker assumed to be the agent"}
    if len(labels) < 2:
        return {l: "agent" for l in labels}, {"method": "single-speaker"}
    if client is not None:
        try:
            out = client.chat_json(model, SYSTEM, build_prompt(turns), reasoning_effort="low", max_tokens=400)
            agent = str(out.get("agent", "")).lower()
            cust = str(out.get("customer", "")).lower()
            if agent in labels and cust in labels and agent != cust:
                return {agent: "agent", cust: "customer", **{l: "customer" for l in labels if l not in (agent, cust)}}, \
                    {"method": "llm", "model": model, "confidence": out.get("confidence"), "reason": str(out.get("reason", ""))[:200]}
            info["reason"] = f"LLM answer inconsistent ({out}); used heuristic"
        except Exception as exc:
            info["reason"] = f"LLM failed ({type(exc).__name__}); used heuristic"
    return heuristic_roles(turns), info
