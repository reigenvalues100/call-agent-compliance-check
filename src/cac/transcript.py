"""Parse `[mm:ss] Agent: text` transcripts into the canonical Call schema."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from cac.schemas import Call, Turn

_LINE = re.compile(
    r"^\s*\[(?:(\d+):)?(\d{1,2}):(\d{2})\]\s*(Agent|Customer|Unknown)\s*:\s*(.*)$", re.I
)


def parse_transcript(
    text: str,
    *,
    call_id: str,
    call_date: date,
    entity_type: str = "commercial_bank",
    call_type: str = "outbound_sales",
    start_time: str | None = None,
    caller_number: str | None = None,
) -> Call:
    turns: list[Turn] = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        m = _LINE.match(raw)
        if m:
            hh, mm, ss, who, body = m.groups()
            start = int(hh or 0) * 3600 + int(mm) * 60 + int(ss)
            turns.append(Turn(turn_id=len(turns), speaker=who.lower(), start=float(start), text=body.strip()))
        elif turns:  # continuation line
            turns[-1].text += " " + raw.strip()
        else:
            raise ValueError(f"Unparseable transcript line: {raw!r}")
    if not turns:
        raise ValueError("Transcript has no turns")
    for a, b in zip(turns, turns[1:]):
        a.end = b.start
    return Call(
        call_id=call_id, call_date=call_date, entity_type=entity_type,
        call_type=call_type, start_time=start_time, caller_number=caller_number, turns=turns,
    )


def load_transcript_file(path: str | Path, **kw) -> Call:
    p = Path(path)
    return parse_transcript(p.read_text(encoding="utf-8"), call_id=kw.pop("call_id", p.stem), **kw)
