"""Compliance judge.

`RulesJudge` is the deterministic baseline: a claim type reflects a risk *signal* (by construction of the
prefilter patterns); the judge maps it to the rules that are in force for this entity and call date, attaches
verbatim rule text as evidence, and records whether the RAG engine retrieved that passage.

It deliberately does not pretend to understand semantics: `LlmJudge` (llm_judge.py) can confirm or overturn it.
Principles: never a violation without in-force, validated, verbatim-grounded rule text; rules not yet
effective produce `needs_review` + notice; types with no mapped rule (e.g. OTP request) are never silently
cleared.
"""
from __future__ import annotations

from cac.rag_client import RagClient, passage_supports_rule, retrieve_for_rules
from cac.rulebook import applicable_rules
from cac.schemas import SEVERITY_ORDER, Call, Claim, Evidence, Finding, Rule

# claim types where the pattern alone cannot establish a violation (needs KFS / numbers check)
NEEDS_REVIEW_TYPES = {"interest_rate"}
# high-risk signals with no RBI rule in the current corpus
UNMAPPED_SEVERITY = {"otp_request": "critical"}

QUERY_HINTS = {
    "identity_misrep": "agent falsely represents employer or affiliation, DSA misleading customer about organisation name",
    "guarantee_approval": "false unauthorised commitment, loan sold without explicit customer consent",
    "interest_rate": "upfront disclosure of interest rate, Key Facts Statement APR",
    "fee_disclosure": "upfront disclosure of fees charges, fees not mentioned in KFS cannot be charged",
    "bundling": "compulsory bundling of insurance with loan, fund purchase out of loan without consent",
    "coercion_pressure": "do not mislead or coerce the customer in purchase of product",
    "consent_absent": "product sold only with explicit customer consent",
    "otp_request": "customer privacy sharing OTP personal information consent",
    "dnc_ignored": "promotional communication only with explicit consent, do not disturb, withdraw consent",
    "promo_in_service_call": "service or transactional call containing promotional content is a promotional voice call",
    "false_commitment": "false unauthorised commitment misleading customer terms",
    "calling_hours": "telephonic contact between 09:00 and 19:00",
}


def _evidence(rule: Rule, in_force: bool, passages_hit: tuple[bool | None, str | None, str | None]) -> Evidence:
    retrieved, chunk_id, sec = passages_hit
    return Evidence(
        rule_id=rule.rule_id, doc_number=rule.doc_number, paragraph=rule.paragraph,
        quote=rule.source_quote, in_force=in_force, effective_from=rule.effective_from,
        retrieved=retrieved, chunk_id=chunk_id, chunk_section_ref=sec,
    )


class RulesJudge:
    name = "rules"

    def __init__(self, rag: RagClient, top_k: int = 8, offline: bool = False):
        self.rag, self.top_k, self.offline = rag, top_k, offline

    def judge(self, call: Call, claim: Claim, ts: str) -> Finding:
        in_force, upcoming = applicable_rules(call, claim.claim_type)
        notices: list[str] = []
        passages = []
        if not self.offline:
            query = f"{QUERY_HINTS.get(claim.claim_type, '')}. {claim.claim_text}"
            try:
                passages = retrieve_for_rules(self.rag, query, in_force + upcoming, claim.claim_text, self.top_k)
            except Exception as exc:  # RAG down must not lose the finding
                notices.append(f"RAG retrieval failed ({type(exc).__name__}); evidence not cross-checked.")
        else:
            notices.append("Offline mode: RAG retrieval skipped.")

        def hit(rule: Rule):
            if self.offline or not passages:
                return (None, None, None)
            for p in passages:
                if passage_supports_rule(p, rule):
                    return (True, p.chunk_id, p.section_ref)
            return (False, None, None)

        evidence = [_evidence(r, True, hit(r)) for r in in_force] + \
                   [_evidence(r, False, hit(r)) for r in upcoming]

        if in_force:
            sev = max((r.severity for r in in_force), key=SEVERITY_ORDER.get)
            if claim.claim_type in NEEDS_REVIEW_TYPES:
                verdict, conf = "needs_review", 0.5
                why = "Figures/terms were stated; compliance depends on the KFS and disclosed APR/charges, which the transcript does not show."
            else:
                verdict, conf = "violation", 0.7
                why = f"Statement matches risk signal(s) {claim.signals} governed by in-force rule(s) " \
                      + ", ".join(r.paragraph for r in in_force) + "."
            if upcoming:
                notices.append("Additional rule(s) take effect later: " + ", ".join(
                    f"{r.paragraph} ({r.effective_from})" for r in upcoming))
        elif upcoming:
            sev = max((r.severity for r in upcoming), key=SEVERITY_ORDER.get)
            verdict, conf = "needs_review", 0.5
            eff = min(r.effective_from for r in upcoming)
            why = f"Conduct is covered only by rule(s) not yet in force on {call.call_date} (effective {eff})."
            notices.append("Upcoming-rule notice: " + ", ".join(r.paragraph for r in upcoming))
        else:
            sev = UNMAPPED_SEVERITY.get(claim.claim_type, "medium")
            verdict, conf = "needs_review", 0.4
            why = "High-risk signal but no validated, applicable rule in the current corpus; routed to a human."
            notices.append(f"No rule mapped for '{claim.claim_type}' for entity '{call.entity_type}'.")

        if evidence and not self.offline and passages and not any(e.retrieved for e in evidence):
            notices.append("RAG retrieval did not surface any of the mapped rule passages (possible retrieval miss).")

        return Finding(
            claim_id=claim.claim_id, turn_id=claim.turn_id, ts=ts, claim_type=claim.claim_type,
            claim_text=claim.claim_text, verdict=verdict, severity=sev, confidence=conf,
            rationale=why, evidence=evidence, notices=notices, judge=self.name,
        )
