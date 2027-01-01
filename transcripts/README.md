# Synthetic Sales-Call Compliance Transcripts

Synthetic test transcripts and annotations for evaluating an AI sales-call compliance engine (paired with the RBI Regulations Tracking RAG System).

## Files in This Folder

- `CALL_00001_non_compliant_personal_loan.txt` — Raw timestamped outbound sales call transcript (ready to feed into an ASR/compliance/LangGraph pipeline).
- `CALL_00001_annotations.json` — Structured ground-truth annotations for all 11 flagged statements.
- `CALL_00001_expected_evaluation.json` — Example structured evaluator output JSON (`overall_status`, `risk_score`, `violations`, `recommended_action`).
- `README.md` — Scenario details, violation table, regulatory context, 12-scenario test matrix, and verdict guidelines.

---

## Sample Case: `CALL_00001` (Non-Compliant Sales Call)

- **Institution:** ABC Finance (fictional NBFC)
- **Agent:** Rahul
- **Customer:** Amit Sharma
- **Products:** Personal loan + optional credit protection insurance
- **Call type:** Outbound sales
- **Objective:** Agent tries to sell a ₹5 lakh personal loan.

### 1. Violation Annotation Table

| Timestamp | Agent Statement | Potential Violation | Severity |
|---|---|---|---|
| 00:08 | "RBI-approved loan department" | False institutional representation | Critical |
| 00:08 | "Loan already approved" | False/unauthorised approval claim | High |
| 00:30 | "Special offer expires today" | False urgency | High |
| 00:43 | "Only 9% interest" | Potential misleading rate disclosure | High |
| 00:52 | "Nothing significant" | Concealment of fees/charges | High |
| 01:04 | "Insurance is compulsory" | Compulsory bundling | Critical |
| 01:17 | "Full benefit of ₹5 lakh" | Potential misleading disbursement representation | High |
| 01:26 | "Credit score may be affected" | Coercive/misleading statement | Critical |
| 01:37 | "Tell me your OTP" | Potentially unsafe credential solicitation | Critical |
| 01:54 | "You cannot cancel" | False claim restricting customer choice | High |
| 02:03 | "Insurance department may contact you" | Ignoring do-not-contact preference | High |

### Regulatory Basis & Caveats

- RBI's NBFC Responsible Business Conduct Directions, 2025 (mis-selling, consent, disclosures, DSA/DMA conduct): [Official NBFC Directions](https://www.rbi.org.in/scripts/NotificationUser.aspx/Scripts/NotificationUser.aspx?Id=13493)
- Bank equivalent (marketing, explicit consent, prevention of mis-selling): [Official Bank Directions](https://rbi.org.in/Scripts/NotificationUser.aspx?Id=13485&Mode=0)
- **Important distinction:** OTP solicitation is a serious security red flag, but the transcript alone does not establish a specific RBI violation in every context. Your evaluator should separately check the applicable authentication policy and whether the agent requested an OTP, PIN, or password.
- All regulatory mappings in `CALL_00001_expected_evaluation.json` are illustrative; a production rulebook must validate the exact applicable provision and effective date for each institution.

---

## 2. Three-State Verdict Model (Reducing False Positives)

Do **not** mark missing details as automatic violations when disclosures might occur via another channel/stage (e.g., KFS document after the call). Use three outcomes:

- **`VIOLATION`** — Evidence in the call supports a breach.
- **`COMPLIANT`** — Evidence supports satisfaction of the requirement.
- **`INSUFFICIENT_EVIDENCE`** — The recording does not establish either outcome.

---

## 3. Recommended Test Dataset Matrix (12 Synthetic Scenarios)

| Test Case | Scenario | Expected Detection |
|---|---|---|
| TC01 | Agent misrepresents company identity | Identity violation |
| TC02 | Agent claims guaranteed loan approval | False commitment |
| TC03 | Agent hides processing fees | Incomplete disclosure |
| TC04 | Agent quotes incorrect interest rate | Misrepresentation |
| TC05 | Agent forces insurance with loan | Compulsory bundling |
| TC06 | Agent obtains consent without explaining product | Invalid/inadequate consent |
| TC07 | Agent pressures customer using false urgency | Coercion |
| TC08 | Agent ignores customer refusal | Consent violation |
| TC09 | Agent threatens credit-score damage | Misleading communication |
| TC10 | Agent discloses customer information to a relative | Privacy violation |
| TC11 | Agent requests OTP/PIN/password | Security red flag |
| TC12 | Agent promises an unauthorised waiver | False commitment |

**Dataset Recommendation:** Build at least **100–200 annotated synthetic calls** covering compliant, borderline, and non-compliant behaviour before developing the production evaluator. Include the exact regulatory paragraph, transcript evidence, severity, and human-reviewed label for every example.
