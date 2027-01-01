"""Risk score (O-3) and HITL gating (W-5). Formula is deliberately simple and documented."""
from __future__ import annotations

from datetime import time

from cac.schemas import Finding

WEIGHTS = {"low": 5, "medium": 12, "high": 25, "critical": 40}
HITL_MIN_SEVERITY = {"high", "critical"}
HITL_CONFIDENCE_BELOW = 0.6


def needs_hitl(f: Finding) -> bool:
    if f.verdict == "compliant":
        return False
    return f.severity in HITL_MIN_SEVERITY or f.confidence < HITL_CONFIDENCE_BELOW


def risk_score(findings: list[Finding]) -> tuple[int, str]:
    """Sum of severity weights per distinct (turn, claim_type) finding; needs_review counts half. Capped at 100."""
    total = 0.0
    for f in findings:
        if f.review_status == "rejected" or f.verdict in ("compliant", "unverifiable"):
            continue
        w = WEIGHTS[f.severity]
        total += w if f.verdict == "violation" else w / 2
    score = int(min(100, round(total)))
    band = "critical" if score >= 70 else "high" if score >= 40 else "medium" if score >= 15 else "low"
    return score, band


def within_window(start_time: str | None, window: list[str] | tuple[str, str], customer_requested: bool = False) -> bool | None:
    """True if a call starting at "HH:MM" is inside [start, end] (inclusive) or the customer asked for it; None = unknown."""
    if not start_time:
        return None
    hh, mm = (int(x) for x in start_time.split(":")[:2])
    lo = time(*(int(x) for x in window[0].split(":")))
    hi = time(*(int(x) for x in window[1].split(":")))
    return (lo <= time(hh, mm) <= hi) or customer_requested


def check_calling_hours(start_time: str | None, customer_requested: bool = False) -> bool | None:
    """RBI 85N(4) window (09:00-19:00); kept for callers that only need the default window."""
    return within_window(start_time, ("09:00", "19:00"), customer_requested)


def number_matches(caller_number: str, prefixes: list[str]) -> bool:
    """True if the calling number starts with one of the required series, ignoring spaces, '+' and the 91 / 0 country or trunk prefix."""
    digits = "".join(ch for ch in caller_number if ch.isdigit())
    for prefix in ("91", "0"):
        if digits.startswith(prefix) and not any(digits.startswith(p) for p in prefixes):
            digits = digits[len(prefix):]
    return any(digits.startswith(p) for p in prefixes)
