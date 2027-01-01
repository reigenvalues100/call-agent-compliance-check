"""PII masking applied BEFORE any text leaves the machine (NF-5 / T-3 / T-4).

Never touches amounts, rates or percentages. Names are not masked by regex; pass
known names via `names=` (e.g. the customer name from CRM metadata).
"""
from __future__ import annotations

import re

from cac.schemas import Call

_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("AADHAAR", re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{9}(?!\d)")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("OTP", re.compile(r"(?i)(otp(?:\s+is|:)?\s*)(\d{4,8})\b")),
    ("ACCOUNT", re.compile(r"(?i)(account(?:\s+(?:number|no\.?))?\s*(?:is|:)?\s*)(\d{9,18})\b")),
]


def mask_text(text: str, names: list[str] | None = None) -> tuple[str, list[dict]]:
    found: list[dict] = []
    out = text
    for label, pat in _PATTERNS:
        def repl(m: re.Match, label=label) -> str:
            found.append({"type": label, "value": m.group(0)})
            if label in ("OTP", "ACCOUNT"):
                return f"{m.group(1)}[{label}]"
            return f"[{label}]"
        out = pat.sub(repl, out)
    for name in names or []:
        pat = re.compile(re.escape(name), re.I)
        if pat.search(out):
            found.append({"type": "NAME", "value": name})
            out = pat.sub("[NAME]", out)
    return out, found


def mask_call(call: Call, names: list[str] | None = None) -> tuple[Call, list[dict]]:
    """Return a masked copy plus the (local-only) mapping of what was removed."""
    masked = call.model_copy(deep=True)
    removed: list[dict] = []
    for t in masked.turns:
        new, found = mask_text(t.text, names)
        if found:
            t.text, t.pii_masked = new, True
            removed += [{"turn_id": t.turn_id, **f} for f in found]
    return masked, removed
