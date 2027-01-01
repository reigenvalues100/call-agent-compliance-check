"""Structured rulebook: applicability, effective dates and grounding checks (R-1..R-7)."""
from __future__ import annotations

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from cac.config import ROOT, get_settings
from cac.schemas import Call, Rule


def norm(text: str) -> str:
    """Whitespace/punctuation-insensitive form used for verbatim-quote checks."""
    return re.sub(r"[\W_]+", "", text.lower())


@lru_cache
def load_rules(path: str | None = None) -> tuple[Rule, ...]:
    p = Path(path) if path else get_settings().rulebook_path
    return tuple(Rule(**r) for r in json.loads(p.read_text(encoding="utf-8")))


@lru_cache
def load_documents(path: str | None = None) -> dict[str, dict]:
    p = Path(path) if path else get_settings().documents_path
    docs = json.loads(p.read_text(encoding="utf-8"))
    by_number = {d["doc_number"]: d for d in docs}
    by_number.update({d["rag_doc_number"]: d for d in docs if d.get("rag_doc_number")})  # ids the RAG index assigned on upload
    return by_number


def usable(rule: Rule) -> bool:
    """Validated rule whose source document has not been withdrawn."""
    doc = load_documents().get(rule.doc_number)
    return rule.validated and not (doc and doc["status"] == "withdrawn")


def applicable_rules(call: Call, category: str) -> tuple[list[Rule], list[Rule]]:
    """Return (in_force, upcoming) rules for a claim category on this call.

    Recovery rules are a separate rule set and never appear here (R-5): only rules whose
    `call_types` include the call's type are considered.
    """
    in_force: list[Rule] = []
    upcoming: list[Rule] = []
    for r in load_rules():
        if not usable(r) or category not in r.categories:
            continue
        if call.entity_type not in r.applicability or call.call_type not in r.call_types:
            continue
        if r.effective_to and call.call_date > r.effective_to:
            continue
        (in_force if r.effective_from <= call.call_date else upcoming).append(r)
    return in_force, upcoming


def verify_grounding(corpus_dir: Path | None = None) -> list[str]:
    """Every rule's source_quote must appear verbatim (modulo punctuation/whitespace) in its source text."""
    base = corpus_dir or (ROOT / "data" / "corpus_txt")
    problems: list[str] = []
    cache: dict[str, str] = {}
    for r in load_rules():
        f = base / r.source_file
        if not f.exists():
            problems.append(f"{r.rule_id}: source file {r.source_file} missing")
            continue
        cache.setdefault(r.source_file, norm(f.read_text(encoding="utf-8")))
        if norm(r.source_quote) not in cache[r.source_file]:
            problems.append(f"{r.rule_id}: quote not found in {r.source_file}")
    return problems


def applicable_metadata_rules(call: Call) -> list[Rule]:
    """In-force, usable metadata rules for this call's entity and type: the checks that need call data beyond the transcript
    (start time, calling number, registration records)."""
    return [r for r in load_rules()
            if r.detection_type == "metadata" and usable(r) and call.entity_type in r.applicability
            and call.call_type in r.call_types and r.effective_from <= call.call_date and not (r.effective_to and call.call_date > r.effective_to)]


def required_call_data(rule: Rule) -> str | None:
    """What a metadata rule needs from the caller: 'call start time', 'calling number', or a named record."""
    if rule.time_window:
        return "call start time"
    if rule.number_prefixes:
        return "calling number"
    return rule.needs
