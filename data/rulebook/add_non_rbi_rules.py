"""HISTORICAL seed script (rules.json is now the source of truth: later edits such as number_prefixes, needs and
TRAI_TCCCPR_CLI_140 were made there directly; this script never overwrites existing rules).
One-off, idempotent: append the TRAI / DPDP / RBI-recovery rules to rules.json after verifying each quote.

Run from the project root:  python data/rulebook/add_non_rbi_rules.py
Each `source_quote` must appear verbatim (whitespace-normalised) in data/corpus_txt/<source_file>, or the script aborts.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "data" / "rulebook" / "rules.json"
CORPUS = ROOT / "data" / "corpus_txt"
norm = lambda t: re.sub(r"\s+", " ", t.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')).strip().lower()

BOTH = ["commercial_bank", "nbfc"]
TRAI_DOC = "Telecom Commercial Communications Customer Preference Regulations, 2018 (consolidated to 21 May 2026)"
TRAI_NO = "TRAI/TCCCPR-2018 (6 of 2018)"
TRAI_SRC = "trai_tcccpr_consolidated_2026-05.txt"
DPDP_ACT = "Digital Personal Data Protection Act, 2023 (22 of 2023)"
DPDP_EFFECTIVE = "2027-05-13"   # DPDP Rules 2025, rule 1(4): consent/notice rules start 18 months after 13 Nov 2025

NEW = [
    # ---------------------------------------------------------------- TRAI
    dict(rule_id="TRAI_TCCCPR_TIMEBAND", regulator="TRAI", document=TRAI_DOC, doc_number=TRAI_NO, source_file=TRAI_SRC,
         paragraph="Schedule II, item 3, Note-1",
         requirement="Promotional calls are blocked by default 00:00-10:00 and 21:00-24:00 for every customer, so promotional/sales calls belong in 10:00-21:00.",
         source_quote="Time Bands (i), (ii), (iii) and (ix) shall be default OFF for all customers",
         categories=["calling_hours"], applicability=BOTH, effective_from="2018-07-19", severity="medium",
         time_window=["10:00", "21:00"], detection_type="metadata", validated=True,
         notes="Applies to promotional voice calls. Time bands (i)-(iii) = 00:00-10:00, (ix) = 21:00-24:00. Needs call start time."),
    dict(rule_id="TRAI_TCCCPR_PROMO_MIXED", regulator="TRAI", document=TRAI_DOC, doc_number=TRAI_NO, source_file=TRAI_SRC,
         paragraph="Regulation 2(1), 'Promotional voice call'",
         requirement="A service/transactional call that also carries promotional content is a promotional voice call and must follow the promotional-call rules.",
         source_quote="if promotional content is mixed with any type of commercial Voice Call, such voice call shall be treated as a Promotional Voice Call",
         categories=["promo_in_service_call"], applicability=BOTH, effective_from="2018-07-19", severity="high",
         detection_type="semantic", validated=True),
    dict(rule_id="TRAI_TCCCPR_PROMO_DELIVERY", regulator="TRAI", document=TRAI_DOC, doc_number=TRAI_NO, source_file=TRAI_SRC,
         paragraph="Regulation 2(1), 'Promotional voice call' (Explanation)",
         requirement="Promotional calls may only go to subscribers who have not blocked promotional calls (DND preference) or who gave consent.",
         source_quote="These calls shall only be delivered to Subscribers who have not blocked their preference",
         categories=["dnc_ignored", "consent_absent"], applicability=BOTH, effective_from="2018-07-19", severity="high",
         detection_type="semantic", validated=True,
         notes="DND status of the called number is not visible in a transcript; the agent's behaviour after a refusal is."),
    dict(rule_id="TRAI_TCCCPR_EXPLICIT_CONSENT", regulator="TRAI", document=TRAI_DOC, doc_number=TRAI_NO, source_file=TRAI_SRC,
         paragraph="Regulation 2(1), 'Explicit consent'",
         requirement="Explicit consent for promotional contact must be verified directly from the recipient in a robust, verifiable way and recorded.",
         source_quote="such consent as has been verified directly from the Recipient in a robust and verifiable manner",
         categories=["consent_absent"], applicability=BOTH, effective_from="2018-07-19", severity="medium",
         detection_type="semantic", validated=True),
    dict(rule_id="TRAI_DIR_1600_BANKS", regulator="TRAI", document="TRAI Direction on mandatory adoption of 1600-series numbers by RBI, SEBI and PFRDA regulated entities (19 Nov 2025)",
         doc_number="TRAI F. No. G-6/(8)/2025-QoS-Part(1) (E-18071)", source_file="trai_direction_1600_bfsi_2025-11-19.txt",
         paragraph="Direction para 8(iii), Annexure-I Phase-I",
         requirement="Commercial banks must make service/transactional voice calls only from 1600-series numbers (even with customer consent) from 1 Jan 2026.",
         source_quote="shall not be permitted to initiate any service or transactional voice calls, even with the explicit or inferred consent of customers",
         categories=[], applicability=["commercial_bank"], call_types=["outbound_sales", "collections"], effective_from="2026-01-01", severity="medium",
         detection_type="metadata", validated=True,
         notes="Needs the calling number, which transcripts do not carry. Sales calls use 140-series numbers instead (not in this corpus)."),
    dict(rule_id="TRAI_DIR_1600_NBFC", regulator="TRAI", document="TRAI Direction on mandatory adoption of 1600-series numbers by RBI, SEBI and PFRDA regulated entities (19 Nov 2025)",
         doc_number="TRAI F. No. G-6/(8)/2025-QoS-Part(1) (E-18071)", source_file="trai_direction_1600_bfsi_2025-11-19.txt",
         paragraph="Direction para 8(iii), Annexure-I Phases II-III",
         requirement="NBFCs must make service/transactional voice calls only from 1600-series numbers: large NBFCs from 1 Feb 2026, the rest from 1 Mar 2026.",
         source_quote="shall not be permitted to initiate any service or transactional voice calls, even with the explicit or inferred consent of customers",
         categories=[], applicability=["nbfc"], call_types=["outbound_sales", "collections"], effective_from="2026-03-01", severity="medium",
         detection_type="metadata", validated=True,
         notes="Date is the later (1 Mar 2026) phase; NBFCs above Rs 5,000 crore assets were due 1 Feb 2026. Needs the calling number."),
    # ---------------------------------------------------------------- DPDP
    dict(rule_id="DPDP_ACT_6_1", regulator="MeitY", document=DPDP_ACT, doc_number="DPDP Act 2023 (22 of 2023)", source_file="dpdp_act_2023.txt",
         paragraph="Section 6(1)",
         requirement="Consent to use personal data must be free, specific, informed, unconditional and unambiguous, with a clear affirmative action, for a specified purpose.",
         source_quote="free, specific, informed, unconditional and unambiguous with a clear affirmative action",
         categories=["consent_absent", "coercion_pressure"], applicability=BOTH, effective_from=DPDP_EFFECTIVE, severity="high",
         detection_type="semantic", validated=True,
         notes="Operative once DPDP Rules 3, 5-16 commence (rule 1(4): 18 months after 13 Nov 2025). The Act-section commencement notification is not in the corpus; the rules date is used."),
    dict(rule_id="DPDP_ACT_5_1", regulator="MeitY", document=DPDP_ACT, doc_number="DPDP Act 2023 (22 of 2023)", source_file="dpdp_act_2023.txt",
         paragraph="Section 5(1)",
         requirement="Every request for consent must be accompanied or preceded by a notice saying what personal data, for what purpose, and how to withdraw or complain.",
         source_quote="shall be accompanied or preceded by a notice given by the Data Fiduciary to the Data Principal",
         categories=["consent_absent"], applicability=BOTH, effective_from=DPDP_EFFECTIVE, severity="medium",
         detection_type="omission", validated=True, notes="Same commencement caveat as DPDP_ACT_6_1."),
    dict(rule_id="DPDP_ACT_6_4", regulator="MeitY", document=DPDP_ACT, doc_number="DPDP Act 2023 (22 of 2023)", source_file="dpdp_act_2023.txt",
         paragraph="Section 6(4)",
         requirement="A customer can withdraw consent at any time, as easily as it was given.",
         source_quote="shall have the right to withdraw her consent at any time, with the ease of doing so being comparable to the ease with which such consent was given",
         categories=["dnc_ignored"], applicability=BOTH, effective_from=DPDP_EFFECTIVE, severity="high",
         detection_type="semantic", validated=True, notes="Same commencement caveat as DPDP_ACT_6_1."),
    # ---------------------------------------------------------------- RBI recovery (collections calls)
    dict(rule_id="RBI_CB_RBC25_445", regulator="RBI", document="Commercial Banks - Responsible Business Conduct Directions, 2025", doc_number="RBI/DOR/2025-26/170",
         source_file="cb_rbc_2025.txt", paragraph="445",
         requirement="No intimidation, harassment, threats, anonymous or persistent calls, contacting family/friends about the debt, or calling for recovery before 8:00 a.m. or after 7:00 p.m.",
         source_quote="calling the borrower before 8:00 a.m. and after 7:00 p.m. for recovery of overdue loans",
         categories=["calling_hours", "coercion_pressure", "identity_misrep"], applicability=["commercial_bank"], call_types=["collections"],
         effective_from="2024-10-01", severity="high", time_window=["08:00", "19:00"], detection_type="semantic", validated=True,
         notes="Replaces the 2022 recovery-agents circular (RBI/2022-23/108, withdrawn). Not applicable to microfinance loans."),
    dict(rule_id="RBI_NBFC_RBC25_100", regulator="RBI", document="NBFC - Responsible Business Conduct Directions, 2025", doc_number="RBI/DOR/2025-26/362",
         source_file="nbfc_rbc_2025.txt", paragraph="100",
         requirement="No intimidation, harassment, threats, anonymous or persistent calls, contacting family/friends about the debt, or calling for recovery before 8:00 a.m. or after 7:00 p.m.",
         source_quote="calling the borrower before 8:00 a.m. and after 7:00 p.m. for recovery of overdue loans",
         categories=["calling_hours", "coercion_pressure", "identity_misrep"], applicability=["nbfc"], call_types=["collections"],
         effective_from="2025-11-28", severity="high", time_window=["08:00", "19:00"], detection_type="semantic", validated=True,
         notes="Not applicable to microfinance loans."),
    dict(rule_id="RBI_NBFC_RBC25_101_1", regulator="RBI", document="NBFC - Responsible Business Conduct Directions, 2025", doc_number="RBI/DOR/2025-26/362",
         source_file="nbfc_rbc_2025.txt", paragraph="101(1)",
         requirement="NBFCs may use only telemarketers registered under TRAI's guidelines for all promotional/telemarketing activity.",
         source_quote="NBFCs shall engage only those telemarketers who are registered in terms of the guidelines issued by TRAI",
         categories=[], applicability=["nbfc"], call_types=["outbound_sales"], effective_from="2025-11-28", severity="medium",
         detection_type="metadata", validated=True, notes="Needs the telemarketer registration record, not visible in a transcript."),
]


def main() -> int:
    rules = json.loads(RULES.read_text(encoding="utf-8"))
    have = {r["rule_id"] for r in rules}
    bad = 0
    for r in NEW:
        text = norm((CORPUS / r["source_file"]).read_text(encoding="utf-8", errors="ignore"))
        if norm(r["source_quote"]) not in text:
            print("QUOTE NOT FOUND:", r["rule_id"]); bad += 1
    if bad:
        return 1
    for r in NEW:
        if r["rule_id"] not in have:
            rules.append(r)
    RULES.write_text(json.dumps(rules, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"rules.json now has {len(rules)} rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
