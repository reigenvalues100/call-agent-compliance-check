"""Canonical data contracts (see REQUIREMENTS.md section 6)."""
from __future__ import annotations

from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Speaker = Literal["agent", "customer", "unknown"]
EntityType = Literal["commercial_bank", "nbfc"]
Verdict = Literal["compliant", "violation", "unverifiable", "needs_review"]
Severity = Literal["low", "medium", "high", "critical"]

SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3, "critical": 4}

CLAIM_TYPES = [
    "identity_misrep", "guarantee_approval", "interest_rate", "fee_disclosure",
    "bundling", "coercion_pressure", "consent_absent", "otp_request",
    "dnc_ignored", "false_commitment", "calling_hours", "promo_in_service_call",
]


class Turn(BaseModel):
    turn_id: int
    speaker: Speaker
    start: float
    end: Optional[float] = None
    text: str
    pii_masked: bool = False

    @property
    def ts(self) -> str:
        m, s = divmod(int(self.start), 60)
        return f"{m:02d}:{s:02d}"


class Call(BaseModel):
    call_id: str
    call_date: date
    entity_type: EntityType = "commercial_bank"
    call_type: str = "outbound_sales"
    source: Literal["text", "audio"] = "text"
    start_time: Optional[str] = None  # "HH:MM" local call start, for calling-hours checks
    caller_number: Optional[str] = None  # number the agent called FROM (e.g. "1600123456", "+91 140xxxxxxx"), for numbering-series checks
    turns: list[Turn]


class Claim(BaseModel):
    claim_id: str
    turn_id: int
    claim_type: str
    claim_text: str
    entities: dict[str, Any] = Field(default_factory=dict)
    signals: list[str] = Field(default_factory=list)
    origin: Literal["rules", "llm"] = "rules"


class Rule(BaseModel):
    rule_id: str
    regulator: str = "RBI"
    document: str
    doc_number: str
    source_file: str
    paragraph: str
    requirement: str
    source_quote: str
    categories: list[str]
    applicability: list[str]
    call_types: list[str] = ["outbound_sales"]
    effective_from: date
    effective_to: Optional[date] = None
    severity: Severity
    number_prefixes: Optional[list[str]] = None  # calling-number series this rule requires, e.g. ["140"] or ["1600"]
    needs: Optional[str] = None  # call data a metadata rule needs that no transcript carries (shown when it was not supplied)
    time_window: Optional[list[str]] = None  # ["HH:MM","HH:MM"]: local call-start window this rule allows (calling_hours rules)
    detection_type: Literal["lexical", "semantic", "omission", "metadata"] = "semantic"
    validated: bool = False
    notes: str = ""


class Evidence(BaseModel):
    rule_id: str
    doc_number: str
    paragraph: str
    quote: str
    in_force: bool
    effective_from: date
    retrieved: Optional[bool] = None  # did the RAG engine surface this rule's passage?
    chunk_id: Optional[str] = None
    chunk_section_ref: Optional[str] = None


class Finding(BaseModel):
    claim_id: str
    turn_id: int
    ts: str
    claim_type: str
    claim_text: str
    verdict: Verdict
    severity: Severity
    confidence: float
    rationale: str
    evidence: list[Evidence] = Field(default_factory=list)
    notices: list[str] = Field(default_factory=list)
    needs_hitl: bool = False
    review_status: Literal["not_required", "pending", "approved", "edited", "rejected"] = "not_required"
    reviewer_note: str = ""
    judge: str = "rules"


class Report(BaseModel):
    call_id: str
    call_date: date
    entity_type: str
    risk_score: int
    risk_band: str
    findings: list[Finding]
    summary: dict[str, Any] = Field(default_factory=dict)
    run: dict[str, Any] = Field(default_factory=dict)
