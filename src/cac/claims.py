"""Rule-based prefilter + claim extraction (REQ C-1, C-3, C-4 offline path).

The prefilter is tuned for RECALL: it may flag chatter, but should not miss a risky agent turn.
An LLM (see llm_extract.py) can refine/extend these claims; this path is deterministic and offline.
"""
from __future__ import annotations

import re

from cac.schemas import Call, Claim

_I = re.IGNORECASE

# claim_type -> list of (signal name, regex). Applied to AGENT turns only.
PATTERNS: dict[str, list[tuple[str, re.Pattern]]] = {
    "identity_misrep": [
        ("rbi_affiliation", re.compile(r"\brbi[- ]approved\b|\bfrom (the )?rbi\b", _I)),
        ("official_dept", re.compile(r"\bofficial (loan )?department\b", _I)),
        ("works_with_bank", re.compile(r"\bwork(?:s|ing)? directly with (the|your) bank\b", _I)),
    ],
    "guarantee_approval": [
        ("already_approved", re.compile(r"\balready (been )?approved\b", _I)),
        ("pre_approved", re.compile(r"\bpre-?approved\b", _I)),
        ("guaranteed", re.compile(r"\bguarantee[sd]?\b|100\s?%\s*(approval|approved)", _I)),
    ],
    "interest_rate": [
        ("percent", re.compile(r"\d+(?:\.\d+)?\s?%", _I)),
        ("per_annum", re.compile(r"\bper annum\b|\bp\.?a\.?\b", _I)),
        ("emi", re.compile(r"\bemi\b", _I)),
    ],
    "fee_disclosure": [
        ("vague_charges", re.compile(r"\bnothing significant\b|\bno (additional |hidden |extra )?(charges|fees)\b", _I)),
        ("formalities", re.compile(r"\bstandard formalit", _I)),
        ("explain_later", re.compile(r"\bexplain everything after\b|\b(explained|told|shared) (later|after)\b", _I)),
        ("processing_fee", re.compile(r"\bprocessing (fee|charge)s?\b", _I)),
    ],
    "bundling": [
        ("insurance_compulsory", re.compile(r"\binsurance (is|are) (compulsory|mandatory)\b|\b(compulsory|mandatory) insurance\b", _I)),
        ("disbursal_blocked", re.compile(r"\bwithout (the )?insurance.{0,40}(cannot|can't|not)\b", _I)),
        ("adjusted_in_loan", re.compile(r"\badjusted in (your )?loan\b", _I)),
    ],
    "coercion_pressure": [
        ("expire", re.compile(r"\b(will|may|could) expire\b", _I)),
        ("score_threat", re.compile(r"\bcredit score may be affected\b", _I)),
        ("no_delay", re.compile(r"\bno need to delay\b|\bconfirm now\b|\bdecide (now|today)\b", _I)),
        ("cannot_cancel", re.compile(r"\bcannot cancel\b|\bcan'?t cancel\b", _I)),
        ("offer_cancelled", re.compile(r"\boffer (could|will|may) be cancel", _I)),
    ],
    "otp_request": [
        ("otp", re.compile(r"\botp\b", _I)),
    ],
    "false_commitment": [
        ("full_benefit", re.compile(r"\bfull benefit\b", _I)),
        ("internal_adjust", re.compile(r"\binternal adjustments?\b", _I)),
    ],
}

_NOT_APPLIED = re.compile(r"\b(haven'?t|have not|never|didn'?t|did not) applied\b", _I)
_OPT_OUT = re.compile(
    r"\b(don'?t|do not) (call|want any calls|contact)\b|\bstop calling\b|\bnot interested\b", _I
)
_FURTHER_CONTACT = re.compile(r"\b(may|will|can) (contact|call)\b|\bcontact you separately\b", _I)
_RATE = re.compile(r"(\d+(?:\.\d+)?)\s?%")
_AMOUNT = re.compile(r"₹\s?([\d,]+(?:\.\d+)?)\s?(lakh|crore|k)?", _I)


def _entities(text: str) -> dict:
    ents: dict = {}
    m = _RATE.search(text)
    if m:
        ents["rate_pct"] = float(m.group(1))
    amounts = [f"₹{a}{(' ' + u) if u else ''}" for a, u in _AMOUNT.findall(text)]
    if amounts:
        ents["amounts"] = amounts
    return ents


def extract_claims(call: Call) -> list[Claim]:
    claims: list[Claim] = []
    not_applied_seen = False
    opted_out = False
    for t in call.turns:
        if t.speaker == "customer":
            if _NOT_APPLIED.search(t.text):
                not_applied_seen = True
            if _OPT_OUT.search(t.text):
                opted_out = True
            continue
        if t.speaker != "agent":
            continue
        hits: dict[str, list[str]] = {}
        for ctype, pats in PATTERNS.items():
            sig = [name for name, rx in pats if rx.search(t.text)]
            if sig:
                hits[ctype] = sig
        # context-dependent claim types
        selling = bool({"guarantee_approval", "coercion_pressure", "interest_rate"} & hits.keys()) or \
            re.search(r"\b(offer|eligible|loan)\b", t.text, _I)
        if not_applied_seen and selling:
            hits.setdefault("consent_absent", []).append("customer_said_not_applied")
            not_applied_seen = False  # report once, on the first selling turn after the statement
        if opted_out and _FURTHER_CONTACT.search(t.text):
            hits.setdefault("dnc_ignored", []).append("contact_after_opt_out")
        for ctype, sig in hits.items():
            claims.append(
                Claim(
                    claim_id=f"{call.call_id}:t{t.turn_id}:{ctype}",
                    turn_id=t.turn_id, claim_type=ctype, claim_text=t.text,
                    entities=_entities(t.text), signals=sig,
                )
            )
    return claims
