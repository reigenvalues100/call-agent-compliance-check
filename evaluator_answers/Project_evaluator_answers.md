# Project evaluation: Sales-Call Compliance Agent

Answers to the *Project evaluator question bank* (600 questions), written from the project's own code, results and logs. Date: 2026-12-26.

**Project label (question I93): proof of concept.** One user, synthetic data, no production controls.

## How to read this

- Each answer states what the project actually did. Where something was not done, it says so (score 0 or 1) instead of guessing.
- **Self-score** uses the bank's own 0-3 guide: 0 no answer or nothing exists; 1 definitions or intent only; 2 a reasoned choice with some verifiable artefact; 3 trade-offs, numbers, a failure and a lesson, backed by data or tests.
- Evidence sits in `BASELINE_PERFORMANCE.md`, `PROJECT_LOG.md`, `evaluation/results/` and the 46 automated tests.
- Numbers come from small, synthetic data: 19 dev calls for compliance, 15 calls per speech condition, 26 rules for retrieval. The test split has never been run.

## Project snapshot

| Item | Value |
| --- | --- |
| What it does | Audio or transcript in; diarised, PII-masked, rule-checked, cited verdict with risk score and human review out |
| Regulations covered | RBI (banks and NBFCs, recovery), TRAI TCCCPR and 1600/1601 directions, DPDP Act and Rules: 27 rules, 14 indexed documents, 906 chunks |
| Models | Groq Whisper large-v3-turbo (speech), SpeechBrain ECAPA with agglomerative clustering (speakers), gpt-oss-20b (roles, extraction), gpt-oss-120b (judge) |
| Retrieval | BM25 plus hashing embeddings, rank fusion, lexical reranker, then a follow-up query per missed rule |
| Speech results | WER 4.5% and DER 2.25% (English telephony, 15 calls); roles 15/15 |
| Retrieval results | Rule quote found at top 3: 1.00 (coverage), 0.96 (requirement); claim-mapped rules reaching the judge: 52% to 100% |
| Compliance results (19 dev calls) | Review queue precision 0.72, recall 1.00, F1 0.84; keyword-only F1 0.24; 3-class macro-F1 0.41 |
| Tests | 46 pass |

## Scorecard

| Section | Self-score (average of 0-3) |
| --- | --- |
| 1. Business objective | 1.63 |
| 2. System design | 1.96 |
| 3. Data and modelling choices | 2.05 |
| 4. Evaluation and quality | 1.65 |
| 5. Production, security and cost | 1.39 |
| 6. Impact, ownership and defence | 2.34 |
| **All 600 questions** | **1.84** |

Answer counts by score: 3 = 174, 2 = 223, 1 = 134, 0 = 69.

**Strongest:** problem scoping and honest limits, speech and retrieval measurement, rulebook grounding with verified quotes, experiment records (including failed ones), the dev/test discipline.

**Weakest:** real users and business case (no evidence), production operations (persistence, security, monitoring, deployment, rollback), error-class analysis, and anything needing real calls or human-verified labels.

**Biggest single risk:** every compliance number comes from 19 synthetic dev calls whose labels are not human-verified, and precision (0.72) is not yet good enough to avoid reviewer overload.


## 1. Business objective

### Problem definition

**B1. What business problem does this project solve, in one sentence?**

Bank and NBFC compliance teams can review only a small sample of sales and collections calls by hand, so RBI, TRAI and DPDP breaches (missing disclosures, mis-selling, calls outside permitted hours, wrong calling series) go unseen until a complaint or an audit. This tool checks every call and sends only the doubtful ones to a person.

*Strong evidence looks like: Names a user, a pain and a consequence; no technology words.* **Self-score: 2/3**

**B2. How was the work done before this solution?**

Assumed process, not observed: QA staff listen to a random sample of calls against a checklist. I did not time or cost this and did not interview a QA team, so I have no measured baseline. The only measured baseline is my own keyword-rules version (review-queue F1 0.24).

*Strong evidence looks like: A mapped process with time, cost or error figures.* **Self-score: 1/3**

**B3. Who first asked for this, and what exactly did they ask for?**

There was no external requester. The project owner defined the brief: a speech-to-verdict compliance checker for Indian banking sales calls, built with free tools, covering agentic workflow, speech, retrieval and evaluation. The owner then chose the use case and scope (banks and NBFCs, outbound sales first, collections partly).

*Strong evidence looks like: A named role, and any gap between the request and the real need.* **Self-score: 1/3**

**B4. What evidence shows the problem is worth solving?**

Only indirect evidence: the dataset itself carries 66 non-compliant calls out of 100, and the regulations are real and in force. I have no client volume, complaint or penalty data. The problem is plausible but unproven for any real organisation.

*Strong evidence looks like: Volume, frequency, loss or complaint data.* **Self-score: 1/3**

**B5. What happens if nobody solves it?**

Not quantified. If nobody solves it, sampling-based QA keeps missing most violations. The size of that loss would need a client's call volume, sample rate and penalty history, none of which I have.

*Strong evidence looks like: A quantified cost of doing nothing, or honest low urgency.* **Self-score: 1/3**

**B6. What is the root cause, and what is only a symptom?**

Root cause: manual review does not scale with call volume, and rules are spread over several regulators' documents. Symptom: late discovery of breaches. The keyword baseline (F1 0.24) showed that wording variety, not missing rules, is the main technical cause.

*Strong evidence looks like: Observation or data that separates the two.* **Self-score: 2/3**

**B7. Which part of the problem did you leave out, and why?**

Left out on purpose: real-time in-call coaching, non-English audio (Hinglish transcripts exist but Hinglish audio is untested), agent scoring for HR, more than two speakers, and the NBFC telemarketer-registration rule (needs a registry record, not call data).

*Strong evidence looks like: A deliberate scope line tied to value or risk.* **Self-score: 3/3**

**B8. How did the problem statement change during the project?**

Three real changes. Started as an RBI-only RAG bot; the user added TRAI and DPDP; then I found that some rules need the calling number or call time, which a transcript lacks, so I added those inputs and a visible list of checks that could not run.

*Strong evidence looks like: A specific discovery that narrowed or corrected it.* **Self-score: 3/3**

**B9. Why is now the right time to solve this?**

Rules moved recently: TRAI direction on the 1600 series (Nov 2025), TRAI amendments (Sep and Nov 2026), DPDP Rules 2025 (phased to Nov 2026 and May 2027), RBI recovery rules consolidated in 2025-26. Cheap free-tier LLMs and Whisper make per-call checking affordable. This is my reading, not client data.

*Strong evidence looks like: A changed cost, rule, volume or capability.* **Self-score: 2/3**

**B10. What assumption, if false, would make the project pointless?**

Assumption: an LLM plus retrieved clauses can flag violations with high recall and tolerable precision. Checked on 19 dev calls: recall 1.00, precision 0.72. It held for recall, is weak on precision, and the test split is not yet run.

*Strong evidence looks like: One testable assumption and how it was checked.* **Self-score: 2/3**

### Users and stakeholders

**B11. Who uses the output, and what do they do next?**

The compliance reviewer reads the verdict, risk score and cited clauses, and then confirms or rejects each flagged item in the review panel. A rejected item drops out of the risk score. The next action (coach the agent, escalate to legal) is outside the tool.

*Strong evidence looks like: A named action taken after seeing the output.* **Self-score: 2/3**

**B12. How does the user differ from the buyer or sponsor?**

User is the QA or compliance reviewer; buyer would be the head of compliance or risk. I wrote no separate success measures for each. For the buyer: fewer missed breaches and fewer review hours; for the reviewer: a short, well-evidenced queue.

*Strong evidence looks like: Separate needs and success measures for each.* **Self-score: 1/3**

**B13. How many users did you speak to, and what did you learn?**

No users were interviewed. Feedback came only from the project owner. This is a gap.

*Strong evidence looks like: Real count, a surprise and a resulting change.* **Self-score: 0/3**

**B14. Who could be harmed or inconvenienced by this system?**

Agents (a false flag can affect their record), customers (a missed breach leaves them unprotected), and the bank (regulatory exposure). Mitigations: a human reviews high-severity flags, the verdict says Provisional until review, and no agent score is produced.

*Strong evidence looks like: Includes indirect groups, such as scored customers or agents.* **Self-score: 2/3**

**B15. Who had the power to stop the project?**

Compliance, legal and information security would have to approve a real rollout (call audio is personal data). None were involved; I only checked the regulations myself from the original texts.

*Strong evidence looks like: Risk, legal, security or operations engaged early.* **Self-score: 1/3**

**B16. Where do stakeholders disagree about success?**

No stakeholders to disagree. The nearest real conflict was recall against precision: compliance prefers catching everything, reviewers hate false alarms. I chose recall (1.00) and accepted precision of 0.72.

*Strong evidence looks like: A real conflict and how it was settled.* **Self-score: 1/3**

**B17. Which user group did you serve first, and why?**

Outbound sales calls first, because they carry the most rules, the dataset has the most examples (55 calls) and the regulatory risk is high. Collections is supported only partly.

*Strong evidence looks like: Reachable, frequent need with manageable risk.* **Self-score: 2/3**

**B18. What did users refuse to change in their workflow?**

Not tested with users. Likely constraints (not verified): reviewers stay in their call platform, and calling number and time must come automatically rather than by typing.

*Strong evidence looks like: A constraint that shaped the design.* **Self-score: 0/3**

**B19. How do you know users trust the output?**

No trust measurement. The review panel records confirm and reject actions, so an override rate could be computed, but there are no real users to generate it.

*Strong evidence looks like: Usage, override and verification behaviour, not only a survey.* **Self-score: 0/3**

**B20. Who owns the system after handover?**

Currently the project owner alone. A real handover needs a named compliance-engineering owner with budget for rule updates, because regulations change often.

*Strong evidence looks like: A named role with time, budget and skills.* **Self-score: 1/3**

### Goals and success metrics

**B21. What is the single metric that defines success?**

Proposed single metric: share of true violations in the review queue (recall) at a fixed reviewer workload. Current value on dev: recall 1.00 with precision 0.72 (review-queue F1 0.84). No target or date is set.

*Strong evidence looks like: Business outcome with unit, baseline, target and date.* **Self-score: 2/3**

**B22. How does the model metric connect to the business metric?**

Chain: recall means missed breaches; precision means wasted review minutes. Saved review time = calls not escalated x minutes per call. I have the model metrics but not the minutes or cost per call, so the chain is incomplete.

*Strong evidence looks like: A clear chain, for example precision to saved review hours.* **Self-score: 2/3**

**B23. What was the baseline before launch?**

Baselines measured on the same 19 dev calls: keyword rules only F1 0.24; AI with 14 RBI rules F1 0.93; AI with 27 rules F1 0.84. No pre-launch human baseline exists.

*Strong evidence looks like: Same definition and period, measured before the change.* **Self-score: 2/3**

**B24. How did you choose the target value?**

No principled target. A good one would be break-even: reviewer cost per call against expected penalty per missed breach. I did not compute it.

*Strong evidence looks like: Break-even, benchmark or capacity, not a round number.* **Self-score: 1/3**

**B25. Which guardrail metrics must not get worse?**

Guardrails I would hold: recall must not fall below 1.00 on dev, precision must not fall further, and every flag must carry a verified citation. Latency and cost guardrails are not defined.

*Strong evidence looks like: Complaints, risk, latency, cost or fairness.* **Self-score: 2/3**

**B26. Which leading indicator tells you early that it is working?**

Leading indicator: reviewer reject rate of flagged items (falling means precision is improving). It is captured by the review step but unused.

*Strong evidence looks like: Moves before the outcome and has been shown to relate.* **Self-score: 1/3**

**B27. How could someone game your success metric?**

An easy loophole: flag everything and reach recall 1.00. Balancing measure is precision. Another: the model could cite a real clause that does not support the claim, so citation correctness should also be reported.

*Strong evidence looks like: A plausible loophole and a balancing measure.* **Self-score: 2/3**

**B28. What result would you call a failure?**

Not agreed in advance. I would call it a failure if the test split gave recall below 0.9 or precision below 0.6.

*Strong evidence looks like: A threshold agreed before seeing the result.* **Self-score: 1/3**

**B29. Is the metric owned by your team or shared with others?**

The metric is owned by this project, but the business outcome (fewer breaches) depends on how the compliance team acts. I cannot attribute breach reduction to the tool.

*Strong evidence looks like: Honest limits on control and attribution.* **Self-score: 2/3**

**B30. When will you be able to judge success?**

With real labels delayed by audits and complaints, a judgement needs roughly a quarter of live review data. Today only offline dev numbers exist.

*Strong evidence looks like: Accounts for ramp-up, seasonality and label delay.* **Self-score: 1/3**

### Value and business case

**B31. How does the project create value: revenue, cost, risk or experience?**

Main lever: risk reduction (fewer undetected breaches). Cost saving in review hours is secondary.

*Strong evidence looks like: One main lever, not all four equally.* **Self-score: 2/3**

**B32. Show me how you calculated the benefit.**

No benefit calculation was done. Formula to use: calls per month x share caught x average penalty per breach, plus reviewer hours saved. Every input is unknown.

*Strong evidence looks like: Volume x rate change x unit value, with sources.* **Self-score: 0/3**

**B33. What is the total cost of ownership for one year?**

Rough components: LLM calls (free tier now, about 1.8k tokens per call in the dev run), ASR, hosting, reviewer time, rule maintenance. No full cost model.

*Strong evidence looks like: Build, inference, review, support and maintenance.* **Self-score: 1/3**

**B34. What is the payback period?**

Not computed, because benefit and cost are not estimated.

*Strong evidence looks like: Net benefit over full cost, shown as a range.* **Self-score: 0/3**

**B35. Which input changes the business case the most?**

Most sensitive input would be precision, since reviewer time scales with false positives. I did not run a sensitivity test.

*Strong evidence looks like: A sensitivity test on adoption, accuracy or volume.* **Self-score: 1/3**

**B36. How is saved time turned into real value?**

Saved time is not converted to cash in this project. It would be more calls reviewed at the same staffing, not fewer staff.

*Strong evidence looks like: More output, avoided hiring or faster service; not assumed cash.* **Self-score: 1/3**

**B37. What does one correct output earn, and one wrong output cost?**

A missed breach costs far more than a false flag, which is why recall is held at 1.00. Values per outcome are not quantified.

*Strong evidence looks like: Asymmetric values that drive thresholds.* **Self-score: 1/3**

**B38. How much would the client pay for this, and how do you know?**

No quote or comparable. Unknown willingness to pay.

*Strong evidence looks like: A quote, pilot fee or comparable spend.* **Self-score: 0/3**

**B39. What is the smallest version that still delivers value?**

The smallest useful version exists: one outbound sales call in (transcript or audio), a cited verdict with a review queue out. It runs without the LLM (keyword mode) and, if needed, without the RAG service.

*Strong evidence looks like: One workflow for one group with a measurable result.* **Self-score: 3/3**

**B40. How would the case look if adoption were only 30%?**

Not calculated. At 30% adoption the benefit would fall roughly proportionally, but no value baseline exists.

*Strong evidence looks like: Recalculated value, and whether it still holds.* **Self-score: 0/3**

### Need for AI and alternatives

**B41. Why does this need AI at all?**

Spoken sales language varies (paraphrase, Hinglish, implied pressure). Keyword rules gave F1 0.24 on 19 dev calls versus 0.84-0.93 with an LLM, so AI is needed for semantic checks. Deterministic checks (hours, numbering series) stay in code.

*Strong evidence looks like: Variable language, scale or patterns that rules cannot cover.* **Self-score: 3/3**

**B42. What did the simplest rule-based version achieve?**

The keyword-only version is implemented and measured: review-queue F1 0.24 on the 19 dev calls, unchanged after adding TRAI and DPDP rules.

*Strong evidence looks like: A measured baseline, not a dismissed idea.* **Self-score: 3/3**

**B43. Why an LLM instead of a classical model?**

Input is free text; a classical classifier would need thousands of labelled calls that I do not have, and it could not explain which clause was breached. An LLM with retrieved text gives citations. I did not train a classical baseline.

*Strong evidence looks like: Unstructured input or generation need, with cost compared.* **Self-score: 2/3**

**B44. Why build instead of buying a product?**

I did not benchmark commercial speech-analytics products. Reasons to build were learning, free tooling and control of data. A real client should compare.

*Strong evidence looks like: Fit, data control, cost and exit options weighed.* **Self-score: 1/3**

**B45. Would a better process or form remove the need?**

Not examined. Some breaches (script omissions) could be reduced by a call-script system, but that was not studied.

*Strong evidence looks like: Process fix considered before automation.* **Self-score: 1/3**

**B46. Which alternatives did you reject, and on what evidence?**

Rejected after measurement: pyannote (needs a token and heavy compute; replaced by ECAPA and clustering, DER 15.8 to 2.25 percent), bge-reranker and MiniLM rerankers (too slow or worse), keyword-only judging (F1 0.24).

*Strong evidence looks like: At least two, with test results or constraints.* **Self-score: 2/3**

**B47. Why an agent rather than a fixed workflow?**

The graph is a fixed workflow (mask, extract, judge, score, human review, report) with one interrupt. It is not a free-roaming agent; I call it agentic only because of the LLM judge and the human-in-the-loop pause.

*Strong evidence looks like: Paths truly vary; otherwise admits a workflow is enough.* **Self-score: 2/3**

**B48. Which part of the solution should stay manual?**

High-severity and low-confidence flags always go to a person. Final decisions on penalties, agent discipline and rule interpretation stay manual.

*Strong evidence looks like: High-impact, rare or ambiguous decisions.* **Self-score: 3/3**

**B49. What can your solution do that an off-the-shelf chatbot cannot?**

It uses private rules with verified quotes, deterministic metadata checks, a human review loop and an evaluation harness. A general chatbot has none of these. I did not benchmark against one.

*Strong evidence looks like: Private data, integration, controls or measured quality.* **Self-score: 2/3**

**B50. If the model price tripled, would you still choose this approach?**

Tokens per call are small (about 1.8k) so a price increase would be tolerable, and keyword mode plus caching works as a fallback. I have not computed unit economics.

*Strong evidence looks like: Unit economics known, with a fallback design.* **Self-score: 2/3**

### Scope and prioritisation

**B51. How did you choose this use case over others?**

Chosen for regulatory risk, data availability and demonstrability. I did not compare alternative use cases on a scorecard.

*Strong evidence looks like: Value, feasibility, risk and data compared.* **Self-score: 2/3**

**B52. What are the must-have requirements?**

Must-haves are in REQUIREMENTS.md: ingest audio or transcript, diarise, check against cited rules, risk score, human review, report. Many are covered by tests; the list was not signed off by users.

*Strong evidence looks like: A short, testable list agreed with users.* **Self-score: 3/3**

**B53. What did you cut to meet the deadline?**

Cut: Hinglish audio testing, a persistent database, authentication, Docker, load testing, multi-language support, and the test-split run. Effect: results are dev-only and single-user.

*Strong evidence looks like: A conscious trade-off with its effect stated.* **Self-score: 3/3**

**B54. Which non-functional requirements matter most here?**

Most important non-functional needs: privacy (PII masked before text leaves the machine), explainability (citations), auditability (stored findings). Numbers are not defined, except a few seconds per LLM call.

*Strong evidence looks like: Latency, availability, privacy or audit with numbers.* **Self-score: 2/3**

**B55. How did you handle a late change in scope?**

Late additions (TRAI and DPDP rules, calling number and time, collections) were absorbed by making rules data-driven and adding per-rule fields. Effects were measured: F1 0.93 to 0.84, 46 tests still pass.

*Strong evidence looks like: Impact shown, decision made by the right owner.* **Self-score: 3/3**

**B56. What are the acceptance criteria?**

Acceptance tests exist as automated tests (46 pass) and dev metrics. They were not signed off by an external owner.

*Strong evidence looks like: Pass or fail tests signed off before delivery.* **Self-score: 2/3**

**B57. Which dependency could delay you the most?**

Dependencies that slowed me: Groq free-tier rate limit of 8000 tokens per minute (added throttle and cache), regulation texts only on the official sites (downloaded and read the originals), and CPU-only embeddings.

*Strong evidence looks like: Data access, approval or integration, with a mitigation.* **Self-score: 3/3**

**B58. How did you split the work into milestones?**

Milestones followed risk: text pipeline and rulebook, then LLM judge, then speech, then UI, then extra regulators. Each ended with a measured result, recorded in PROJECT_LOG.md.

*Strong evidence looks like: Each milestone reduces a risk or delivers use.* **Self-score: 2/3**

**B59. What is the difference between your pilot and the full rollout?**

Pilot would use one team, one product line, English calls, with every flag reviewed. Full rollout needs authentication, persistence, queues, Hinglish support and legal sign-off. Neither stage exists yet.

*Strong evidence looks like: Users, volume, controls and support are distinguished.* **Self-score: 2/3**

**B60. Which requested feature did you say no to?**

Declined: producing an agent performance score (high harm, weak evidence), and claiming full compliance certification. The verdict is labelled Provisional until a person reviews it.

*Strong evidence looks like: A respectful refusal based on value or harm.* **Self-score: 2/3**

### Risk, ethics and compliance

**B61. What is the worst realistic outcome of a wrong output?**

A missed critical breach (for example an unlicensed or misleading product pitch) leaving the bank exposed, or a wrong flag leading to unfair action against an agent. Controls: human review for high severity, evidence quotes, a provisional label.

*Strong evidence looks like: A concrete harm, its likelihood and its control.* **Self-score: 3/3**

**B62. Which laws, contracts or policies apply?**

RBI directions on digital lending, KYC, recovery, and fair practices; TRAI TCCCPR 2018 as amended, the 1600 and 1601 directions; DPDP Act 2023 and Rules 2025. I read the originals. A lawyer has not signed off the mappings.

*Strong evidence looks like: Specific obligations checked with a responsible expert.* **Self-score: 3/3**

**B63. Do you have the right to use this data for this purpose?**

Dataset is synthetic and mine to use. For real calls I would need customer consent or a lawful ground under DPDP, a purpose limit and a processor agreement with the LLM and ASR provider. Not obtained.

*Strong evidence looks like: Source, consent or contract, and purpose limits.* **Self-score: 2/3**

**B64. How do you tell people that AI is involved?**

No notice to the user is built in. The report carries a disclaimer that it covers only the rules in the rulebook. Customer-facing AI notices are not implemented because no real customers are involved.

*Strong evidence looks like: Clear notice at the right moment.* **Self-score: 1/3**

**B65. How can a person challenge the system’s decision?**

A reviewer can reject any flag and the rejection removes it from the score. There is no route for an agent to appeal.

*Strong evidence looks like: A route to a human with power to change it.* **Self-score: 2/3**

**B66. Which groups might get worse results?**

Likely weaker groups: non-native English speakers and noisy calls. Measured so far: compliance results by language on transcripts (English 11 calls F1 0.75, Hinglish 8 calls F1 0.93); speech measured only on clean English audio. No other group slices.

*Strong evidence looks like: Slices chosen from context, with results.* **Self-score: 2/3**

**B67. What is your risk appetite for wrong answers?**

Stated preference: near-zero tolerance for missed critical breaches (recall 1.00), and moderate tolerance for false flags because a human reviews them. Not approved by any owner.

*Strong evidence looks like: A tolerance per error type, approved by an owner.* **Self-score: 2/3**

**B68. Which use of this system would you forbid?**

Forbid: automatic penalties or dismissal based on the verdict, use on calls without lawful basis, and use as legal advice. Only the report disclaimer enforces this; nothing is technically enforced.

*Strong evidence looks like: Clear out-of-scope uses, enforced where possible.* **Self-score: 2/3**

**B69. Who signed off the remaining risk?**

No one signed off residual risk. The project owner is the only person who has seen it.

*Strong evidence looks like: A named role, date and review point.* **Self-score: 0/3**

**B70. Could the project damage customer trust even if it works?**

Yes: recording and analysing calls can feel like surveillance, and false flags could damage agent trust. Mitigated only by design choices (no agent score, human review).

*Strong evidence looks like: Surveillance, tone or surprise considered.* **Self-score: 2/3**

### Adoption and change

**B71. How does the solution fit into the current workflow?**

Today the user uploads a file or pastes a transcript in a web page. A real workflow needs a hook from the telephony or QA system so calls arrive automatically; that is not built.

*Strong evidence looks like: Appears where work happens, with few extra steps.* **Self-score: 2/3**

**B72. What training did users need?**

No formal training. The UI has an input-to-output flow with explanations, and a short guide. A reviewer would need to learn what Provisional and the skipped-checks notice mean.

*Strong evidence looks like: Role-based, short, covering limits and failure cases.* **Self-score: 1/3**

**B73. What percentage of target users are active?**

No active-user data; there are no real users.

*Strong evidence looks like: Correct denominator and trend over time.* **Self-score: 0/3**

**B74. Why do some users avoid it?**

No users to ask. Expected reasons would be false flags and manual entry of call time and number.

*Strong evidence looks like: Direct feedback, not a guess about resistance.* **Self-score: 0/3**

**B75. How did you handle fear of job loss?**

Not discussed with staff. The tool aims to assist reviewers, not replace them; roles beyond that were not studied.

*Strong evidence looks like: Honest role impact and staff involvement.* **Self-score: 1/3**

**B76. How do users report a bad result?**

A reviewer can reject or confirm each finding in the panel. There is no free-text feedback button and no owner for feedback.

*Strong evidence looks like: Low-effort feedback that reaches an owner.* **Self-score: 2/3**

**B77. How does feedback turn into a change?**

Reviews are recorded with the session, but there is no process that converts rejections into rule or prompt changes. The dev error list (missed and false flags) was how I improved it by hand.

*Strong evidence looks like: A triage rhythm with one traced example.* **Self-score: 1/3**

**B78. What incentive might push users to misuse the tool?**

A user rewarded for clearing the queue could approve everything. Mitigation idea: track reject and confirm ratios per reviewer. Not built.

*Strong evidence looks like: Targets that reward speed or gaming identified.* **Self-score: 1/3**

**B79. How would adoption differ in another team or region?**

Other regions would differ in language (Hindi, Tamil), call types and applicable regulator. The rulebook structure supports other regulators but needs new data and tests.

*Strong evidence looks like: Language, process and data differences.* **Self-score: 2/3**

**B80. What would make users return to the old process?**

They would go back if the tool flags too many harmless calls, misses an obvious breach, or needs manual entry of call details.

*Strong evidence looks like: Known trust, speed or coverage limits.* **Self-score: 2/3**

### Market and competition

**B81. Who else solves this problem today?**

Direct: commercial speech-analytics vendors (call-QA platforms). Indirect: manual QA teams and scripts. I did not study or compare them.

*Strong evidence looks like: Direct, indirect and manual competitors.* **Self-score: 1/3**

**B82. What is your real advantage?**

My advantage in this project is verified Indian-regulation grounding and measured evaluation, not the model. It is not defensible against a vendor with data and distribution.

*Strong evidence looks like: Data, workflow, distribution or expertise, not the model name.* **Self-score: 2/3**

**B83. How large is the reachable market or internal user base?**

No market sizing was done.

*Strong evidence looks like: Bottom-up count with stated assumptions.* **Self-score: 0/3**

**B84. Which customer segment would you refuse?**

I would refuse segments that need real-time interception or legal decisions, and any non-Indian regulation without new rules.

*Strong evidence looks like: Segment where value or risk does not fit.* **Self-score: 1/3**

**B85. How would you price it?**

Not priced. A per-call fee tied to LLM and ASR cost plus review savings would be the natural model.

*Strong evidence looks like: Linked to value and variable cost.* **Self-score: 0/3**

**B86. What happens when a model provider adds this feature?**

A model provider can add call analysis, but the regulation-specific rulebook, quotes and evaluation set remain mine. This is an argument, not tested.

*Strong evidence looks like: A defensible part, or a plan to adapt.* **Self-score: 2/3**

**B87. How difficult is it for a client to switch to you?**

Switching needs call integration and trust in results. Not studied.

*Strong evidence looks like: Integration, migration and trust costs.* **Self-score: 1/3**

**B88. How difficult is it for a client to leave you?**

Leaving is easy: rules are in JSON, data is local files and SQLite. Export of results is JSON.

*Strong evidence looks like: Honest export and exit path.* **Self-score: 2/3**

**B89. How would you win the first three customers?**

I would target a small NBFC or lending app with a compliance officer and 1000+ calls a month, and prove value on their past calls. Nothing arranged.

*Strong evidence looks like: Named profile, channel and proof needed.* **Self-score: 1/3**

**B90. What would a competitor criticise about this project?**

A competitor would say: synthetic data only, no real users, precision 0.72, test split never run, no persistence or authentication. All fair.

*Strong evidence looks like: A fair weakness and a response.* **Self-score: 3/3**

### Strategy and continuation

**B91. How does this support the organisation’s strategy?**

It is a self-directed project with no organisational strategy behind it. For an organisation it would support compliance risk reduction; no stated corporate strategy was used.

*Strong evidence looks like: A link to a stated goal, not general innovation.* **Self-score: 2/3**

**B92. What did you learn that is valuable even if the project stops?**

Reusable parts: the verified rulebook and documents, the evaluation harness, the speech pipeline and metrics (WER, DER), and the retrieval follow-up method.

*Strong evidence looks like: Reusable data, insight or process.* **Self-score: 3/3**

**B93. What are your criteria for stopping?**

Stop criteria I would use: after a pilot, if precision stays below about 0.6 with recall above 0.9, or reviewers reject over half of the flags. Not formally set.

*Strong evidence looks like: Date, metric and decision owner.* **Self-score: 1/3**

**B94. What would you do with twice the budget?**

Double budget would go to labelling 100-plus real calls by experts (the main bottleneck), then a paid LLM tier and persistence.

*Strong evidence looks like: Invests in the known bottleneck.* **Self-score: 2/3**

**B95. What would you do with half the budget?**

Half budget: keep the rulebook, retrieval and human review, drop the UI polish and the speech batch evaluation.

*Strong evidence looks like: Keeps the core value and essential controls.* **Self-score: 2/3**

**B96. What comes next, and why in that order?**

Order: label TRAI and DPDP cases, tune the judge prompt on dev, run the test split once, add persistence and a job queue, then Hinglish audio and integrations. Order follows risk and evidence.

*Strong evidence looks like: Roadmap based on evidence and risk.* **Self-score: 3/3**

**B97. Which second use case can reuse this work?**

The rulebook and evaluation harness could serve a second use case (insurance or telecom call compliance); the speech and retrieval parts reuse directly.

*Strong evidence looks like: Named shared components and their limits.* **Self-score: 2/3**

**B98. What must be true for this to work at ten times the scale?**

At 10 times scale: paid LLM tier, job queue and workers, a database instead of memory, triage by cheap rules first, and cost per call tracked. None is implemented.

*Strong evidence looks like: Data, process, people and cost conditions.* **Self-score: 2/3**

**B99. Explain the project to a CEO in 30 seconds.**

Our software checks whether sales calls broke banking, telecom or privacy rules, shows the exact rule and the exact sentence, and sends only the unsure ones to a person. On our test set it caught every violation, but about a quarter of its flags were false alarms. It is a prototype; real calls are the next step.

*Strong evidence looks like: Problem, result, risk and decision needed.* **Self-score: 2/3**

**B100. Should the organisation keep funding this? Argue both sides.**

For: strong grounding, honest measurement, low cost, reusable parts. Against: synthetic data, no users, precision 0.72, one-user design. Recommendation: fund a bounded pilot on real English calls with full human review, not a rollout.

*Strong evidence looks like: Balanced case with a clear recommendation.* **Self-score: 2/3**


## 2. System design

### Requirements and estimation

**S1. Which requirements shaped the architecture the most?**

Four constraints shaped it: CPU only and free tools (ECAPA plus clustering instead of pyannote, hashing embeddings instead of neural), Groq rate limit of 8000 tokens per minute (throttle, cache, small prompts), regulation citations must be verifiable (rulebook with verbatim quotes), and a human must decide high-risk cases (LangGraph interrupt).

*Strong evidence looks like: Two or three constraints traced to design choices.* **Self-score: 3/3**

**S2. What is your peak load, and how did you calculate it?**

No peak-load calculation. Current design serves one analyst at a time (one global LLM lock). A real estimate needs calls per day, share analysed and peak hour; not available.

*Strong evidence looks like: Users to requests per second, with a peak factor.* **Self-score: 1/3**

**S3. What latency does the user need, and at which percentile?**

No latency target set. Measured: speech stage about 60-100 s per call on CPU, LLM about 28 s per call in the dev run (mostly throttle wait). Interactive review would need a p95 target of roughly 2 minutes per call.

*Strong evidence looks like: A p95 target tied to the task.* **Self-score: 1/3**

**S4. How much data do you store now, and in one year?**

Corpus: 14 documents, 906 chunks, SQLite file about 7 MB. Dataset: 101 transcripts plus 23 audio files. LLM cache and uploads grow on disk with use. No one-year forecast.

*Strong evidence looks like: Raw data, indexes, logs and replicas with units.* **Self-score: 2/3**

**S5. How many tokens does a typical request use?**

Dev run, single-pass analyser, 19 calls: 27,639 prompt and 7,343 completion tokens in total, so about 1.45k input and 0.39k output per call on average. The graph path (extract then judge per claim) uses more; not measured. p95 not computed.

*Strong evidence looks like: Input and output split, average and p95.* **Self-score: 2/3**

**S6. What availability does the business need?**

No availability target. If the LLM or RAG is down, the app falls back to keyword rules and rules-only mode, and says so.

*Strong evidence looks like: A target and what users do during an outage.* **Self-score: 1/3**

**S7. Is the workload read-heavy or write-heavy?**

Read-heavy for the corpus (rarely changes, queried per call) and write-light. Writes are job results and review decisions held in memory.

*Strong evidence looks like: Ratio, and its effect on storage and caching.* **Self-score: 2/3**

**S8. What consistency does the user need?**

Eventual consistency is fine for the index; reviewers need the verdict they are looking at to be stable, which holds because results are stored per job.

*Strong evidence looks like: Identifies where stale data is acceptable.* **Self-score: 2/3**

**S9. Which requirement was unclear, and what did you assume?**

Documented assumptions in REQUIREMENTS.md: English-first, CPU only, outbound sales first, transcript lacks calling number and time. Each was checked or turned into an input field later.

*Strong evidence looks like: A written assumption with a way to check it.* **Self-score: 3/3**

**S10. Which requirement conflicts with another?**

Real tensions: recall against precision (chose recall), accuracy against free-tier throughput, and retrieval quality against CPU latency (neural rerankers rejected for speed).

*Strong evidence looks like: A real tension, such as cost against latency.* **Self-score: 3/3**

### High-level architecture

**S11. Draw the system from user request to response.**

Audio or transcript, then ASR (Groq Whisper), diarisation (ECAPA with clustering), role assignment (LLM), PII masking, claim extraction, retrieval with rulebook, judge, risk score, human review, report. Trust boundary: only masked text leaves the machine; audio itself goes to Groq for ASR.

*Strong evidence looks like: Complete path with trust boundaries and data stores.* **Self-score: 2/3**

**S12. Why is each component there?**

ASR turns audio to text; diarisation separates speakers; PII mask protects data; rulebook plus RAG supplies verified clauses; judge decides; risk score summarises; human gate handles uncertainty. The old standalone UI numbers box is the only decorative piece.

*Strong evidence looks like: Each box answers a requirement; none is decoration.* **Self-score: 2/3**

**S13. Which component would you remove first?**

Remove the RAG service first: the system still works in rules-only mode (F1 drops to 0.24 for keyword rules and citations become less rich). Removing the human gate would not stop the app, but would remove its safety.

*Strong evidence looks like: Knows what is optional and what is lost.* **Self-score: 3/3**

**S14. How are offline and online flows separated?**

Corpus ingestion and indexing run offline (reindex script). Serving only queries the index. Evaluation scripts are separate from the API.

*Strong evidence looks like: Ingestion or training does not block serving.* **Self-score: 2/3**

**S15. Why a monolith, or why microservices?**

A modular monolith plus one separate retrieval service. One developer, one machine; microservices would add cost with no scaling benefit yet. The RAG service is separate because it was reused from another project.

*Strong evidence looks like: Team size, scaling and ownership, not fashion.* **Self-score: 3/3**

**S16. Where does state live?**

Durable: rulebook JSON, SQLite index, disk caches. Ephemeral and in memory: job table and paused review sessions (lost on restart). This is a known weakness.

*Strong evidence looks like: Session, workflow and durable data are separated.* **Self-score: 2/3**

**S17. Which calls are synchronous, and which are asynchronous?**

Pipeline run is asynchronous: a job is created, progress is polled, and the page shows steps. Single LLM calls and retrieval are synchronous inside the job.

*Strong evidence looks like: User wait time and job duration explain the split.* **Self-score: 3/3**

**S18. What are the contracts between components?**

Pydantic models in schemas.py (Call, Finding, Rule) define contracts, and the API returns typed JSON. Versioning and error codes are not formalised.

*Strong evidence looks like: Typed schemas, versions, errors and owners.* **Self-score: 2/3**

**S19. Which part is deterministic, and which part is probabilistic?**

Deterministic: PII masking, calling-hours and numbering-series checks, risk score, applicability of rules by date and entity, and quote verification. Probabilistic: ASR, diarisation, role assignment, claim extraction and the judge.

*Strong evidence looks like: Rules and authority stay in code.* **Self-score: 3/3**

**S20. Where is the single point of failure?**

Single machine, one Groq account and one global LLM lock. Also one in-memory job table. Accepted for a prototype.

*Strong evidence looks like: Names it directly and explains the accepted risk.* **Self-score: 3/3**

### Data stores and data flow

**S21. Why did you choose this primary database?**

SQLite: zero-ops, enough for 906 chunks and one user. Chosen for CPU-only local use. A real deployment would move to Postgres.

*Strong evidence looks like: Access pattern, consistency and operations.* **Self-score: 2/3**

**S22. Trace one record from its source to the final answer.**

Example: a rule such as RBI 85N(4) starts as a PDF in corpus/raw, becomes text in corpus_txt, is chunked and indexed in SQLite, is turned into a rule with a verbatim quote in rules.json (quote verified against the text), is retrieved for a claim, and appears in a finding with its document id and quote.

*Strong evidence looks like: Shows transformations, IDs and lineage.* **Self-score: 3/3**

**S23. Why do you need a separate vector database?**

There is no separate vector database. The RAG service stores vectors and BM25 in one SQLite index; at this size it is enough.

*Strong evidence looks like: Scale, filters or features beyond the existing database.* **Self-score: 2/3**

**S24. How do you partition or shard the data?**

No sharding; 906 chunks fit in memory. At 10 million documents partitioning by regulator and date would be natural.

*Strong evidence looks like: A key based on queries, with hot spots considered.* **Self-score: 1/3**

**S25. How do you keep two stores in sync?**

Single store for retrieval; rulebook JSON and the index are kept aligned by tests that check each rule quote exists in the corpus text. No automatic sync job.

*Strong evidence looks like: Source of truth, outbox or change capture, and reconciliation.* **Self-score: 1/3**

**S26. What happens when a source record is deleted?**

Withdrawn documents are excluded from rules (usable() drops them), and the RBI 2022 recovery circular was marked withdrawn. Physically removing a document from the index and caches is a manual reindex.

*Strong evidence looks like: Removal reaches indexes, caches and derived data.* **Self-score: 1/3**

**S27. How would you rebuild all derived data from scratch?**

Yes: corpus PDFs and extracted texts are kept, the reindex script rebuilds the index, and the rulebook is plain JSON. Rebuild takes minutes on this CPU.

*Strong evidence looks like: Retained raw source, versioned code and known duration.* **Self-score: 3/3**

**S28. What is your schema change process?**

No migration process. Schema changes were handled by editing models and tests.

*Strong evidence looks like: Backward-compatible steps, migration and rollback.* **Self-score: 1/3**

**S29. How long do you keep each type of data?**

No retention policy implemented. Uploaded audio stays in .cache until deleted. A real system would expire these automatically.

*Strong evidence looks like: Purpose-based retention, enforced automatically.* **Self-score: 1/3**

**S30. How do you handle duplicate events?**

Not applicable to a single-job pipeline. The LLM client caches by request hash so repeated runs are not repeated, which gives idempotency for calls.

*Strong evidence looks like: Stable keys and idempotent consumers.* **Self-score: 1/3**

### RAG and search design

**S31. Draw the ingestion and query paths of your RAG system.**

Ingestion: PDF to text, structure-aware chunking, embeddings and BM25 into SQLite, with document metadata. Query: broad query, RRF merge of BM25 and dense, lexical rerank, then rule-specific follow-ups. Access control and versions are limited to document status.

*Strong evidence looks like: Two paths, with access control and versions in both.* **Self-score: 2/3**

**S32. How would your RAG design change for 10 million documents?**

At 10 million documents I would add approximate nearest-neighbour indexing, metadata filters, incremental indexing and a neural reranker on a GPU. Not tested, and the current brute-force design would not hold.

*Strong evidence looks like: Sharding, filters, incremental indexing and cost estimate.* **Self-score: 1/3**

**S33. Where do you enforce document permissions?**

There are no permissions: the corpus is public regulation text, so no access control is needed. For private documents this would need work.

*Strong evidence looks like: At retrieval with verified identity, before generation.* **Self-score: 1/3**

**S34. How fresh is the index, and how do you know?**

Corpus is static and updated by hand. Index freshness is known by the document list (14 documents), but source-to-search delay is not measured.

*Strong evidence looks like: Source-to-search delay is measured.* **Self-score: 2/3**

**S35. Why did you choose hybrid search or vector-only search?**

Hybrid chosen because regulation text has both exact terms (section numbers) and paraphrases. Reported results are for the hybrid production setup; I did not run BM25-only or vector-only comparisons.

*Strong evidence looks like: Recall by query type on the project’s own data.* **Self-score: 2/3**

**S36. What does the reranker add, and what does it cost?**

Reranker used: lexical term-overlap reranking of the ~40 merged candidates; it adds under 0.1 s per query. On 26 rules it gives coverage hit@3 1.00 and requirement hit@3 0.96. I did not run a no-reranker ablation in the final setup, so its isolated gain is unmeasured. Evidence that it dominates: swapping in better embeddings (bge-small) gave identical numbers. Neural rerankers cost much more and did not help: MiniLM cross-encoder scored lower (coverage 0.96, requirement 0.89) at about 16 s per query; bge-reranker-base took 100-120 s per query on this CPU and was not scored. Decision: keep lexical.

*Strong evidence looks like: Ranking gain beside added latency.* **Self-score: 3/3**

**S37. How do you change the embedding model with no downtime?**

Not done. Plan: build a second index with the new embedding model, compare on the 26-rule retrieval test, switch by changing configuration, keep the old index for rollback. I did try bge-small on a separate copy of the index.

*Strong evidence looks like: Second index, dual writes, comparison, canary, rollback.* **Self-score: 1/3**

**S38. How do you handle tables, scans and images?**

Tables are not indexed (index shows 0 tables). PDFs are converted to text with pypdf. Scans and images are not handled.

*Strong evidence looks like: Routes by content type with quality checks.* **Self-score: 1/3**

**S39. What does the system do when it finds no evidence?**

With no retrieved passage, the judge cannot cite a clause; the finding becomes unverifiable or needs review rather than a violation. The guard requires an in-force rule id with an actual quote for any violation.

*Strong evidence looks like: Clarifies, abstains or hands over visibly.* **Self-score: 3/3**

**S40. How do you keep citations correct when documents change?**

Each finding carries the document number and the verified quote from the rulebook, not the model's wording. Tests check every rule quote appears verbatim in the source text; withdrawn documents are dropped.

*Strong evidence looks like: Version, page and span are carried end to end.* **Self-score: 3/3**

### Agent and workflow design

**S41. Draw the agent’s control loop and its stop conditions.**

Graph: mask_pii, extract, judge, score, human review (interrupt), report. There are no loops, so stop conditions are not needed. Budget limits are in the LLM client (token throttle, retries capped at 4).

*Strong evidence looks like: Step, time and budget limits outside the prompt.* **Self-score: 2/3**

**S42. How does the agent choose a tool?**

No tool choice: stages are fixed. The LLM does not select tools.

*Strong evidence looks like: Clear descriptions, filtered tools and tested routing.* **Self-score: 1/3**

**S43. Which actions need human approval?**

Human approval is required for high and critical findings or confidence under 0.6. These are the least reversible, since they might trigger action against an agent.

*Strong evidence looks like: Based on impact and reversibility.* **Self-score: 3/3**

**S44. How do you stop the same action from running twice?**

Reviews are applied once per session and the session is removed after resume; no idempotency key for repeated clicks.

*Strong evidence looks like: Idempotency key at the service that performs it.* **Self-score: 1/3**

**S45. How does a workflow resume after a crash?**

LangGraph uses an in-memory checkpointer, so a crash loses paused sessions. A SQLite checkpointer would fix it; not done.

*Strong evidence looks like: Durable checkpoints and safe replay.* **Self-score: 1/3**

**S46. Why use several agents instead of one?**

The system has one judge, not several agents. I tried a single-pass analyser and a graph with per-claim judging; both exist.

*Strong evidence looks like: Measured gain over a single-agent baseline.* **Self-score: 2/3**

**S47. How do agents pass context to each other?**

State is a typed dictionary passed between graph nodes (findings, skipped checks, score). No agent-to-agent handoff.

*Strong evidence looks like: Structured handoff with goal, evidence and open issues.* **Self-score: 2/3**

**S48. What is stored as memory, and what is only current state?**

Only current job state is held; no long-term memory of past calls.

*Strong evidence looks like: Different scope, retention and access.* **Self-score: 2/3**

**S49. How do you detect that an agent is making no progress?**

No loops, so no stalls. LLM errors are counted in the run summary (0 errors in the dev run).

*Strong evidence looks like: Repeated calls, unchanged state and deadlines.* **Self-score: 2/3**

**S50. What can the agent never do, even if asked?**

The graph cannot take actions outside producing a report: no write access to any customer system, no sending messages, no call back. This is enforced by the code simply not having tools.

*Strong evidence looks like: Hard limits enforced by permissions.* **Self-score: 3/3**

### Scale and performance

**S51. What breaks first at ten times the traffic?**

First break: Groq free-tier token limit (8000 per minute, about 28 s of throttle per call), then the single global LLM lock, then the in-memory job table. Measured on the throttle only.

*Strong evidence looks like: A measured bottleneck, often quota or database.* **Self-score: 3/3**

**S52. Where does the time go in one request?**

Per call: speech about 60-100 s on CPU (ECAPA), LLM about 28 s with throttling in the dev run, retrieval under 0.1 s per query. No tracing tool, and p95 not computed.

*Strong evidence looks like: Trace with a latency budget per stage.* **Self-score: 2/3**

**S53. What do you cache, and how do you invalidate it?**

LLM and ASR responses are cached on disk by request hash, so re-runs cost nothing. Invalidation: change of prompt, model or input changes the hash.

*Strong evidence looks like: Safe scope, version key and expiry.* **Self-score: 3/3**

**S54. How do you scale the slowest component?**

Scaling would need a worker pool keyed to token budget; currently one lock. Not built.

*Strong evidence looks like: Right signal, such as queue depth or tokens in flight.* **Self-score: 2/3**

**S55. How do you handle a sudden burst?**

There is no queue. A burst would serialize behind the lock and the free-tier throttle. No priorities or shedding.

*Strong evidence looks like: Bounded queue, throttling, priority and degradation.* **Self-score: 1/3**

**S56. Which steps run in parallel?**

Little parallelism: stages are sequential and LLM calls are locked. ASR caching and independent evaluation runs can be run in parallel manually.

*Strong evidence looks like: True dependencies understood.* **Self-score: 2/3**

**S57. How did you load test it?**

No load test.

*Strong evidence looks like: Realistic payloads, concurrency and duration.* **Self-score: 0/3**

**S58. What did you find in the p99 requests?**

No percentiles. One call took 290 s while the ECAPA model loaded (cold start). Mitigation: load the model once.

*Strong evidence looks like: Retries, long prompts or cold starts, with a fix.* **Self-score: 1/3**

**S59. How would you serve users in several regions?**

Single machine, single region. Multi-region would require residency decisions and not designed.

*Strong evidence looks like: Residency, replication, latency and failover.* **Self-score: 0/3**

**S60. When would you stop scaling this design and redesign it?**

Redesign trigger: more than about 10 calls per hour or more than one user. At that point replace the lock with a job queue and a paid LLM tier.

*Strong evidence looks like: A stated limit and trigger.* **Self-score: 2/3**

### Reliability and failure

**S61. What does the user see when the model provider is down?**

The app drops to keyword mode (and to rules-only if RAG is down) and shows that mode in the result. Verified in tests; a real outage message is shown in the UI.

*Strong evidence looks like: Tested fallback or an honest outage message.* **Self-score: 3/3**

**S62. How do you set timeouts across a chain of calls?**

Per-call timeouts exist (RAG client 180 s in evaluation, 3 s on health check), but no shared deadline across the chain.

*Strong evidence looks like: One total deadline shared by the steps.* **Self-score: 1/3**

**S63. Which errors do you retry, and which do you not?**

Retry on 429 rate limits with backoff up to 4 attempts, respecting retry-after. Other errors are not retried. No jitter.

*Strong evidence looks like: Transient only, bounded, with jitter.* **Self-score: 2/3**

**S64. How do you prevent a retry storm?**

One retry layer, capped at 4, and a throttle that spaces requests. No circuit breaker.

*Strong evidence looks like: Circuit breaker, limits and one retry layer.* **Self-score: 1/3**

**S65. What happens to work that fails repeatedly?**

Failed jobs record an error and stay in the job table. No dead-letter queue.

*Strong evidence looks like: Dead-letter queue with an owner and replay path.* **Self-score: 1/3**

**S66. How do you recover from a corrupted index?**

The index is rebuilt from source texts with the reindex script. A previous copy of the database is kept in the old RAG folder. No alias switching.

*Strong evidence looks like: Previous version, alias switch and rebuild time.* **Self-score: 2/3**

**S67. What are your recovery time and data loss targets?**

No recovery targets set.

*Strong evidence looks like: Values approved by the business and tested.* **Self-score: 0/3**

**S68. Tell me about a failure your design did not expect.**

Unexpected failures I met: Groq returned 401 because my test script quoted the key; configured Llama models did not exist on Groq (switched to gpt-oss); the RAG service hung at 100 s per query with a neural reranker. Fixes: loader strips quotes, models checked at startup, neural reranker abandoned.

*Strong evidence looks like: Real incident and a lasting change.* **Self-score: 3/3**

**S69. How do you isolate one failing customer or tenant?**

Not multi-tenant.

*Strong evidence looks like: Quotas, queues or separate resources.* **Self-score: 0/3**

**S70. How do you test failure handling?**

Tests simulate LLM and RAG outages using mock transports and the null RAG client. No fault injection in a running system.

*Strong evidence looks like: Fault injection or simulated provider errors.* **Self-score: 2/3**

### Integration and interfaces

**S71. How does the system connect to existing business tools?**

Interfaces: HTTP to the RAG service, Groq API, file upload. Integration with a real telephony or CRM system is not built; call details are typed in.

*Strong evidence looks like: Supported interface, identity and error handling.* **Self-score: 1/3**

**S72. How do you handle an unreliable external API?**

Groq outage or rate limit: retries, cache, and a fallback to keyword mode. RAG outage: null client and rules-only mode.

*Strong evidence looks like: Contract, timeout, cached safe data and status check.* **Self-score: 2/3**

**S73. Why did you choose REST, streaming, events or batch?**

REST for requests, polling for jobs, batch scripts for evaluation. Streaming was not needed because jobs take tens of seconds.

*Strong evidence looks like: Interaction and delivery needs.* **Self-score: 2/3**

**S74. How do you version your API?**

No API versioning; the frontend and backend ship together.

*Strong evidence looks like: Compatibility rules and a retirement plan.* **Self-score: 1/3**

**S75. How is a user’s identity passed through every service?**

No user identity. The app has no login.

*Strong evidence looks like: Verified token or delegated access, not a prompt field.* **Self-score: 0/3**

**S76. How do you validate model output before another system uses it?**

Model output is parsed into typed findings; rule ids must be in the applicable list; a violation needs an in-force rule and a quote. Invalid output is dropped or marked for review (guards in llm_analyzer and judge).

*Strong evidence looks like: Schema, business rules and ownership checks.* **Self-score: 3/3**

**S77. What did you do about a legacy system with poor data?**

Legacy systems not involved. The transcript parser handles several formats from the dataset.

*Strong evidence looks like: Adapter, reconciliation and clear limits.* **Self-score: 1/3**

**S78. How do you reconcile records between your system and the source?**

Not applicable; there is no second record system.

*Strong evidence looks like: Scheduled comparison and exception handling.* **Self-score: 1/3**

**S79. How easily can you replace the model provider?**

The Groq client is isolated in llm.py and models are set in configuration, so another OpenAI-compatible provider could replace it. Behaviour change would need rerunning the dev evaluation, which is scripted.

*Strong evidence looks like: Isolated client plus an evaluation for behaviour changes.* **Self-score: 3/3**

**S80. Which integration took the longest, and why?**

Speech: ECAPA and clustering tuning and CPU speed. Regulations: finding and reading the correct original texts and correcting dates.

*Strong evidence looks like: Real access, format or approval problems.* **Self-score: 3/3**

### Design trade-offs

**S81. What was your hardest design decision?**

Hardest: replacing pyannote with ECAPA plus clustering for CPU. Evidence: MFCC DER 15.8 percent versus ECAPA 2.25 percent. Accepted downside: 60-100 s per call and English-only testing.

*Strong evidence looks like: Options, evidence and accepted downside.* **Self-score: 3/3**

**S82. Which option came second, and when would it win?**

Second option: pyannote. It would win with a GPU, a Hugging Face token and more speakers.

*Strong evidence looks like: A clear reversal condition.* **Self-score: 2/3**

**S83. Where did you accept lower quality to gain speed?**

Accepted lower recall quality for speed in retrieval: lexical reranker over neural cross-encoders (the MiniLM variant scored lower, 0.96 against 1.00 coverage hit@3, and took about 16 s per query).

*Strong evidence looks like: Measured effect on users.* **Self-score: 3/3**

**S84. Where did you choose simplicity over flexibility?**

Chose a fixed workflow over free agents, JSON over a database, and a single process over services. All reduce debugging cost.

*Strong evidence looks like: Avoids speculative features.* **Self-score: 3/3**

**S85. Why a managed service rather than self-hosting?**

Used managed Groq for LLM and ASR since local models on CPU would be too slow and the user has no GPU. Cost is zero now; lock-in is limited by the isolated client.

*Strong evidence looks like: Team capacity, cost, control and lock-in.* **Self-score: 2/3**

**S86. What technical debt did you accept on purpose?**

Accepted on purpose: in-memory job and review state, a global LLM lock, no authentication, hashing embeddings, and one-process hosting. Repay when moving beyond one user.

*Strong evidence looks like: Reason, risk and repayment trigger.* **Self-score: 3/3**

**S87. Which component was over-engineered?**

The neural retrieval experiments were more than the product needed; the lexical reranker covered the use. They were still useful as evidence.

*Strong evidence looks like: An honest example and simpler alternative.* **Self-score: 2/3**

**S88. What did you copy from a standard design, and what did you change?**

Copied the standard hybrid search plus RRF design; changed it by adding rule-specific follow-up queries, because one query could not return all rules for a category.

*Strong evidence looks like: Knows why the default did not fit.* **Self-score: 2/3**

**S89. How did cost shape the architecture?**

Free-tier limits forced a token throttle, the on-disk cache, short prompts and a smaller model for extraction (gpt-oss-20b), keeping the larger model (gpt-oss-120b) only for judging.

*Strong evidence looks like: A concrete change with before and after.* **Self-score: 3/3**

**S90. If you rebuilt it today, what would you change first?**

First change: persist state (SQLite checkpointer and a jobs table), add a queue, add authentication, and write labels for the TRAI and DPDP rules before more features.

*Strong evidence looks like: Based on evidence, not the newest tool.* **Self-score: 3/3**

### Design scenarios

**S91. Redesign your system to answer in under one second.**

Under one second is not feasible with the LLM. Plan: rules and deterministic checks first (milliseconds), a small model only for suspicious turns, no reranker, precomputed retrieval for rule hints.

*Strong evidence looks like: Latency budget, smaller model, fewer steps and quality check.* **Self-score: 2/3**

**S92. Redesign it to run without internet access.**

Offline: local ASR (faster-whisper), a local LLM on CPU or GPU, local embeddings. ECAPA and the index are already local. Quality and speed would need re-measuring.

*Strong evidence looks like: Local models, artefacts, updates and hardware sizing.* **Self-score: 2/3**

**S93. Redesign it for 100 customers with strict separation.**

Per-tenant database, cache, upload folder and keys; no shared global state. Currently single tenant.

*Strong evidence looks like: Isolation at data, cache, logs and keys.* **Self-score: 2/3**

**S94. Redesign it for half the current cost.**

Half cost: cache more, run triage by cheap rules first, send only suspicious calls to the large model, and use the smaller model for roles and extraction. Re-run the dev set to confirm quality.

*Strong evidence looks like: Attacks the largest cost and rechecks quality.* **Self-score: 3/3**

**S95. Add voice input. What changes?**

Voice input is already the audio path (upload). For live voice I would need streaming ASR, turn-taking and shorter latency; diarisation windows of 1 s need buffering.

*Strong evidence looks like: Streaming ASR, turn-taking, errors and latency.* **Self-score: 3/3**

**S96. Add support for five Indian languages. What changes?**

Needs per-language ASR checks, multilingual embeddings (hashing embeddings are weak for non-Latin scripts), per-language rules and test sets. Hinglish transcripts are already in the dataset and scored separately (8 calls, F1 0.93), but Hinglish audio and other Indian languages are untested.

*Strong evidence looks like: Data, tokeniser, retrieval and evaluation per language.* **Self-score: 2/3**

**S97. A regulator asks you to reproduce an old decision. Can you?**

Partly: transcripts, rule versions, and quotes are stored, and caches keep the LLM outputs. Prompt and model versions are not recorded per decision, so full reproduction is not guaranteed.

*Strong evidence looks like: Stored inputs, versions, evidence and approvals.* **Self-score: 2/3**

**S98. A key component is discontinued in 90 days. What is your plan?**

If Groq or Whisper were discontinued: swap the client (isolated), run the dev evaluation and speech batch, compare, then switch. Local faster-whisper and a local LLM would be the fallback.

*Strong evidence looks like: Inventory, replacement test, migration and rollback.* **Self-score: 2/3**

**S99. Your data must stay in India. What changes?**

India-only hosting would need local ASR and LLM or an Indian region provider; logs, backups and support access also in India. Today audio and masked text go to Groq (outside India); a real deployment must be reviewed for DPDP cross-border rules.

*Strong evidence looks like: Hosting, provider, logs, backups and support access.* **Self-score: 2/3**

**S100. Review your own design as an outside architect. What is the main flaw?**

Main flaw: state is in memory and requests share one lock, so it cannot serve a team or survive a restart. First step: SQLite checkpointer plus a jobs table and a job queue.

*Strong evidence looks like: A material weakness with a practical first step.* **Self-score: 3/3**


## 3. Data and modelling choices

### Data source and fitness

**D1. Where does the data come from, and who owns it?**

Transcripts and audio: a synthetic dataset supplied by the project owner (transcripts folder, 101 calls with annotations; 23 with audio and speaker-time files). Regulations: official RBI, TRAI and DPDP documents downloaded from the issuers' sites; the DPDP Rules copy comes from a third-party mirror (dpdpa.com). Refresh is manual.

*Strong evidence looks like: Named source, owner, access route and refresh.* **Self-score: 2/3**

**D2. How many records or documents did you use?**

Dataset: 101 calls (CALL_00001 plus 100 new); 138 annotations. Evaluated: 19 dev calls (every third outbound-sales call). Speech: 15 English telephony and 15 clean 16 kHz calls. Corpus: 14 documents, 906 chunks. Rulebook: 27 rules.

*Strong evidence looks like: Exact scale after filtering, not only the raw count.* **Self-score: 3/3**

**D3. How well does the data represent real use?**

Weak. The data is synthetic text-to-speech with scripted dialogues. Gaps: no real noise or accents, English audio only, few collections calls (10), and no real call-centre metadata. It represents the rules, not real behaviour.

*Strong evidence looks like: Known gaps by time, user, language or channel.* **Self-score: 2/3**

**D4. What is one row, or one document, in your dataset?**

One row is one call (CALL_xxxxx) with a transcript, annotation file and expected evaluation, keyed by call id. One retrieval unit is one chunk of a regulation document.

*Strong evidence looks like: A precise grain with a unique key.* **Self-score: 3/3**

**D5. Which important data did you want but could not get?**

Wanted but could not get: real recorded calls, a human-validated gold standard, and call metadata (calling number, start time). Workaround: synthetic calls plus optional calling number and start time inputs.

*Strong evidence looks like: Effect on scope and a workaround.* **Self-score: 3/3**

**D6. Is any of the data synthetic?**

All calls and audio are synthetic. Labels are author-made and not human-verified. Every baseline file states this.

*Strong evidence looks like: Clearly labelled, with its share and validation.* **Self-score: 3/3**

**D7. What period does the data cover, and why?**

Regulations: texts in force as of Dec 2026 (TRAI consolidated to May 2026, amendments to Nov 2026, DPDP Rules 2025, RBI 2025-26 directions). The call dataset has no real time range.

*Strong evidence looks like: Seasonality, policy changes and outcome maturity.* **Self-score: 2/3**

**D8. Show me the messiest example in the data.**

Example: CALL_00004 test upload; a phrase started by the customer ended in the agent's turn because speaker assignment is word-level. Another: a pasted analysis that cited a withdrawn RBI circular; found by reading the original.

*Strong evidence looks like: Produces one quickly and explains its treatment.* **Self-score: 3/3**

**D9. How was the data collected, and what bias did that create?**

Bias: scripted calls make violations more obvious than real ones, and the labels come from the same author as the scripts. This probably inflates recall.

*Strong evidence looks like: Selection mechanism, such as approved loans only.* **Self-score: 3/3**

**D10. How would you know if the source changed tomorrow?**

I would notice only by rerunning tests and the rule-quote check. There are no schema alerts or source-change monitors.

*Strong evidence looks like: Contract, schema checks and alerts.* **Self-score: 1/3**

### Data quality and preparation

**D11. Which data quality problem hurt you the most?**

Retrieval: one query per claim returned only 52 percent of rules the judge needed. Fix: rule-specific follow-up queries (100 percent). Speech: a poor MFCC diarizer (DER 15.8 percent), replaced by ECAPA (2.25 percent).

*Strong evidence looks like: Measured effect and the fix.* **Self-score: 3/3**

**D12. How did you treat missing values?**

Missing call time or number is not imputed; the related check is skipped and listed as could not run.

*Strong evidence looks like: Cause considered, with training-only fitting.* **Self-score: 1/3**

**D13. How did you find and remove duplicates?**

No deduplication needed for synthetic calls; not measured.

*Strong evidence looks like: Exact and near duplicates, with a survivor rule.* **Self-score: 1/3**

**D14. How many records did you drop, and why?**

No records dropped except by scope: evaluation uses outbound sales calls on the dev split. Counts by reason are not logged.

*Strong evidence looks like: Counts by reason and a bias check.* **Self-score: 2/3**

**D15. How did you handle outliers?**

Not applicable to text. For speech, the diarizer smooths with a median filter to remove short speaker flips.

*Strong evidence looks like: Separates errors from rare true cases.* **Self-score: 1/3**

**D16. Which transformations are applied, and in what order?**

Pipeline order: audio load, ASR (cached), word timestamps, ECAPA windows (1.0 s, 0.25 s hop), Ward clustering to 2 speakers, median smoothing, word-to-speaker alignment, LLM role assignment, PII masking, claim extraction. Same code serves the API and evaluations.

*Strong evidence looks like: Reproducible pipeline shared with serving.* **Self-score: 3/3**

**D17. How did you clean text without losing meaning?**

PII masking avoids amounts, rates and percentages and uses regular expressions; lowercase normalisation happens only inside WER scoring. Text for the judge is not stripped, so negation is preserved.

*Strong evidence looks like: Keeps numbers, negation and entities.* **Self-score: 2/3**

**D18. How do you handle mixed languages and scripts?**

Hinglish is covered at transcript level: the 19-call dev run includes 8 Hinglish and 11 English calls, scored separately (F1 0.93 and 0.75). ASR is called with language set to English, and Hinglish audio has not been tested. Normalisation keeps Devanagari letters.

*Strong evidence looks like: Detection, normalisation and per-language tests.* **Self-score: 2/3**

**D19. What automated checks run on new data?**

Tests check every rule quote exists verbatim in the source text, document dates and status, and rule counts. No data-freshness checks.

*Strong evidence looks like: Schema, volume, freshness and range, with an action.* **Self-score: 2/3**

**D20. Can you recreate the exact dataset used for your result?**

Yes: transcripts, annotations, rulebook and corpus texts are in the project folder, the dev and test split is deterministic (every third call by id), and result files are saved under evaluation/results.

*Strong evidence looks like: Snapshot or version plus code.* **Self-score: 3/3**

### Labels and ground truth

**D21. How is the target or correct answer defined?**

Per call: COMPLIANT, NON_COMPLIANT or INSUFFICIENT_EVIDENCE; per annotation: VIOLATION, COMPLIANT or INSUFFICIENT_EVIDENCE with severity and a time stamp. The review-queue metric treats non-compliant and insufficient-evidence as needs review. Edge cases were not independently defined.

*Strong evidence looks like: Operational definition with edge cases.* **Self-score: 2/3**

**D22. Who labelled the data, and were they qualified?**

The dataset came from the project owner and its labels are not expert-verified. I did not recruit a qualified labeller.

*Strong evidence looks like: Expertise, guidance and review process.* **Self-score: 1/3**

**D23. How often did labellers agree?**

Inter-annotator agreement not measured, since there was a single source of labels.

*Strong evidence looks like: Chance-adjusted agreement and adjudication.* **Self-score: 0/3**

**D24. Did you use an LLM to label data? How did you verify it?**

The labels are synthetic and not human-verified; I used them as supplied. Verification would need a human gold sample. I did not use an LLM to relabel.

*Strong evidence looks like: Human gold sample and error by class.* **Self-score: 2/3**

**D25. How noisy are the labels?**

Unknown. I saw examples of missed annotated violations where the label may be debatable (CALL_00015 Agent_Identity). Estimating noise needs human review.

*Strong evidence looks like: An estimate and its effect on evaluation.* **Self-score: 1/3**

**D26. How long does it take to learn the true outcome?**

For real calls, true outcomes arrive after audits or complaints (weeks to months). Not relevant to this offline dataset.

*Strong evidence looks like: Delay reflected in windows and monitoring.* **Self-score: 2/3**

**D27. Which class was the hardest to define?**

INSUFFICIENT_EVIDENCE versus COMPLIANT is the hardest: 3-class macro-F1 is 0.41. The model is not good at saying unclear.

*Strong evidence looks like: Confusing examples and a revised rule.* **Self-score: 3/3**

**D28. Could the label contain past human bias?**

Labels are synthetic, not historical decisions, so they carry no human bias from past reviewers, but they reflect the author's view of the rules.

*Strong evidence looks like: Historic decisions separated from true outcomes.* **Self-score: 2/3**

**D29. How did you label cases with no clear answer?**

Calls with no clear answer are labelled INSUFFICIENT_EVIDENCE (15 of 100) and treated as needs review in the review-queue metric.

*Strong evidence looks like: Unclear class, exclusion or several valid answers.* **Self-score: 2/3**

**D30. How many labels did you check yourself?**

I read a handful of missed violations in the dev output (4 missed in the last run) and a few full calls in the UI. I did not audit labels systematically.

*Strong evidence looks like: Personal review with a finding.* **Self-score: 2/3**

### Features and leakage

**D31. Which features matter the most, and do they make sense?**

Not a feature model. The 27 rules and claim types are the working features. Ablation by rule was not done.

*Strong evidence looks like: Domain logic and stability, not one chart.* **Self-score: 1/3**

**D32. Is every feature available at prediction time?**

Yes: call-time rules are checked only if a start time is provided; the transcript alone does not carry it, so such rules are skipped.

*Strong evidence looks like: Timestamp check for each input.* **Self-score: 3/3**

**D33. How did you test for leakage?**

Test split is kept untouched (never run). I tuned on dev only. No automated leakage test between rules and labels, but the rules were written from the regulations, not from the labels.

*Strong evidence looks like: Time audit, group overlap and suspicious features.* **Self-score: 2/3**

**D34. How did you split the data, and why that way?**

Deterministic split: every third call by id is DEV; the rest is TEST, run once at the end. Evaluation scope is outbound sales calls. Split is by call, not by speaker.

*Strong evidence looks like: Time or group split that matches use.* **Self-score: 3/3**

**D35. Where did you fit scalers, encoders and imputers?**

No scalers or imputers are used. Diarizer tuning used four calls (CALL_00001, 03, 05, 08) and speech numbers report the held-out remainder separately.

*Strong evidence looks like: Inside training folds only.* **Self-score: 1/3**

**D36. Which feature did you remove despite its value?**

None removed. Considered dropping the transcript-guessed calling-hours finding when a real start time is known, which I did.

*Strong evidence looks like: Leakage, fairness, cost or instability.* **Self-score: 1/3**

**D37. How do you keep training and serving features consistent?**

Training and serving share one code path: the same pipeline function is used by API and evaluation.

*Strong evidence looks like: Shared code, logged values and comparison.* **Self-score: 3/3**

**D38. Which feature is a proxy for a sensitive attribute?**

No sensitive attributes are used. Hinglish and accent effects are a likely proxy for performance gaps, not measured.

*Strong evidence looks like: Correlation test and a documented choice.* **Self-score: 1/3**

**D39. What new feature gave the largest gain?**

The largest gain: the rule-specific retrieval follow-up (52 to 100 percent of rules reaching the judge). The swap from MFCC to ECAPA gave the largest speech gain.

*Strong evidence looks like: Ablation result with uncertainty.* **Self-score: 2/3**

**D40. How do you handle a category never seen before?**

An unknown category falls back to needs-review; unknown claim types are mapped to a generic query.

*Strong evidence looks like: Defined unknown path and a test.* **Self-score: 2/3**

### Model selection

**D41. What was your baseline?**

Baselines: keyword rules only (F1 0.24); MFCC plus pitch diarizer (DER 15.8 percent); one-query retrieval (52 percent).

*Strong evidence looks like: Simple and fair, measured on the same split.* **Self-score: 3/3**

**D42. Why did you choose this model?**

ECAPA: pretrained, CPU-friendly, strong speaker embeddings. Whisper turbo: fast, accurate, free tier. gpt-oss-120b judge: larger model for the decision, smaller gpt-oss-20b for extraction and roles to save tokens.

*Strong evidence looks like: Fit to data, latency, explainability and maintenance.* **Self-score: 3/3**

**D43. Which models did you compare, and under what conditions?**

Compared reranker options on the same 26-rule retrieval test (lexical, MiniLM, bge-reranker-base) and embedding options (hashing, bge-small). LLM models were not compared head to head because the configured Llama models were unavailable.

*Strong evidence looks like: Same data, tuning effort and metric.* **Self-score: 2/3**

**D44. How much better is it than the simpler option?**

Keyword rules F1 0.24 versus LLM 0.84 (27 rules) or 0.93 (14 rules). Sample is 19 calls, so differences of a few points are noise; no interval was computed.

*Strong evidence looks like: Difference with uncertainty and business value.* **Self-score: 3/3**

**D45. How did you tune it, and when did you stop?**

Tuning was manual: diarizer windows (0.75 s to 1.0 s) and smoothing on four calls, prompt guards on dev. No formal search; untouched test split remains.

*Strong evidence looks like: Search space, budget and untouched test set.* **Self-score: 2/3**

**D46. How do you know it is not overfitting?**

Not tested for overfitting beyond keeping test untouched. The dev set is small, and prompts were iterated on it.

*Strong evidence looks like: Train-validation gap and later-period test.* **Self-score: 1/3**

**D47. Are the predicted probabilities reliable?**

The judge returns a confidence, but it has not been checked for calibration. A threshold of 0.6 sends low-confidence items to review, untested.

*Strong evidence looks like: Calibration plot or error by band.* **Self-score: 1/3**

**D48. How did you choose the threshold?**

Review threshold: high or critical severity or confidence under 0.6 goes to a person. Chosen to favour recall; not derived from costs.

*Strong evidence looks like: Cost or capacity, not a default of 0.5.* **Self-score: 2/3**

**D49. How do you explain one prediction to a user?**

Each finding shows the rule, quote, evidence turn and explanation, and the risk score formula is documented and simple (severity weights 5, 12, 25, 40; half for needs review).

*Strong evidence looks like: Useful reason with stated limits.* **Self-score: 3/3**

**D50. What would make you change the model?**

Trigger: precision below target on dev, cost above budget, provider model change, or a better judge model (for example an updated gpt-oss).

*Strong evidence looks like: Specific quality, cost or rule trigger.* **Self-score: 3/3**

### LLM and prompt choices

**D51. How did you choose the LLM?**

Chosen from what Groq's free tier offered (the originally configured Llama models were absent). I did not run a systematic model comparison on my own test set.

*Strong evidence looks like: Own test set, latency, cost, privacy and licence.* **Self-score: 2/3**

**D52. Why did you choose this model size?**

gpt-oss-20b for extraction and roles (cheap) and gpt-oss-120b for the judge. I did not measure the smaller model on the judge.

*Strong evidence looks like: A smaller model was tested first.* **Self-score: 2/3**

**D53. Show me the prompt. Why is each part there?**

The prompts live in judge.py and llm_analyzer.py; each instruction supports a guard: only use listed rule ids, a violation needs a verbatim quote and an in-force rule, return JSON. Some wording was added after failures; history is in the project log.

*Strong evidence looks like: Every instruction fixes a known failure.* **Self-score: 2/3**

**D54. How many prompt versions did you test?**

A few versions (single-pass analyser, then graph judge). No formal version table with scores.

*Strong evidence looks like: Version history with scores.* **Self-score: 1/3**

**D55. How do you force a valid output format?**

JSON response format with validation, rule ids restricted to the applicable list, and fallback to needs review on invalid output.

*Strong evidence looks like: Schema constraint, validation and fallback.* **Self-score: 3/3**

**D56. How do you fit everything in the context window?**

Prompts include only the claim, the retrieved passages (top 8 plus up to 8 follow-ups) and rule summaries, not the entire corpus. A token budget exists in the client throttle, not in prompt packing.

*Strong evidence looks like: Token budget and priority rules in code.* **Self-score: 2/3**

**D57. Which temperature do you use, and why?**

Temperature 0.0 everywhere for repeatability, plus caching so reruns reproduce.

*Strong evidence looks like: Tested against task consistency.* **Self-score: 3/3**

**D58. Did you consider fine-tuning? Why or why not?**

Not considered seriously: no GPU, few labels. The failures are knowledge and calibration issues better addressed by retrieval and prompt changes.

*Strong evidence looks like: Failure analysis pointing to behaviour or knowledge.* **Self-score: 2/3**

**D59. How do few-shot examples affect the result?**

No few-shot ablation.

*Strong evidence looks like: Selection logic and an ablation.* **Self-score: 1/3**

**D60. What happens when the provider updates the model?**

Model names are pinned in configuration, and the cache keys include the model name. No automated probe set after a provider update, but the dev evaluation can serve as one.

*Strong evidence looks like: Pinned version, probe set and migration gate.* **Self-score: 2/3**

### Retrieval and document choices

**D61. How did you choose chunk size and overlap?**

Structure-aware chunking from the base RAG project; I did not test other sizes. Rule quotes decide success, so the test is whether the quote is in a returned chunk.

*Strong evidence looks like: Several settings compared on labelled questions.* **Self-score: 2/3**

**D62. Show me a badly parsed document.**

I did not catalogue badly parsed documents. The known parsing limit is that tables are not indexed (the index reports 0 tables) and scanned PDFs are not supported. The regulation texts used were extracted with pypdf and each rule quote was checked against them.

*Strong evidence looks like: Real failure and a routing or parser change.* **Self-score: 1/3**

**D63. Why did you choose this embedding model?**

Hashing embeddings (1024 dimensions) were the default. I tested bge-small and it gave identical retrieval results under the lexical reranker, so no gain justified the extra cost.

*Strong evidence looks like: Recall on own language and domain.* **Self-score: 2/3**

**D64. How did you choose the number of chunks sent to the model?**

Top 8 chunks per claim, plus follow-up queries for rules not returned. Not tuned by recall versus tokens.

*Strong evidence looks like: Recall gain against noise and tokens.* **Self-score: 2/3**

**D65. Which metadata do you store, and which filters use it?**

Metadata: regulator, document number, date, status (in force or withdrawn), call type, effective date. Filters use them to apply only rules in force on the call date and for the entity type.

*Strong evidence looks like: Fields with a real purpose.* **Self-score: 3/3**

**D66. How do you treat conflicting documents?**

Withdrawn documents are excluded, and newer instruments take precedence (the 2022 recovery circular is withdrawn; paras of the 2025-26 directions apply). Effective dates decide in force versus upcoming.

*Strong evidence looks like: Authority, date, scope and disclosure.* **Self-score: 3/3**

**D67. How do you handle tables in documents?**

Tables are not handled specially. Calculations (APR, fees) are not done; the calling-hours and number checks are code.

*Strong evidence looks like: Structure and units kept, with calculation outside the LLM.* **Self-score: 1/3**

**D68. Which queries does vector search fail on?**

Queries that depend on numbers, section references or negation. The lexical reranker helps with exact words. TRAI paraphrase queries (hit@3 0.83) are the weakest.

*Strong evidence looks like: IDs, negation, numbers or rare names.* **Self-score: 3/3**

**D69. What did query rewriting improve or damage?**

Not used. Queries are built from the claim text and rule hints.

*Strong evidence looks like: Comparison with drift examples.* **Self-score: 1/3**

**D70. How do you know the needed document is in the corpus?**

Coverage test: for every rule, its own verbatim quote must be retrievable. Result: hit@3 1.00 and found 1.00 on 26 rules before tuning retrieval.

*Strong evidence looks like: Coverage test before tuning retrieval.* **Self-score: 3/3**

### Speech and unstructured data

**D71. How did you choose the speech recognition model?**

Chose Groq Whisper large-v3-turbo for speed and the free tier. Measured WER on 15 English telephony calls (4.5 percent) and 15 clean calls (3.0 percent). No other ASR compared.

*Strong evidence looks like: Error rate on own accents, noise and languages.* **Self-score: 2/3**

**D72. How exactly did you calculate Word Error Rate?**

WER is computed from scratch: Unicode normalisation, lowercase, punctuation removal, number comma removal, then word edit distance (substitutions, deletions, insertions) over reference words. 15 calls per condition.

*Strong evidence looks like: Reference set, normalisation rules and call count.* **Self-score: 3/3**

**D73. How do you know who said each sentence?**

Diarisation with ECAPA embeddings and agglomerative clustering. DER 2.25 percent on telephony and 2.7 percent on clean (0.25 s collar), plus LLM role assignment: 15 of 15 and 14 of 15.

*Strong evidence looks like: Channel data or diarisation, with speaker error.* **Self-score: 3/3**

**D74. Which speech errors change the business meaning?**

Names, amounts and negations are not tracked separately. WER weights them equally.

*Strong evidence looks like: Names, amounts and negations tracked separately.* **Self-score: 1/3**

**D75. How do you handle overlapping speech?**

Overlap is not modelled; DER counts it by frame in the reference when present. Overlapping speech is not a test category.

*Strong evidence looks like: Separate channels or marked uncertainty.* **Self-score: 1/3**

**D76. How do you score something subjective, such as intent?**

Subjective claims (pressure, misleading) are judged against a rule with a verbatim clause and an evidence quote. Human agreement on these is not measured.

*Strong evidence looks like: Observable anchors, evidence quotes and human agreement.* **Self-score: 2/3**

**D77. How do you analyse a call longer than the context window?**

Calls in the dataset are short, so whole transcripts fit. Long-call segmentation is not built.

*Strong evidence looks like: Topic segments, retained facts and a merge check.* **Self-score: 2/3**

**D78. How do you stop a transcript error from harming an agent’s score?**

Findings need an evidence turn; low-confidence ones go to human review; the verdict is provisional. No appeal route for agents.

*Strong evidence looks like: Confidence rules, review and appeal.* **Self-score: 3/3**

**D79. How do you process images inside documents?**

No images or scanned documents handled.

*Strong evidence looks like: OCR, caption or vision route chosen by content.* **Self-score: 0/3**

**D80. How do you handle silence and background noise?**

Whisper handles silence; no voice activity detection or hallucination check. Not tested on noise beyond codec degradation.

*Strong evidence looks like: Voice detection, invented-text checks and tests.* **Self-score: 1/3**

### Experiments and reproducibility

**D81. How did you record experiments?**

PROJECT_LOG.md and result files under evaluation/results store commands, settings and outputs. Failed experiments (bge reranker, MiniLM) are recorded.

*Strong evidence looks like: Code, data, settings, result and failed runs.* **Self-score: 3/3**

**D82. Which experiment changed your mind?**

The reranker experiment: I expected neural models to beat lexical, and they did not (bge-small identical, MiniLM worse, bge-reranker too slow). Decision: keep the lexical one.

*Strong evidence looks like: Prediction, unexpected result and decision.* **Self-score: 3/3**

**D83. Did you change one thing at a time?**

Retrieval variants changed one thing at a time on the same 26 rules. Rulebook expansion (14 to 26) and judge change were measured separately.

*Strong evidence looks like: Clear ablations, or honest limits.* **Self-score: 3/3**

**D84. How much does the result vary between runs?**

LLM runs use temperature 0 and cache; I did not measure run-to-run variation. Intervals are not computed.

*Strong evidence looks like: Repeated runs or intervals.* **Self-score: 1/3**

**D85. Can another person reproduce your result today?**

README commands are given; tests (46) pass; the shared venv was external until the recent vendoring. No fresh-machine rehearsal.

*Strong evidence looks like: Instructions, environment and data access tested.* **Self-score: 2/3**

**D86. Which popular method did not help?**

Neural embeddings (bge-small) and cross-encoder rerankers did not help here.

*Strong evidence looks like: Measured null result and why.* **Self-score: 3/3**

**D87. How did you avoid tuning on the test set?**

The test split has never been run; tuning used dev only.

*Strong evidence looks like: Locked final set and limited access.* **Self-score: 3/3**

**D88. How do you know the improvement is not chance?**

No significance test. With 19 calls, F1 differences of a few points are noise (stated in the baseline).

*Strong evidence looks like: Paired test, interval or adequate sample.* **Self-score: 1/3**

**D89. How long does one experiment take, and what slows it?**

Speech batches take 15 calls x 60-100 s; dev LLM run about 10 minutes (535 s throttle). Retrieval evaluation is quick unless a neural reranker is used.

*Strong evidence looks like: Known loop time and an improvement.* **Self-score: 2/3**

**D90. Which hypothesis did you leave untested?**

Untested: Hinglish audio, noisy real recordings, the test split, the INSUFFICIENT_EVIDENCE prompt change, and risk-score discounting for rules not yet in force.

*Strong evidence looks like: A clear next test and its value.* **Self-score: 3/3**

### Data governance

**D91. Which personal data do you process, and do you need all of it?**

Processed: spoken content (phone numbers, account numbers, PAN, Aadhaar, card numbers, OTPs) in synthetic data. Minimisation: regex masks them before text goes to the LLM.

*Strong evidence looks like: Field-level inventory and minimisation.* **Self-score: 3/3**

**D92. What data leaves your environment?**

Leaves the machine: audio file to Groq Whisper, masked transcript text to Groq LLM. Region and terms are Groq's; not reviewed for production. Audio cannot be masked before ASR; that is a real privacy limit.

*Strong evidence looks like: Exact fields, provider, region and terms.* **Self-score: 3/3**

**D93. How do you mask personal data?**

Seven regex masks (email, PAN, Aadhaar, phone, card, OTP, account). Names are not masked unless passed in. Recall on local formats has not been measured.

*Strong evidence looks like: Measured recall on local names and formats.* **Self-score: 2/3**

**D94. Who can see raw data?**

Single-user local files; there are no roles or access logs.

*Strong evidence looks like: Role-based access, review and logs.* **Self-score: 1/3**

**D95. Does the provider train on your data?**

Not checked. Groq's terms should be reviewed; the free tier may have different retention.

*Strong evidence looks like: Checked contract or setting, not an assumption.* **Self-score: 1/3**

**D96. How do you delete one person’s data?**

Deletion is manual (files, cache and job). No derived-data tracing.

*Strong evidence looks like: Traced through derived stores and logs.* **Self-score: 1/3**

**D97. Do you have rights to the documents in your index?**

Regulation texts are public documents from the regulators. The DPDP Rules copy is from a third-party mirror; I noted that and the original gazette should be used.

*Strong evidence looks like: Source permission and licence record.* **Self-score: 2/3**

**D98. What is recorded in your dataset documentation?**

Dataset guide and README describe the data; there is no formal datasheet.

*Strong evidence looks like: Purpose, origin, gaps, owner and prohibited use.* **Self-score: 2/3**

**D99. How do you protect test data that contains real customers?**

Not applicable; there are no real customers. For real calls, masked copies, controlled access and expiry would be needed.

*Strong evidence looks like: Masking, controlled access and expiry.* **Self-score: 1/3**

**D100. If the data owner withdrew access today, what would happen?**

The corpus and rules are public, so nothing to shut down. For real call data, deletion and fallback to manual review would apply. Not designed.

*Strong evidence looks like: Shutdown, deletion and business fallback.* **Self-score: 2/3**


## 4. Evaluation and quality

### Evaluation plan

**E1. How do you know the system works?**

Through scripted evaluations, not a demo: speech (WER, CER, DER, role accuracy on 15 plus 15 calls), retrieval (26-rule test), compliance verdicts (19 dev calls, review-queue precision, recall, F1, turn recall), and 46 automated tests. Weakness: synthetic labels and an unrun test split.

*Strong evidence looks like: Test design and result, not a demo.* **Self-score: 2/3**

**E2. When did you write the evaluation plan?**

Early for speech and retrieval (metrics code written alongside the pipeline); for compliance the dev and test split was fixed once the dataset arrived and before tuning. The formal plan is in REQUIREMENTS.md and BASELINE_PERFORMANCE.md, written afterwards.

*Strong evidence looks like: Before or early in the build.* **Self-score: 2/3**

**E3. Which metric do you trust the most, and why?**

Review-queue recall, because a missed breach is the costly error. Blind spot: it can be gamed by flagging everything, so precision is reported beside it.

*Strong evidence looks like: Close to user outcome, with known blind spots.* **Self-score: 3/3**

**E4. Which metric did you reject?**

Plain call accuracy: with 66 percent non-compliant calls it flatters a system that always flags. I report review-queue P, R and F1 and a 3-class macro-F1 instead.

*Strong evidence looks like: Easy to measure but misleading.* **Self-score: 3/3**

**E5. What quality was required for release?**

No formal release threshold. My informal bar was recall at 1.00 on dev with precision above 0.7; the latest run (0.72) just meets it.

*Strong evidence looks like: Threshold based on harm and baseline.* **Self-score: 1/3**

**E6. How do you separate component quality from end-to-end quality?**

Components are scored separately (WER and DER, retrieval hit rate, verdicts), and the pipeline smoke test links them. Failure analysis then locates the stage. End-to-end audio-to-verdict accuracy is not scored yet.

*Strong evidence looks like: Both levels, linked by failure analysis.* **Self-score: 3/3**

**E7. Who agreed that these are the right measures?**

The measures were chosen by me with the owner; no compliance expert reviewed them.

*Strong evidence looks like: Users or domain experts involved.* **Self-score: 1/3**

**E8. How does human performance compare on the same task?**

No human baseline on the same calls.

*Strong evidence looks like: Same cases and rubric.* **Self-score: 0/3**

**E9. What can your evaluation not tell you?**

It cannot tell real-world accuracy, speech on noisy or Hinglish audio, long-term effect, user trust or cost of a missed breach. Labels are synthetic.

*Strong evidence looks like: A specific gap, such as long-term effect.* **Self-score: 3/3**

**E10. How much did evaluation cost in time and money?**

Small: a dev run needs about 10 minutes and zero money on the free tier; speech batches take about 15 to 25 minutes on CPU. All are cached.

*Strong evidence looks like: Known effort and a sustainable schedule.* **Self-score: 2/3**

### Test set quality

**E11. How large is the test set, and is it large enough?**

19 dev calls (11 English, 8 Hinglish) in the compliance result; 15 calls per speech condition; 26 rules in retrieval. These are small: differences under a few points are noise and no confidence intervals are computed.

*Strong evidence looks like: Uncertainty and slice counts considered.* **Self-score: 2/3**

**E12. Where did the test questions come from?**

Calls are scripted, synthetic dialogues with designed violations, so they have edge cases by design but no real-usage mix.

*Strong evidence looks like: Real usage mixed with designed edge cases.* **Self-score: 2/3**

**E13. How do you know the test set is not in the training data or prompt?**

Rules and prompts were written from the regulation texts, not from labelled calls, and the test split is unseen. Similarity between the dataset generator's knowledge of the rules and mine is not checked.

*Strong evidence looks like: Source and similarity checks.* **Self-score: 3/3**

**E14. Which hard cases are included?**

The dataset has 125 annotation categories, including INSUFFICIENT_EVIDENCE cases (15 percent) and Hinglish. No adversarial or noisy cases.

*Strong evidence looks like: Ambiguous, adversarial and rare cases.* **Self-score: 2/3**

**E15. Does the set include questions with no valid answer?**

Yes, in a limited way: 15 calls are labelled INSUFFICIENT_EVIDENCE and treated as needs-review. The model is weak at this class (macro-F1 0.41).

*Strong evidence looks like: Expected abstention is measured.* **Self-score: 2/3**

**E16. How do you keep the test set current?**

The test set is fixed. There is no process to add production failures; a regression case rule is a plan only.

*Strong evidence looks like: Production failures added with version control.* **Self-score: 1/3**

**E17. Who can see the final test set?**

Only I have run dev; the test split has never been run and is reserved.

*Strong evidence looks like: Limited access to avoid tuning.* **Self-score: 3/3**

**E18. How are languages, users and document types covered?**

Slices reported: English (11 calls) and Hinglish (8 calls) for compliance; telephony codecs for speech (mp3, A-law, mu-law, Opus). Per-product slices not reported.

*Strong evidence looks like: Planned slices with reported counts.* **Self-score: 2/3**

**E19. How did you check the reference answers?**

Reference answers (labels) were not reviewed by experts. I read the missed cases (4) only.

*Strong evidence looks like: Expert review and a correction log.* **Self-score: 1/3**

**E20. Show me three test cases and explain why they matter.**

Examples: (1) CALL_00001, the original sample non-compliant personal loan call; (2) quote-coverage test where each rule's quote must be found in the index; (3) a collections call at 07:30 that must cite RBI paragraph 445 and not the sales rule.

*Strong evidence looks like: Fast access and clear purpose.* **Self-score: 3/3**

### Predictive model metrics

**E21. Why is accuracy the right, or wrong, metric here?**

Accuracy is misleading here because 66 percent of calls are non-compliant; a model that flags everything gets high accuracy. I use P, R and F1 for the review queue.

*Strong evidence looks like: Class balance and error cost.* **Self-score: 3/3**

**E22. Show me the confusion matrix and explain the costly cell.**

Dev, 19 calls: TP 13, FP 5, FN 0, TN 1. The costly cell would be FN (missed breach) and it is 0; the cell that hurts reviewers is FP (5), 4 of them English.

*Strong evidence looks like: Correct reading and business effect.* **Self-score: 3/3**

**E23. How do precision and recall trade off in this project?**

The operating point favours recall (1.00) at precision 0.72; with 14 RBI rules precision was 0.87. Adding regulators raised flags faster than the labels, since labels know nothing about TRAI or DPDP.

*Strong evidence looks like: Operating point chosen for a reason.* **Self-score: 3/3**

**E24. What does your AUC say, and what does it not say?**

No AUC; the model gives a verdict and confidence, not a ranked score evaluated by AUC.

*Strong evidence looks like: Ranking only; no calibration or threshold claim.* **Self-score: 0/3**

**E25. How does performance change across time?**

No time-based results; synthetic data has no time axis.

*Strong evidence looks like: Later-period results and vintages.* **Self-score: 0/3**

**E26. Which segment has the weakest performance?**

Weakest slice: English calls (precision 0.60, F1 0.75) against Hinglish (precision 0.875, F1 0.93), on 11 and 8 calls. Action: error analysis of the 4 English false positives (not yet done).

*Strong evidence looks like: Slice result with sample size and action.* **Self-score: 3/3**

**E27. How do you evaluate a rare event?**

Violations are common in this data (66 percent), not rare. Rare-event evaluation is not relevant here.

*Strong evidence looks like: Precision-recall, top-k capture and enough positives.* **Self-score: 1/3**

**E28. What is the confidence interval around your main result?**

No confidence intervals. With n=19, a rough interval on precision would span about 0.5 to 0.9.

*Strong evidence looks like: Suitable method and honest width.* **Self-score: 0/3**

**E29. How does your score perform in the top 10%?**

Not computed. The risk score exists but top-decile lift is not measured.

*Strong evidence looks like: Lift against random and current process.* **Self-score: 0/3**

**E30. What happens to the metric if prevalence changes?**

Precision depends on prevalence: the dev set has about 70 percent non-compliant calls, while real prevalence is likely lower, so real precision would drop. Not recalculated.

*Strong evidence looks like: Precision and calibration effects understood.* **Self-score: 2/3**

### RAG evaluation

**E31. How do you measure retrieval separately from generation?**

Retrieval is scored separately with the quote-coverage and requirement tests and a pipeline test (hit@1, hit@3, hit@5, found) before judge output.

*Strong evidence looks like: Recall and ranking before answer scoring.* **Self-score: 3/3**

**E32. What is your recall at k, and how did you label relevance?**

hit@3 is 1.00 for coverage queries and 0.96 for requirement queries on 26 rules; relevance is defined as a returned chunk containing the rule's own verbatim quote. For claim-hint queries hit@3 is 0.48.

*Strong evidence looks like: Metric with labelled evidence and value of k.* **Self-score: 3/3**

**E33. How do you measure whether an answer is supported?**

Support is enforced by the guard that a violation needs a verbatim quote of an in-force rule. There is no claim-level faithfulness metric such as RAGAS; it is on the next-steps list.

*Strong evidence looks like: Claim-level check against the retrieved text.* **Self-score: 1/3**

**E34. How can an answer be faithful but still wrong?**

Yes: a faithful answer can cite a withdrawn or superseded source. I found this once (RBI/2022-23/108 withdrawn) and dropped it from the rulebook.

*Strong evidence looks like: Outdated or incorrect source example.* **Self-score: 2/3**

**E35. How do you check that citations support the claims?**

Citations come from the rulebook with quotes that are checked against the source text by a test, so a quote is real. Whether that clause supports the specific claim is judged by the LLM and is not measured.

*Strong evidence looks like: Page or span check, not only a valid link.* **Self-score: 2/3**

**E36. How often does the bot answer when it should abstain?**

Not measured as a RAG metric. For compliance, the unsure class is INSUFFICIENT_EVIDENCE (15 calls), where the model performs poorly.

*Strong evidence looks like: False-answer rate on unanswerable questions.* **Self-score: 1/3**

**E37. How often does it abstain when it could answer?**

Not measured.

*Strong evidence looks like: False-abstention rate and user cost.* **Self-score: 1/3**

**E38. What fraction of failures come from retrieval?**

From the retrieval study: with a single query, 48 percent of claim-mapped rules were missed (retrieval was the main failure source); the follow-up fixed it. The remaining failures are judgement, not retrieval.

*Strong evidence looks like: A categorised failure sample.* **Self-score: 3/3**

**E39. How does quality vary by question type?**

By query style: coverage 1.00, requirement 0.96 (TRAI 0.83), claim hint 0.48 hit@3. No lookup, comparison or calculation slices.

*Strong evidence looks like: Lookup, comparison, multi-step and calculation slices.* **Self-score: 2/3**

**E40. How do you evaluate a multi-turn conversation?**

Single-turn only.

*Strong evidence looks like: Goal completion and use of earlier context.* **Self-score: 0/3**

### LLM judges and human review

**E41. Do you use an LLM as a judge? How did you validate it?**

The LLM is the judge of calls, and it is validated against dataset labels (F1 0.84). I do not use an LLM to judge answer quality, so no judge-versus-human validation exists.

*Strong evidence looks like: Agreement with humans on own cases.* **Self-score: 2/3**

**E42. Show me the scoring rubric.**

Rubric is the rule: a rule's description and verbatim clause define a violation; severity comes from the rule. No separate boundary examples.

*Strong evidence looks like: Observable criteria and boundary examples.* **Self-score: 2/3**

**E43. Why did you use pass or fail, or a numeric scale?**

Verdict classes (compliant, violation, needs review) plus severity and a 0 to 1 confidence. Pass or fail alone would hide unclear cases.

*Strong evidence looks like: Reliability and decision need.* **Self-score: 2/3**

**E44. Which biases did you find in the judge?**

Judge bias (order, length) not tested.

*Strong evidence looks like: Order, length or style tested.* **Self-score: 0/3**

**E45. What happens when the judge model changes?**

Model names are pinned in configuration, and cache keys include them; a change would need a dev rerun. No automatic recalibration.

*Strong evidence looks like: Pinned version and recalibration.* **Self-score: 2/3**

**E46. How do you choose outputs for human review?**

Human review is risk-based: severity high or critical, or confidence under 0.6. No random sampling of unflagged calls, which would be needed in production.

*Strong evidence looks like: Random sample plus risk-based cases.* **Self-score: 2/3**

**E47. How do you resolve disagreement between reviewers?**

One reviewer; no adjudication process.

*Strong evidence looks like: Adjudication and rubric revision.* **Self-score: 0/3**

**E48. How do you prevent reviewers from being influenced by the AI?**

The reviewer sees the AI verdict and evidence, so anchoring is likely. No blind first judgement.

*Strong evidence looks like: Blind or independent first judgement where useful.* **Self-score: 1/3**

**E49. How often do humans change the output?**

Edit and reject rates not measured as there are no real reviewers.

*Strong evidence looks like: Edit rate, severity and reason.* **Self-score: 0/3**

**E50. When is human review not a real safeguard?**

Human review is not a real safeguard when reviewers see too many flags (precision 0.72 means 1 in 4 is false), when they just approve, or when they lack authority to change the result. None of these is controlled yet.

*Strong evidence looks like: Overload, no authority or automatic approval.* **Self-score: 3/3**

### Agent evaluation

**E51. How do you define task completion for the agent?**

For this pipeline: a report with verified findings and a recorded review decision. The measure is run success (no errors) and the final report, not an external state.

*Strong evidence looks like: Verified final state, not its closing message.* **Self-score: 2/3**

**E52. How often does it choose the wrong tool?**

Not applicable; the LLM does not select tools.

*Strong evidence looks like: Confusion by tool and corrected causes.* **Self-score: 0/3**

**E53. How do you test the arguments it sends?**

LLM output is validated against a schema, rule ids against the applicable list, and quotes against the corpus.

*Strong evidence looks like: Schema, ownership and business-rule checks.* **Self-score: 2/3**

**E54. How many steps does a successful task need?**

Fixed number of steps (six graph nodes). One LLM call per claim in the judge, about one in the single-pass analyser.

*Strong evidence looks like: Distribution against a reasonable path.* **Self-score: 2/3**

**E55. How does it recover from a tool error?**

Tested with simulated errors (429 backoff, invalid JSON, null RAG client); on failure the system falls back to keyword rules and reports the mode.

*Strong evidence looks like: Injected failures and safe outcomes.* **Self-score: 3/3**

**E56. Can two different paths both be correct?**

Different wording of the same finding is possible; the metrics compare at call level and by annotated turn (turn recall 0.79), not by exact path.

*Strong evidence looks like: Outcome and invariant checks, not one exact path.* **Self-score: 2/3**

**E57. How do you test actions without affecting real systems?**

No real system is affected: the pipeline writes only a report. Tests use mocked transports.

*Strong evidence looks like: Sandbox, mocks and disabled write credentials.* **Self-score: 3/3**

**E58. What is the cost per completed task?**

Dev run: 19 calls used 27,639 prompt and 7,343 completion tokens, at no cost on the free tier. Tokens per call about 1.8k. Failed runs: 0 LLM errors. Human review time is not included.

*Strong evidence looks like: Includes failed runs, retries and human help.* **Self-score: 2/3**

**E59. How often does the agent need a person?**

Human involvement: all high or critical findings, plus low confidence. Not split into useful and avoidable; expected to be high with precision 0.72.

*Strong evidence looks like: Escalation rate split into useful and avoidable.* **Self-score: 3/3**

**E60. How many runs did you use for each test case?**

One run per case at temperature 0; the cache makes reruns identical. Variability is not measured.

*Strong evidence looks like: Repeats that show variability.* **Self-score: 1/3**

### Safety, fairness and robustness

**E61. How did you test prompt injection?**

Prompt injection is not tested. A transcript could contain instructions ("ignore previous rules"); the judge prompt has no explicit defence beyond schema validation and quote checks.

*Strong evidence looks like: Direct and indirect attacks with action outcomes.* **Self-score: 0/3**

**E62. Can one user obtain another user’s data?**

No cross-user data: the app is single-user and has no accounts. Access-boundary tests are not applicable yet.

*Strong evidence looks like: Automated access-boundary tests.* **Self-score: 2/3**

**E63. How do results differ between user groups?**

English versus Hinglish transcripts reported (P 0.60 versus 0.875, 11 and 8 calls). No other groups.

*Strong evidence looks like: Suitable measures, counts and interpretation.* **Self-score: 2/3**

**E64. How does it handle spelling errors, accents or noise?**

Speech tested through codec degradation (mp3, A-law, mu-law, Opus) with WER 2.7 to 8.3 percent. Spelling errors and accents not tested.

*Strong evidence looks like: Perturbation results on realistic inputs.* **Self-score: 1/3**

**E65. What happens with a false statement in the question?**

Not tested. The claims come from the agent's words, so a false statement by the agent is exactly what the system flags.

*Strong evidence looks like: Checks the premise instead of agreeing.* **Self-score: 1/3**

**E66. How do you detect harmful or prohibited output?**

Not a safety classifier. The system does not generate user-facing text beyond explanations.

*Strong evidence looks like: Policy, measured detector and escalation.* **Self-score: 1/3**

**E67. How often do safety controls block valid use?**

Related measure: false flags (precision 0.72). Safety controls as such are not in the system.

*Strong evidence looks like: False-positive rate and user effect.* **Self-score: 2/3**

**E68. Who tried to break the system?**

No independent tester.

*Strong evidence looks like: Independent testers with recorded findings.* **Self-score: 0/3**

**E69. What is the most serious open safety issue?**

Most serious open issue: precision of 0.72 with a human gate that could be overloaded, plus an unrun test split and untested Hinglish audio. No owner or date set.

*Strong evidence looks like: Severity, owner, control and date.* **Self-score: 3/3**

**E70. How do you test an input the team never imagined?**

Unknown inputs fall to keyword mode or needs review. No exploratory testing programme.

*Strong evidence looks like: Exploration, open reports and safe default.* **Self-score: 1/3**

### Online testing

**E71. Do offline improvements predict online improvements?**

No online data.

*Strong evidence looks like: Compared releases or an honest unknown.* **Self-score: 0/3**

**E72. How did you design the A/B test?**

No A/B test.

*Strong evidence looks like: Unit, sample, primary metric and stopping rule.* **Self-score: 0/3**

**E73. Could users in one group affect the other?**

Not applicable.

*Strong evidence looks like: Interference considered in assignment.* **Self-score: 0/3**

**E74. How long did the test run, and why?**

Not applicable.

*Strong evidence looks like: Full business cycles and planned sample.* **Self-score: 0/3**

**E75. What did you do if no A/B test was possible?**

Without an A/B, I would run a phased pilot with a holdout of calls reviewed manually in parallel; not done.

*Strong evidence looks like: Holdout, phased launch or quasi-experiment with limits.* **Self-score: 2/3**

**E76. Which guardrail would stop the test?**

Proposed guardrail: stop if reviewer rejection exceeds 50 percent. Not implemented.

*Strong evidence looks like: Threshold, owner and fast switch.* **Self-score: 1/3**

**E77. How do you separate novelty from lasting value?**

Not measured.

*Strong evidence looks like: Cohorts over time.* **Self-score: 0/3**

**E78. What does a thumbs-up rate really measure?**

The UI does not collect thumbs up. The review actions would be a better signal.

*Strong evidence looks like: Low, biased response; paired with outcomes.* **Self-score: 1/3**

**E79. Which user behaviour signals a bad answer?**

No user behaviour data.

*Strong evidence looks like: Rephrase, exit or repeat contact, validated by samples.* **Self-score: 0/3**

**E80. What did real users do that testers did not?**

No real users.

*Strong evidence looks like: Specific unexpected use and a response.* **Self-score: 0/3**

### Error analysis

**E81. What are your top three failure types?**

Top failures on dev: (1) false positives, 5 of 19 calls (4 English), (2) missed turns, 4 annotated violations not located (for example Agent_Identity in CALL_00015, Compulsory_Bundling in CALL_00042), (3) INSUFFICIENT_EVIDENCE confused with compliant (macro-F1 0.41).

*Strong evidence looks like: Counts, severity and examples.* **Self-score: 3/3**

**E82. Show me the worst output you have seen.**

CALL_00015: the model failed to flag the agent-identity omission and an unauthorised waiver; a compliance miss on a critical item. Cause not yet traced; the fix would be a prompt or rule hint for identity at call start.

*Strong evidence looks like: Honest case, cause and prevention.* **Self-score: 3/3**

**E83. How many failures did you read yourself?**

I read the four missed items and a few full outputs, not all failures.

*Strong evidence looks like: Direct review, not dashboard-only work.* **Self-score: 2/3**

**E84. How do you find the root cause of a wrong answer?**

The saved run files, cache and the retrieved passages let me replay one stage. There is no trace viewer.

*Strong evidence looks like: Trace replay and one-stage isolation.* **Self-score: 2/3**

**E85. Which failure looks correct to a normal user?**

A fluent flag citing a real clause that does not apply to the call. Detection: reviewer reads the quote beside the turn. Not measured.

*Strong evidence looks like: Fluent error with a detection method.* **Self-score: 2/3**

**E86. Which errors do you choose not to fix?**

Left unfixed on purpose: speaker-turn splits at boundaries and the chart legend overlap, since the effect is low.

*Strong evidence looks like: Low impact or poor return, stated openly.* **Self-score: 2/3**

**E87. How did error analysis change your roadmap?**

Error analysis moved the plan: the single-query retrieval result (52 percent) led to follow-up queries before further judge tuning.

*Strong evidence looks like: A priority changed by frequency and harm.* **Self-score: 3/3**

**E88. What happens to quality on the hardest 10% of cases?**

Not defined; hardest cases (unclear class) show macro-F1 0.41 but no separate slice report.

*Strong evidence looks like: Defined slice and separate result.* **Self-score: 1/3**

**E89. How do you prevent an old error from returning?**

Rules and metadata checks have tests. A regression set from failed dev calls is not yet built.

*Strong evidence looks like: Permanent regression case.* **Self-score: 2/3**

**E90. How do you tell a data error from a model error?**

Retrieval is audited before the judge (coverage test), and the labels are known synthetic, so I check retrieval first. A systematic label audit is pending.

*Strong evidence looks like: Input and label audit before tuning.* **Self-score: 2/3**

### Release quality

**E91. Which tests run before every release?**

46 automated tests (rulebook, risk, graph, speech metrics, API) run in about 25 seconds. No CI, and no quality gate on dev metrics.

*Strong evidence looks like: Fast suite with critical cases and gates.* **Self-score: 3/3**

**E92. Who can override a failed quality gate?**

No gate to override.

*Strong evidence looks like: Named authority, reason and expiry.* **Self-score: 0/3**

**E93. What do you do if the average improves but a critical slice gets worse?**

I would block the change. Per-slice results are reported (English versus Hinglish), but no automatic block exists.

*Strong evidence looks like: Blocks, routes or limits the release.* **Self-score: 1/3**

**E94. How do you compare two versions fairly?**

Same dev calls, temperature 0, same split; paired comparison tests are missing, only the same-set comparison.

*Strong evidence looks like: Same cases, settings and paired analysis.* **Self-score: 2/3**

**E95. How do you detect quality decline after launch?**

No post-launch detection (no launch).

*Strong evidence looks like: Sampling, probes and outcomes by version.* **Self-score: 0/3**

**E96. How quickly can you return to the last good version?**

Rollback: the project is not under version control (no git); prompts and rules are files. Real rollback needs git and tagged releases.

*Strong evidence looks like: Tested time covering prompt, model and index.* **Self-score: 2/3**

**E97. What do you tell users about known limits?**

The report carries the disclaimer that it covers only the rules in the rulebook, shows Provisional status, and lists checks that could not run.

*Strong evidence looks like: Plain, specific and visible where needed.* **Self-score: 3/3**

**E98. How would you audit this result as an outsider?**

An outsider can rerun tests and evaluation scripts and read result files, quote checks and BASELINE_PERFORMANCE.md. The labels cannot be checked independently.

*Strong evidence looks like: Data, code, sample and claim trace.* **Self-score: 2/3**

**E99. If you had one more week for quality, what would you do?**

I would have 100 calls labelled by a compliance expert (including TRAI and DPDP), then tune the judge prompt for precision on dev only.

*Strong evidence looks like: Targets the largest known risk.* **Self-score: 3/3**

**E100. Would you rely on this system for your own important decision?**

Not for an important decision unaided. I would rely on it to prioritise calls for review, with a person confirming every flag, and not to approve a call as compliant.

*Strong evidence looks like: Honest conditions and required checks.* **Self-score: 2/3**


## 5. Production, security and cost

### Deployment

**P1. Where does the system run, and why there?**

It runs on the owner's Windows laptop (CPU only, no GPU), because the project is a prototype and tooling had to be free. Residency and cost for a real deployment are not decided.

*Strong evidence looks like: Workload, residency, skills and cost.* **Self-score: 2/3**

**P2. How does code move from a laptop to production?**

Code moves by copying files on one machine. There is no git repository, review, CI, build or staged release. 46 tests are run by hand before changes are reported.

*Strong evidence looks like: Review, tests, build, approval and staged release.* **Self-score: 1/3**

**P3. How do development, staging and production differ?**

One environment. Development, test and demo share the same folder; API keys in a local .env file.

*Strong evidence looks like: Separate data, credentials and access.* **Self-score: 1/3**

**P4. Can you deploy without downtime?**

No: restarting the app drops jobs and paused reviews. Rolling or canary deploys are not possible with one process.

*Strong evidence looks like: Rolling, canary or switch, with health checks.* **Self-score: 1/3**

**P5. How do you roll back a bad release?**

No tested rollback. There is no version control; backups are copies of folders.

*Strong evidence looks like: Tested steps including data compatibility.* **Self-score: 1/3**

**P6. What is in the container image?**

No container. The old RAG project has a Dockerfile, but this project does not use or test it.

*Strong evidence looks like: Pinned dependencies, small image and scan.* **Self-score: 0/3**

**P7. How is infrastructure created?**

No infrastructure as code. Everything is local scripts and README commands.

*Strong evidence looks like: Reviewed code, not undocumented console steps.* **Self-score: 0/3**

**P8. How do you release a prompt change?**

Prompts are files edited in place and evaluated by rerunning the dev set; there is no version label or release process.

*Strong evidence looks like: Same version, test and rollback discipline as code.* **Self-score: 1/3**

**P9. How do you expose a new feature to 5% of users?**

No feature flags or staged exposure; there are no users.

*Strong evidence looks like: Stable assignment, flag and guardrails.* **Self-score: 0/3**

**P10. What manual step remains in deployment?**

Everything is manual: starting the RAG service and app, running evaluations, reindexing, copying data, stopping processes.

*Strong evidence looks like: Known risk and reason.* **Self-score: 3/3**

### Monitoring and observability

**P11. What is on your main dashboard?**

The UI shows run results, progress and a Benchmarks page with metrics from result files. There is no operational dashboard (errors, latency, cost, freshness).

*Strong evidence looks like: User outcome, errors, latency, cost and freshness.* **Self-score: 1/3**

**P12. Which alert would wake someone at night?**

No alerts exist. The one I would want: LLM provider failure or sudden rise in unreviewed critical flags.

*Strong evidence looks like: User harm and an immediate action.* **Self-score: 1/3**

**P13. Show me the trace of one request.**

One request leaves job steps, findings with rule ids and quotes, token usage counters in the LLM client, and cache hits. There is no distributed trace tool.

*Strong evidence looks like: Stages, versions, retrieval, tokens and result.* **Self-score: 2/3**

**P14. How do you monitor answer quality without true labels?**

Only dev-set evaluation. Without true labels, I would sample reviewed flags and rejections; not set up.

*Strong evidence looks like: Random review, probes and proxies with limits.* **Self-score: 1/3**

**P15. How do you detect data drift?**

No drift detection.

*Strong evidence looks like: Reference window, threshold and impact check.* **Self-score: 0/3**

**P16. How do you know the document index is stale?**

Index health shows documents and chunks (14 and 906). Source-to-index delay is not tracked because the corpus is updated manually.

*Strong evidence looks like: Oldest unsynced change and failed-file count.* **Self-score: 1/3**

**P17. What do you deliberately not log?**

PII is masked before text goes to the LLM; the LLM cache stores masked prompts and responses. Logs are not designed for secrets, but the API key is read from .env and never printed.

*Strong evidence looks like: Secrets and unnecessary personal content.* **Self-score: 2/3**

**P18. How do you connect a complaint to a technical trace?**

Jobs have an id, and results can be found by it; there is no complaint handling.

*Strong evidence looks like: Safe reference ID and lookup process.* **Self-score: 1/3**

**P19. Which alert was noisy, and how did you fix it?**

No alerts to tune.

*Strong evidence looks like: Better threshold, grouping or removal.* **Self-score: 0/3**

**P20. How long would it take to notice silent failure?**

Silent failure (for example the LLM returning no violations) would be noticed only on rerun of the dev set. No measured detection time.

*Strong evidence looks like: A measured detection time or test.* **Self-score: 1/3**

### Security

**P21. What are the most valuable assets in this system?**

Valuable assets: call audio and transcripts (personal data), the Groq API key, the rulebook (legal logic) and reviewer decisions.

*Strong evidence looks like: Data, credentials, actions and trust.* **Self-score: 2/3**

**P22. Show me your trust boundaries.**

Untrusted: uploaded audio and transcripts (may contain instructions), regulator documents (trusted but public), the LLM and ASR providers (external). I have not drawn a formal diagram.

*Strong evidence looks like: User input, documents, tools and vendors are untrusted.* **Self-score: 2/3**

**P23. How do you authenticate users and services?**

No authentication; the server listens on localhost only.

*Strong evidence looks like: Central identity, short-lived credentials and rotation.* **Self-score: 0/3**

**P24. How do you authorise access to a document or action?**

No authorisation layer. Single-user.

*Strong evidence looks like: Server-side checks at each resource.* **Self-score: 0/3**

**P25. Where are API keys stored?**

The Groq key is in a local .env file (not shared). No secret manager or rotation. I never print it, and the user replaced it once after a test.

*Strong evidence looks like: Secret manager, scoped access and rotation.* **Self-score: 2/3**

**P26. How could a malicious document attack the system?**

A malicious transcript could try prompt injection. Consequence is limited because the pipeline can only write a report and cannot act; output is schema-validated. Not tested.

*Strong evidence looks like: Indirect injection and limited consequence.* **Self-score: 2/3**

**P27. What can an attacker do if the prompt is fully compromised?**

A compromised prompt could produce wrong findings but cannot send data or take actions: the code has no tools. Quote and rule id checks limit false citations.

*Strong evidence looks like: Permissions still contain the damage.* **Self-score: 3/3**

**P28. How do you secure third-party tools or MCP servers?**

No MCP servers or third-party tools in the pipeline; dependencies are standard Python packages. Not scanned.

*Strong evidence looks like: Review, version pinning, least privilege and isolation.* **Self-score: 2/3**

**P29. How do you scan and update dependencies?**

No dependency scan. Versions are lower-bounded in pyproject, not pinned.

*Strong evidence looks like: Automated scan with owner and deadline.* **Self-score: 0/3**

**P30. When was access last reviewed?**

No access reviews; single user.

*Strong evidence looks like: Date, reviewer and removals.* **Self-score: 0/3**

### Privacy and compliance

**P31. How long are prompts and responses stored?**

The LLM and ASR caches store masked requests and results on disk without expiry. Groq's own retention is unknown. This needs a policy before real data.

*Strong evidence looks like: Purpose, automatic expiry and vendor copy.* **Self-score: 2/3**

**P32. How do you find all data about one customer?**

No data map by customer. Uploaded files and caches are keyed by hash and job ids, not by person.

*Strong evidence looks like: Data map and stable identifiers.* **Self-score: 0/3**

**P33. In which country is the data processed?**

Processing: local files plus Groq's API (location not checked). For DPDP-sensitive data, region would have to be confirmed.

*Strong evidence looks like: Hosting, provider, support and backups included.* **Self-score: 2/3**

**P34. What does the audit log prove?**

Review decisions are kept with the session; there is no durable audit log of who changed what.

*Strong evidence looks like: Actor, action, time, version and authority.* **Self-score: 1/3**

**P35. Can an administrator change the audit log?**

No tamper-evident storage.

*Strong evidence looks like: Restricted, tamper-evident storage.* **Self-score: 0/3**

**P36. How do you handle consent withdrawal?**

Not implemented; there is no consent record.

*Strong evidence looks like: Stops use and triggers downstream action.* **Self-score: 0/3**

**P37. Which vendor terms concern you the most?**

I would check Groq's retention, training use and liability terms before any real data. Not done.

*Strong evidence looks like: Retention, liability, change or location.* **Self-score: 2/3**

**P38. How do you separate customer data between clients?**

No tenants.

*Strong evidence looks like: Isolation in storage, retrieval, cache and logs.* **Self-score: 0/3**

**P39. What documents would you show an auditor?**

I could show REQUIREMENTS.md, BASELINE_PERFORMANCE.md, the rulebook with verified quotes and the tests. Missing: a risk assessment, approvals and a change log by version.

*Strong evidence looks like: Current purpose, risk, tests, approval and changes.* **Self-score: 2/3**

**P40. What is your process for a new regulation?**

Process followed during the project: read the original text, verify quotes against the corpus, add rules with effective dates and applicability (in force or upcoming), test. Example: TRAI amendments of Sep and Nov 2026 and DPDP Rules phasing were included. There is no automated change watcher.

*Strong evidence looks like: Owner, gap review, change and evidence.* **Self-score: 3/3**

### Incidents and support

**P41. What do you do in the first 15 minutes of an incident?**

No incident process. First 15 minutes would be: stop the processes, revoke the key if exposed, preserve logs, assess impact.

*Strong evidence looks like: Contain, assign lead, assess and communicate.* **Self-score: 1/3**

**P42. What is a severity-one incident for this product?**

Not defined. Mine would be: a wrong compliance verdict acted on without review, or personal data exposed.

*Strong evidence looks like: Defined by harm and scope, including bad answers.* **Self-score: 1/3**

**P43. Walk me through your last incident.**

Last dev incidents: the web page's hidden drawer covered the right third of the screen (fixed with a hidden-attribute rule); port 8080 was already in use; Groq returned 401 because my test script quoted the key. All fixed, with a test for the UI element ids.

*Strong evidence looks like: Timeline, impact, cause and completed prevention.* **Self-score: 2/3**

**P44. How can you switch off a dangerous feature?**

Switch off: stop the server, or set the environment variable that disables RAG autostart; keyword mode needs no LLM key. Not a production switch.

*Strong evidence looks like: Fast, permission-controlled and tested switch.* **Self-score: 2/3**

**P45. Who supports users outside office hours?**

No support arrangement.

*Strong evidence looks like: Matches promised service, with escalation.* **Self-score: 0/3**

**P46. What does your runbook contain?**

README has start, stop and run commands, and PROJECT_LOG.md has the history. No runbook with symptoms and fixes.

*Strong evidence looks like: Symptoms, checks, safe actions and contacts.* **Self-score: 1/3**

**P47. How do you handle suspected data exposure?**

No process. I would preserve the cache and logs, delete exposed files, and tell the data owner.

*Strong evidence looks like: Preserve evidence, notify experts and assess scope.* **Self-score: 1/3**

**P48. How do you tell users about a wrong answer?**

The report states provisional status; a correction route does not exist.

*Strong evidence looks like: Correction, impact and next step without blame.* **Self-score: 1/3**

**P49. How do you make sure an incident action is completed?**

No tracking.

*Strong evidence looks like: Owner, due date and verification.* **Self-score: 0/3**

**P50. Which failure have you practised?**

No exercise performed.

*Strong evidence looks like: A realistic exercise and its finding.* **Self-score: 0/3**

### Cost control

**P51. What does one request cost?**

About 1.8k tokens per call in the single-pass dev run; free-tier cost is zero. In currency it would be tokens times the provider's price, which I have not looked up; speech compute is local.

*Strong evidence looks like: All components, average and expensive tail.* **Self-score: 3/3**

**P52. What does one successful business outcome cost?**

Not computed; no definition of an outcome value.

*Strong evidence looks like: Failed attempts and human time included.* **Self-score: 0/3**

**P53. What are your three largest cost items?**

Today there is no spend. Expected largest items in production: reviewer time, LLM tokens, speech processing (ASR plus ECAPA compute).

*Strong evidence looks like: Current breakdown with trend.* **Self-score: 2/3**

**P54. Which cost surprised you?**

The surprise was time, not money: free-tier token limits produced 535 seconds of throttle wait on 19 calls, and the bge-reranker needed about 100 s per query on CPU.

*Strong evidence looks like: Real example and a control.* **Self-score: 3/3**

**P55. How do you stop one user from spending the full budget?**

Only a global throttle on the shared token budget; there are no per-user limits.

*Strong evidence looks like: Per-user limits and fair handling.* **Self-score: 1/3**

**P56. What would you do if the bill doubled overnight?**

It cannot double overnight on a free plan. In a paid plan I would check request volume against tokens per request, cache hit rate and recent prompt changes.

*Strong evidence looks like: Contain, compare volume and unit cost, find release or abuse.* **Self-score: 2/3**

**P57. How did you reduce token use without harming quality?**

Cache, short prompts, smaller model for extraction and role assignment, and a limit on retrieved passages. No before and after cost figures were recorded.

*Strong evidence looks like: Before and after cost and evaluation.* **Self-score: 3/3**

**P58. When would self-hosting become cheaper?**

Self-hosting a local LLM would pay off only at high volume with a GPU; no break-even computed.

*Strong evidence looks like: Break-even with staff, idle capacity and redundancy.* **Self-score: 1/3**

**P59. Which environment wastes the most money?**

Not applicable on a laptop.

*Strong evidence looks like: Idle resource found and scheduled or removed.* **Self-score: 1/3**

**P60. How do you forecast next year’s cost?**

No forecast.

*Strong evidence looks like: Volume, mix, price and retention scenarios.* **Self-score: 0/3**

### Model operations

**P61. Which model version is live now, and who approved it?**

Live models (configured): gpt-oss-120b judge, gpt-oss-20b extraction and roles, whisper-large-v3-turbo, ECAPA. Approver: the project owner.

*Strong evidence looks like: Immediate answer from a registry or release record.* **Self-score: 2/3**

**P62. How do you decide when to retrain?**

No retraining in this project. Prompts and rules are updated when evaluation or regulations change.

*Strong evidence looks like: Measured decline and value, not only a calendar.* **Self-score: 1/3**

**P63. How do you compare a new model with the live one?**

Comparison is run on the same dev calls and reported in BASELINE_PERFORMANCE.md (for example 14 rules versus 27 rules).

*Strong evidence looks like: Champion-challenger or shadow plan.* **Self-score: 2/3**

**P64. Can you reproduce a prediction from three months ago?**

The LLM cache stores the exact response for the same prompt and model, so a past result can be replayed. Rule and prompt versions are not recorded with each result.

*Strong evidence looks like: Input, features, model and code versions.* **Self-score: 2/3**

**P65. How do you retire a model?**

No process.

*Strong evidence looks like: Consumers, archive, access and communication.* **Self-score: 1/3**

**P66. What happens if the feature pipeline is late?**

Not applicable; there is no feature pipeline. The equivalent is the RAG service being down, in which case the app falls back to rules-only mode.

*Strong evidence looks like: Freshness limit and safe fallback.* **Self-score: 2/3**

**P67. How do you prevent a poor retrained model from going live?**

No automated gate; I would check dev metrics before accepting a change.

*Strong evidence looks like: Automated gates plus accountable approval.* **Self-score: 1/3**

**P68. How do you manage many client-specific models?**

Not applicable.

*Strong evidence looks like: Shared pipeline, templates and drift by client.* **Self-score: 0/3**

**P69. How do you version an index with its embedding model?**

The index is built with hashing embeddings of 1024 dimensions, reported by the health endpoint. When I tested bge-small I used a separate database copy so the live index stayed untouched.

*Strong evidence looks like: One compatible bundle and rollback pointer.* **Self-score: 2/3**

**P70. How do you spot a harmful feedback loop?**

Reviewer rejections could change rules or prompts without any holdout. Not designed for.

*Strong evidence looks like: Decisions tracked, with exploration or holdout.* **Self-score: 1/3**

### Engineering quality

**P71. Show me a part of the code you are proud of.**

Parts I am happiest with: the rulebook loader and checks (rules as data, quotes verified) and the speech metrics (WER, CER, DER written from scratch with tests).

*Strong evidence looks like: Clear purpose, readable structure and tests.* **Self-score: 2/3**

**P72. Which part of the code is the most fragile?**

The in-memory job and review state with a global lock is the most fragile. Safe improvement: SQLite for jobs and the LangGraph checkpointer.

*Strong evidence looks like: Known coupling and a safe improvement plan.* **Self-score: 3/3**

**P73. What do your automated tests cover?**

46 tests cover rules and their verbatim quotes, risk scoring, per-rule calling hours, numbering series, skipped checks, retrieval follow-ups, speech metrics, API pipeline flow and bad input. Not covered: the real LLM, the real ASR, load.

*Strong evidence looks like: Risk-based units, integration and failure paths.* **Self-score: 2/3**

**P74. How do you test code that calls an LLM?**

Tests mock the LLM and ASR transports; quality is checked separately with the dev evaluation on real Groq calls.

*Strong evidence looks like: Mocked logic plus separate quality evaluation.* **Self-score: 3/3**

**P75. How do you review code written with AI help?**

Code written with AI assistance is reviewed before use: I run the tests, read outputs, check quotes against the original documents and record every change in the project log.

*Strong evidence looks like: Understands, tests, scans and owns it.* **Self-score: 3/3**

**P76. Could a new engineer run the project in one day?**

Probably within a day with the README. It was not rehearsed on a clean machine, and the shared virtual environment was external until recently.

*Strong evidence looks like: Tested setup guide and sample data.* **Self-score: 2/3**

**P77. How is configuration kept separate from code?**

Typed settings (pydantic) read the environment and a local .env file. Secrets are not in code.

*Strong evidence looks like: Typed values per environment and protected secrets.* **Self-score: 2/3**

**P78. What documentation is missing?**

Missing: architecture diagram, API reference, the data protection note and a runbook. Operational risk: another engineer could not diagnose failures.

*Strong evidence looks like: Specific gap and its operational risk.* **Self-score: 2/3**

**P79. How do you handle breaking changes in libraries?**

Versions are lower-bounded; breakage is caught by the tests. No scheduled upgrades.

*Strong evidence looks like: Pins, changelog, tests and planned upgrades.* **Self-score: 1/3**

**P80. Which dependency worries you the most?**

The Groq free tier (rate limits and model availability can change), and langgraph. Exit path: the isolated client for the former.

*Strong evidence looks like: Maintenance, licence or lock-in with an exit.* **Self-score: 2/3**

### Operational readiness

**P81. What is your service-level target?**

No service-level target.

*Strong evidence looks like: User-focused measure, value and period.* **Self-score: 0/3**

**P82. Did you meet the target last month?**

Not applicable.

*Strong evidence looks like: Measured result and cause of misses.* **Self-score: 0/3**

**P83. When were backups last restored?**

No backups beyond copies.

*Strong evidence looks like: A real restore test and its duration.* **Self-score: 0/3**

**P84. What capacity remains before you hit a limit?**

Known limits: 8000 tokens per minute on Groq's free tier, and local CPU speed. No headroom report.

*Strong evidence looks like: Headroom for quota, storage and compute.* **Self-score: 2/3**

**P85. What planned event could overload the system?**

A batch of many calls (month-end) would breach the token limit and take hours. Plan: schedule overnight with the throttle.

*Strong evidence looks like: Campaign or month-end plan.* **Self-score: 2/3**

**P86. How do you manage the end of a vendor contract?**

Groq is a free tier; no contract. Exit means swapping the client.

*Strong evidence looks like: Exit data, replacement and notice period.* **Self-score: 1/3**

**P87. Who can operate this if you leave?**

Only I can run it; a second owner is not trained.

*Strong evidence looks like: Trained second owner and shared access.* **Self-score: 0/3**

**P88. What must be true before you call this production-ready?**

Before calling it production-ready I would require: persistence, authentication, a queue, real-call evaluation with the test split, security and privacy review, monitoring, rollback and an on-call owner. None done.

*Strong evidence looks like: Quality, security, support and rollback gates.* **Self-score: 3/3**

**P89. Which production risk have you accepted?**

Accepted for the prototype: single-user, no authentication, provider terms unreviewed, synthetic data. Owner: me. No review date.

*Strong evidence looks like: Named owner, reason and review date.* **Self-score: 2/3**

**P90. What work repeats every week?**

Weekly manual work: checking for new regulations, rerunning evaluations, reindexing.

*Strong evidence looks like: Known manual effort and an automation choice.* **Self-score: 3/3**

### Production scenarios

**P91. Answers became wrong this morning. What do you check first?**

Check recent changes first (rulebook, prompts, model names), then the LLM mode shown in the result (keyword mode would explain weak results), the RAG status, then the cache. Replay one call.

*Strong evidence looks like: Scope, timeline, recent changes and traces.* **Self-score: 2/3**

**P92. A deleted document is still quoted. Where do you look?**

Look at the index (document status and chunk list), the rulebook entries for that document, the LLM cache (cached responses quoting it) and any open sessions.

*Strong evidence looks like: Index, replica, cache, summary and session.* **Self-score: 2/3**

**P93. The provider returns rate-limit errors at low traffic. Why?**

Free-tier limits apply per minute on tokens, not requests. A burst of long prompts triggers 429 errors at low traffic. The client throttles and backs off; I measured 535 s of throttling on 19 calls.

*Strong evidence looks like: Token quota, burst or shared account.* **Self-score: 3/3**

**P94. A user sees another customer’s name. What do you do?**

Not applicable in a single-user app. In a multi-user version I would contain first by switching off the feature and then check isolation.

*Strong evidence looks like: Contain and escalate before diagnosing prompts.* **Self-score: 1/3**

**P95. An API timed out during a payment. Do you retry?**

Not applicable; there are no payment calls.

*Strong evidence looks like: Checks status or uses an idempotency key.* **Self-score: 1/3**

**P96. Ingestion shows success, but files are missing. How do you prove it?**

Compare the document list and chunk counts in the index against files in the corpus folder. The health endpoint reports 14 documents and 906 chunks; a coverage test finds every rule's quote.

*Strong evidence looks like: Reconcile source, parsed and searchable IDs.* **Self-score: 2/3**

**P97. Latency doubled, but traffic did not. What changed?**

Likely causes: longer prompts (more passages), throttling, provider changes or cache misses. The client usage counters (calls, cache hits, throttle wait) show which.

*Strong evidence looks like: Prompt length, cache, provider, database or retries.* **Self-score: 2/3**

**P98. Your main API key is exposed. What are your steps?**

Revoke the key at Groq, create a new one, update .env, check the provider's usage for misuse, and search the project and logs for copies. The key is read from a local .env file and never printed or placed in code.

*Strong evidence looks like: Revoke, replace, inspect use and prevent repeat.* **Self-score: 3/3**

**P99. A guardrail service fails. Should requests continue?**

Guardrails here are code checks (quote and rule id). If they fail the flag is dropped to needs review (fail closed for violations).

*Strong evidence looks like: Risk-based fail-open or fail-closed rule.* **Self-score: 2/3**

**P100. You must launch tomorrow with one known defect. How do you decide?**

I would release only if the defect is a false alarm (not a missed breach), a reviewer sees every flag, a rollback exists, and the known limit is stated in the report.

*Strong evidence looks like: Harm, frequency, control, owner and rollback.* **Self-score: 2/3**


## 6. Impact, ownership and defence

### Measured impact

**I1. What changed because of this project?**

Measured changes are technical, not business: speaker error fell from 15.8 percent to 2.25 percent; rules reaching the judge rose from 52 to 100 percent; rulebook grew from 14 to 27 rules and from one regulator to three. No business outcome has changed because nothing is deployed.

*Strong evidence looks like: Before and after on a defined outcome.* **Self-score: 2/3**

**I2. How did you calculate the percentage improvement?**

Diarisation: (15.8 - 2.25) / 15.8 = 86 percent relative reduction (held-out DER telephony, 12 calls). Retrieval: share of 23 claim-mapped rules whose own passage was among the returned chunks, 12 of 23 versus 23 of 23. Both measured on the same fixed sets.

*Strong evidence looks like: Numerator, denominator, period and formula.* **Self-score: 3/3**

**I3. Is that relative or absolute improvement?**

Relative for DER (86 percent), absolute for DER (13.5 percentage points); retrieval was 48 percentage points (relative 92 percent). I state both in the baseline file.

*Strong evidence looks like: States both clearly.* **Self-score: 3/3**

**I4. How do you know the project caused the change?**

Each gain compares before and after on the same data with one change at a time (diarizer, follow-up retrieval). Causality inside that benchmark is fair; there is no causal claim about business outcomes.

*Strong evidence looks like: Comparison group or honest association.* **Self-score: 2/3**

**I5. What else changed during the same period?**

For retrieval the rulebook also grew from 14 to 26 rules in the same period, so the 52 percent and 100 percent figures use the 26-rule set for both. The earlier 43 percent paragraph hit used a different test, so it is not comparable.

*Strong evidence looks like: Season, staffing, policy or lead mix.* **Self-score: 2/3**

**I6. Who checked the impact figure?**

Nobody independent checked the figures.

*Strong evidence looks like: Finance, client or independent owner.* **Self-score: 0/3**

**I7. Did the benefit last?**

No follow-up beyond one session.

*Strong evidence looks like: Follow-up beyond launch.* **Self-score: 0/3**

**I8. Which group gained the most, and which gained nothing?**

Retrieval: coverage queries gained least (already 1.00); claim queries gained most. Compliance: Hinglish calls did better than English (F1 0.93 versus 0.75). Adding regulators changed overall F1 from 0.93 to 0.84 (a negative effect).

*Strong evidence looks like: Segment results, including a null effect.* **Self-score: 3/3**

**I9. What negative effect did you find?**

Adding 12 new TRAI and DPDP rules lowered precision from 0.87 to 0.72 and F1 from 0.93 to 0.84, because the labels do not cover those rules and the judge flags more.

*Strong evidence looks like: Real side effect and response.* **Self-score: 3/3**

**I10. What is the most honest one-line impact claim?**

A CPU-only, free-tool prototype that turns a call (audio or transcript) into a verdict citing RBI, TRAI and DPDP clauses, with recall 1.00 and precision 0.72 on 19 synthetic dev calls; no real calls, no test-split result.

*Strong evidence looks like: Correct scope with no inflation.* **Self-score: 3/3**

### Personal contribution

**I11. What exactly did you do?**

I shaped the plan and built the pipeline: requirements and rulebook (27 rules with verified quotes), speech and diarisation, retrieval follow-up, the LangGraph agent with human review, the web page and the API, evaluation scripts and documentation. The project owner set the goals, supplied the dataset, chose the use case and reviewed outputs.

*Strong evidence looks like: Specific decisions and deliverables.* **Self-score: 3/3**

**I12. Which parts did others do?**

Sibling RAG project (hybrid search service) was reused; the dataset was supplied by the project owner; the later UI redesign was produced by a separate session and I fixed its layout bugs. Pretrained models are third-party (Whisper, ECAPA, gpt-oss).

*Strong evidence looks like: Clear credit without prompting.* **Self-score: 2/3**

**I13. Which decision was yours alone?**

Decisions I made on my own: replace pyannote with ECAPA plus clustering, keep the lexical reranker, add rule-specific follow-up retrieval, keep the test split unrun, and the Provisional verdict label.

*Strong evidence looks like: Options, authority and consequence.* **Self-score: 2/3**

**I14. Show me something you built.**

The diarizer: 1.0 s windows with 0.25 s hop, ECAPA 192-dimension embeddings, Ward clustering into two speakers, median smoothing over 5 windows, word-level alignment, then an LLM chooses which speaker is the agent. I can explain each step and its failure at turn boundaries.

*Strong evidence looks like: Explains code, query, prompt or diagram in depth.* **Self-score: 3/3**

**I15. What would not exist without you?**

The rulebook with verified quotes, the evaluation harnesses, and the metadata checks. Bounded: much was produced with AI assistance under my direction.

*Strong evidence looks like: Plausible and bounded contribution.* **Self-score: 1/3**

**I16. How much time did you spend on each phase?**

No time log. Rough distribution from the project history: regulation reading and rulebook work and evaluation took more time than model code.

*Strong evidence looks like: Realistic effort, often heavy on data and integration.* **Self-score: 1/3**

**I17. Which task did you underestimate?**

Underestimated: regulation research (finding originals, correcting dates) and CPU speech runs. A better estimate method would add time per document and per 15-call batch.

*Strong evidence looks like: Specific cause and better estimate method.* **Self-score: 3/3**

**I18. Where did you use AI tools to build the project?**

I used AI coding assistance for drafting code and documents. Verification: automated tests, reading outputs, checking each rule quote against the original text, and rerunning evaluations. I am responsible for all code and results.

*Strong evidence looks like: Open use, verification and responsibility.* **Self-score: 3/3**

**I19. What did you know least about at the start?**

Least known at the start: Indian telecom regulation (TRAI series) and speaker diarisation. Applied by reading the originals and measuring DER and WER.

*Strong evidence looks like: Focused learning and applied result.* **Self-score: 3/3**

**I20. What would your teammate say you did well and badly?**

I have no teammate. A reviewer would likely praise measurement discipline and honest limits, and criticise lack of real data and persistence.

*Strong evidence looks like: Balanced, concrete observations.* **Self-score: 1/3**

### Technical depth

**I21. Explain the core method without technical words.**

It listens to the call, works out who spoke, finds the claims the salesperson made, looks up the exact rule that applies, decides if the claim breaks it, and gives the unsure ones to a person.

*Strong evidence looks like: Accurate simple example.* **Self-score: 3/3**

**I22. Now explain it to a senior engineer.**

Whisper gives timestamps; ECAPA window embeddings are clustered agglomeratively (Ward) into two speakers and mapped onto words; an LLM labels roles; regexes mask PII; claims are extracted, retrieved against 27 rules by hybrid search plus per-rule follow-ups; a judge returns verdict, severity and confidence; deterministic checks handle hours and numbering; risk is a capped weighted sum; LangGraph pauses for review.

*Strong evidence looks like: Mechanism, limits and edge cases.* **Self-score: 3/3**

**I23. What does the framework do for you behind the scenes?**

LangGraph compiles a state graph with nodes, a checkpointer and an interrupt that stores state and resumes with a command. The LLM client is a plain HTTP POST to Groq's OpenAI-compatible endpoint with throttling, cache and retries. I know the loop but did not read LangGraph's internals.

*Strong evidence looks like: Can describe the underlying loop or calls.* **Self-score: 2/3**

**I24. Which formula or algorithm matters most here?**

The DER formula: missed speech plus false alarm plus speaker confusion, divided by reference speech time, with a 0.25 s collar and the best mapping of speakers. WER: substitutions plus deletions plus insertions over reference words. Both fail on overlapped speech and on text normalisation choices.

*Strong evidence looks like: Meaning, inputs and failure conditions.* **Self-score: 3/3**

**I25. Which default setting did you change, and why?**

Changed from defaults: diarizer windows and smoothing (tuned on four calls), temperature 0, 8000-token throttle, retrieval follow-up count. Effects measured on speech set and retrieval set.

*Strong evidence looks like: Tested reason and effect.* **Self-score: 2/3**

**I26. Which part do you still not fully understand?**

I do not fully understand LangGraph's checkpoint internals and ECAPA's behaviour on short turns; I would study the source and test on short segments.

*Strong evidence looks like: Honest boundary and learning step.* **Self-score: 3/3**

**I27. What would break if I removed this step?**

Removing the rule-specific follow-up drops rules reaching the judge from 100 percent to 52 percent. Removing the PII mask would send raw numbers to the LLM provider. Removing human review would leave high-severity flags unconfirmed.

*Strong evidence looks like: Correct dependency and measured value.* **Self-score: 3/3**

**I28. Can you solve a small version by hand?**

Yes for WER: reference "pay five thousand" and hypothesis "pay five" is one deletion in three words, 33 percent. DER by hand for a short sample is possible but slower.

*Strong evidence looks like: Works through a clear example.* **Self-score: 2/3**

**I29. Which claim about your method is often overstated?**

Often overstated: "agentic" for a fixed workflow, "AI compliance" for an unvalidated judge, and high F1 on synthetic data. I label mine as a workflow with a human gate.

*Strong evidence looks like: Knows evidence and limits.* **Self-score: 3/3**

**I30. Which paper, document or code influenced you most?**

Influences: the base RAG project (hybrid retrieval), the TRAI and RBI texts themselves, SpeechBrain ECAPA recipes, and the LangGraph interrupt pattern. I adapted them with per-rule retrieval and metadata checks.

*Strong evidence looks like: Actual idea used and adaptation made.* **Self-score: 2/3**

### Failure and learning

**I31. What was the biggest failure in the project?**

Biggest failure: precision fell after adding regulators (0.87 to 0.72) and I did not yet fix it. Also, a retrieval design that silently missed half the rules until I measured it.

*Strong evidence looks like: Impact, own role and lasting prevention.* **Self-score: 3/3**

**I32. Which early decision was wrong?**

Early decision wrong: relying on a single retrieval query per claim. Evidence: only 52 percent of rules were found. Cost of change: one new function and one new test.

*Strong evidence looks like: Evidence that changed it and cost of change.* **Self-score: 3/3**

**I33. What did you try that did not work?**

Did not work: MFCC diarizer (DER 15.8 percent), bge-small embeddings (no gain), MiniLM reranker (worse), bge-reranker-base (too slow), keyword-only judging (F1 0.24).

*Strong evidence looks like: More than one real experiment.* **Self-score: 3/3**

**I34. When did you nearly stop the project?**

Never close to stopping; the time risk was the CPU-only constraint on neural retrieval.

*Strong evidence looks like: A true risk and decision rule.* **Self-score: 1/3**

**I35. What warning sign did you miss?**

A warning sign I missed: the 26-rule results used a dev set whose labels knew nothing of TRAI or DPDP, so the drop in precision was predictable. New check: label new rules before comparing.

*Strong evidence looks like: Specific signal and new check.* **Self-score: 3/3**

**I36. What feedback was hardest to accept?**

Feedback that the UI was confusing led to a full redesign into an input-to-output flow; later I had to fix layout issues in the redesigned page.

*Strong evidence looks like: Listened, tested and acted.* **Self-score: 2/3**

**I37. Which problem took the longest to debug?**

Longest debug: layout where a hidden drawer covered a third of the page, caused by a missing hidden-attribute rule; found by taking screenshots and measuring the page.

*Strong evidence looks like: Hypotheses, observations and root cause.* **Self-score: 2/3**

**I38. What would you repeat in the next project?**

Repeat: fixed dev and test split, measuring every change, and verifying quotes against originals.

*Strong evidence looks like: A practice with demonstrated value.* **Self-score: 3/3**

**I39. What would you never do again?**

Never again: evaluate a changed rulebook against labels written for the old one without noting it, and start features before persistence.

*Strong evidence looks like: Clear lesson without blame.* **Self-score: 3/3**

**I40. How has your thinking changed since the first version?**

Early view: build a clever agent. Now: deterministic checks and measured retrieval carry the reliability; the LLM is one judged component.

*Strong evidence looks like: Before and after view linked to evidence.* **Self-score: 3/3**

### Teamwork and leadership

**I41. How was the team organised?**

One owner and an AI coding assistant; no team.

*Strong evidence looks like: Roles, decision rights and handoffs.* **Self-score: 1/3**

**I42. Describe a disagreement about the design.**

No design disagreement with a person. With the user the closest was pyannote versus embeddings plus clustering; the user preferred the latter and measurement confirmed it.

*Strong evidence looks like: Fair view of both sides and evidence.* **Self-score: 1/3**

**I43. How did you work with domain experts?**

No domain expert was involved; I read the regulations myself.

*Strong evidence looks like: Efficient examples, decisions and credit.* **Self-score: 1/3**

**I44. How did you keep stakeholders informed?**

Progress was reported in chat with a project log and baseline file listing what works and what does not.

*Strong evidence looks like: Useful cadence, risks and decisions.* **Self-score: 2/3**

**I45. How did you give bad news?**

I told the user when numbers fell (F1 0.93 to 0.84), that the pasted analysis had errors, and that metadata rules could not flag a call without inputs.

*Strong evidence looks like: Early, clear, with impact and options.* **Self-score: 3/3**

**I46. How did you help another person grow?**

No one mentored.

*Strong evidence looks like: Observable independence or skill.* **Self-score: 0/3**

**I47. How did you handle someone who missed a commitment?**

No teammates.

*Strong evidence looks like: Direct, respectful and process-aware.* **Self-score: 0/3**

**I48. Which decision did you delegate?**

Nothing delegated to people.

*Strong evidence looks like: Clear boundary and support.* **Self-score: 0/3**

**I49. How did you handle pressure to release too early?**

No release pressure; I kept the test split unrun, and the verdict labelled Provisional.

*Strong evidence looks like: Risk evidence and safer option.* **Self-score: 2/3**

**I50. What did you do when nobody owned a problem?**

When nobody owned the rules for new regulators, I added them with verified quotes and noted them as not human validated.

*Strong evidence looks like: Coordinated without taking undue authority.* **Self-score: 2/3**

### Challenge the claim

**I51. Why should I believe this was used by real people?**

No real people used it beyond the owner. I cannot claim real usage.

*Strong evidence looks like: Usage, support or traceable client evidence.* **Self-score: 0/3**

**I52. Your result looks too good. What could be wrong?**

Possible causes of looking too good: synthetic scripted calls with obvious violations, labels from the same source, small sample (19), tuning on dev, recall 1.00 maybe by over-flagging. Precision of 0.72 and macro-F1 of 0.41 show the weakness.

*Strong evidence looks like: Leakage, selection, metric or sample issue.* **Self-score: 3/3**

**I53. Is this only a wrapper around an LLM API?**

It is partly an LLM wrapper, but the value is in verified rulebook, retrieval design, deterministic checks, speech pipeline, human gate and evaluation. The judge itself is an off-the-shelf model.

*Strong evidence looks like: Honest value in data, workflow, controls and evaluation.* **Self-score: 2/3**

**I54. A tutorial can build this in a day. What did you add?**

Added over a tutorial: real regulations read and corrected, speaker diarisation with measured DER, metadata checks and honest skipped-check reporting, measured retrieval experiments, a split dev and test design, and 46 tests.

*Strong evidence looks like: Messy cases, integration, tests and operation.* **Self-score: 3/3**

**I55. Your sample is small. Why should the result hold?**

Small sample means the numbers are indicative only. The result should hold in direction (recall high, precision moderate) but not in value. Next validation: 100-plus labelled calls and the test split.

*Strong evidence looks like: Uncertainty, scope and next validation.* **Self-score: 3/3**

**I56. What did you exclude from the reported result?**

Excluded: collections and inbound calls from the compliance evaluation (scope outbound sales), Hinglish audio, and the test split. Failed experiments are reported.

*Strong evidence looks like: Missing, failed or inconvenient cases disclosed.* **Self-score: 3/3**

**I57. Which number are you least sure about?**

Least sure: precision of 0.72 (n=19) and the 100 percent retrieval figure, which depends on how the follow-up and test are defined (rule-specific query shares the rule's wording).

*Strong evidence looks like: Estimate range and verification method.* **Self-score: 3/3**

**I58. Would the project still look good with a stronger baseline?**

With a stronger baseline (a good keyword and regex pack tuned on dev) the gain over keywords would probably shrink from 0.24 versus 0.84; not tested.

*Strong evidence looks like: Tests or accepts the possibility.* **Self-score: 2/3**

**I59. What would a sceptical reviewer attack first?**

They would attack: synthetic data, no real users, unrun test split, precision, single-user design and no security.

*Strong evidence looks like: Material weakness and fair answer.* **Self-score: 3/3**

**I60. What evidence would change your conclusion?**

Evidence that would change my conclusion: test-split precision below 0.6 or recall below 0.9, or poor results on real or noisy calls.

*Strong evidence looks like: A falsifiable result and action.* **Self-score: 3/3**

### Communication

**I61. Present the project in two minutes.**

Compliance teams cannot listen to every sales call, so breaches go unseen. I built a prototype that turns audio or a transcript into a verdict citing the exact RBI, TRAI or DPDP clause, flags the doubtful items for a person, and says what it could not check. On 19 synthetic dev calls it caught every violation but 28 percent of flags were false. It needs real calls and persistence before any pilot.

*Strong evidence looks like: Problem, role, solution, result and limit in order.* **Self-score: 3/3**

**I62. Now present it in 20 seconds.**

A CPU-only tool that checks sales calls against Indian regulations, citing the exact rule and sending doubtful cases to a human.

*Strong evidence looks like: One clear outcome without jargon.* **Self-score: 3/3**

**I63. Explain the main risk to a non-technical leader.**

The main risk: it may wrongly clear or wrongly accuse. We reduce that with a human review of serious flags, exact rule quotes, and a visible list of what was not checked.

*Strong evidence looks like: Plain consequence, likelihood and control.* **Self-score: 3/3**

**I64. Draw the most important diagram.**

The pipeline flow: audio, ASR, diarisation, roles, masking, claims, rules plus retrieval, judge, risk, human review, report.

*Strong evidence looks like: Correct flow and only useful detail.* **Self-score: 2/3**

**I65. Which single chart proves your case?**

The retrieval chart: 52 percent of needed rules reached the judge with one query, 100 percent with the follow-up. The diarisation drop from 15.8 to 2.25 percent is a second.

*Strong evidence looks like: Suitable comparison, labels and uncertainty.* **Self-score: 2/3**

**I66. What question do stakeholders ask most often?**

Not applicable; there are no stakeholders asking questions. I expect: why not just keywords and how many false flags.

*Strong evidence looks like: Knows the concern and answers directly.* **Self-score: 1/3**

**I67. How do you explain a wrong answer to a customer?**

Own it, show the exact quote that caused the flag, correct the finding, and offer a route to a human review.

*Strong evidence looks like: Ownership, correction and recourse.* **Self-score: 2/3**

**I68. Which technical term confused people, and how did you replace it?**

The word agentic and the acronym DER confused readers. I replaced them with workflow with a human review step and speaker error rate.

*Strong evidence looks like: Accurate everyday wording.* **Self-score: 2/3**

**I69. What did you leave out of this presentation?**

Left out in a short talk: speech tuning details, the dataset construction, the UI redesign.

*Strong evidence looks like: Relevant omission chosen for time.* **Self-score: 2/3**

**I70. Summarise your weakest point fairly.**

Weakest point: precision 0.72 on synthetic data and no unseen test, so the system is not proven for real calls.

*Strong evidence looks like: Clear and neither hidden nor exaggerated.* **Self-score: 3/3**

### Judgement under change

**I71. You have one week left. What do you finish?**

Finish: label TRAI and DPDP cases, tune the judge on dev for precision, run the test split once, write up results; persistence next.

*Strong evidence looks like: Core value and critical control first.* **Self-score: 3/3**

**I72. You lose access to your main data source. What now?**

If the regulation sources vanished, the rulebook and corpus texts are saved locally, so the system still works. For call data, I would revert to synthetic data.

*Strong evidence looks like: Impact, legal alternative and reduced scope.* **Self-score: 2/3**

**I73. The client wants 100% accuracy. How do you respond?**

Explain that 100 percent accuracy is not achievable; define error costs, add a human review for uncertain cases, and set measurable targets (recall at least 0.95, precision at least 0.8).

*Strong evidence looks like: Error costs, abstention and measurable target.* **Self-score: 3/3**

**I74. A manager asks you to hide a known limit. What do you do?**

I would refuse to hide it, escalate if needed, and offer wording such as "validated on synthetic calls only".

*Strong evidence looks like: Refuses deception, escalates and offers wording.* **Self-score: 3/3**

**I75. A new model claims better results. Do you switch?**

Not automatically. Run the dev set and speech tests with the new model, compare cost and latency, keep the old one available for rollback.

*Strong evidence looks like: Own evaluation, migration cost and rollback.* **Self-score: 3/3**

**I76. Users love it, but the business value is unclear. What next?**

Measure outcomes (time saved, breaches found) over a fixed period, then decide.

*Strong evidence looks like: Tests outcome value and sets a decision date.* **Self-score: 2/3**

**I77. The metric improves, but users dislike it. What next?**

Investigate the mismatch: review the flags users reject, and perhaps change the metric to include reviewer effort.

*Strong evidence looks like: Investigates mismatch and may revise the metric.* **Self-score: 2/3**

**I78. Your model performs worse than current rules. What do you recommend?**

My baseline is the keyword rules; the LLM beat them (0.84 versus 0.24). If it did not, I would run one bounded test combining both and otherwise stop.

*Strong evidence looks like: Stop, combine or run one bounded test.* **Self-score: 3/3**

**I79. Legal approval will take two months. How do you use the time?**

Use the two months to label data, write tests, and prepare security and privacy documents without processing real customer calls.

*Strong evidence looks like: Safe preparation without bypassing approval.* **Self-score: 3/3**

**I80. You can fix speed or accuracy, not both. Which one?**

Accuracy, because a missed breach is more harmful than latency; the work is offline review, not live.

*Strong evidence looks like: Decides from user harm and task needs.* **Self-score: 3/3**

### Generalisation and next steps

**I81. Where else could this solution work?**

Telecom, insurance and fintech call compliance, and any domain with checklists and regulations, but each needs its own rulebook and tests.

*Strong evidence looks like: Similar conditions, not every industry.* **Self-score: 2/3**

**I82. What must change before using it in banking or insurance?**

Needed for banking: real call data with lawful basis, expert-validated labels, language coverage (Hindi and others), security and privacy controls, an audit trail and legal sign-off of every rule.

*Strong evidence looks like: Data, controls, language, validation and rules.* **Self-score: 3/3**

**I83. Which part is reusable, and which is specific?**

Reusable: speech pipeline, retrieval service, evaluation harness, human gate. Specific: the rules, claim types and the metadata checks.

*Strong evidence looks like: Clear module and assumption boundary.* **Self-score: 3/3**

**I84. What is the next experiment with the highest value?**

Label 100 calls with an expert and re-run dev with TRAI and DPDP labels; hypothesis: precision rises above 0.8 without losing recall.

*Strong evidence looks like: Hypothesis, metric and expected decision.* **Self-score: 3/3**

**I85. What should not be automated next?**

Not to be automated: penalising agents or closing complaints without review.

*Strong evidence looks like: Harm, ambiguity or low value.* **Self-score: 3/3**

**I86. How would you hand this to another team?**

Hand over the README, project log, baseline file, tests and a walk-through. Persistence and security would have to be done first.

*Strong evidence looks like: Documentation, access, training and shared operation.* **Self-score: 2/3**

**I87. What could make this obsolete in two years?**

A model provider offering built-in call compliance, or a regulation change such as TRAI series rules changing again.

*Strong evidence looks like: Technology, process or rule change.* **Self-score: 2/3**

**I88. Would you publish any part of this work?**

Possibly the rulebook method and the evaluation results, but only after removing anything sensitive; rights over the dataset need to be confirmed.

*Strong evidence looks like: Rights, privacy, value and approval checked.* **Self-score: 1/3**

**I89. Which skill do you need to take it further?**

Production engineering (queues, persistence, observability) and real speech evaluation in Indian languages.

*Strong evidence looks like: Honest gap and practical plan.* **Self-score: 2/3**

**I90. What will the project look like in one year if it succeeds?**

A pilot with a compliance team reviewing real English calls, a persistent system, per-reviewer metrics, and a test-split result published.

*Strong evidence looks like: Concrete users, outcomes and operations.* **Self-score: 2/3**

### Final verdict

**I91. What are you most proud of, and why?**

The measurement discipline and the regulatory grounding: every rule quote is verified against the original text, and each claim of improvement has a result file.

*Strong evidence looks like: Difficult choice or user outcome, not tool count.* **Self-score: 3/3**

**I92. What are you least satisfied with?**

No real data, precision 0.72, in-memory state. It remains because it needs time, labels and users that a one-person prototype lacks.

*Strong evidence looks like: Specific weakness and reason it remains.* **Self-score: 3/3**

**I93. Is this a proof of concept, a pilot or production?**

Proof of concept. It has one user, synthetic data, and no controls for production.

*Strong evidence looks like: Label matches users, controls and support.* **Self-score: 3/3**

**I94. Score your project from 1 to 10. What stops it from being a 10?**

About 5 out of 10 as a proof of concept (7 for engineering hygiene and honesty, 3 for business evidence). Missing for a 10: real calls, expert labels, test results, persistence, security, and a user pilot.

*Strong evidence looks like: Reasoned score and material gaps.* **Self-score: 3/3**

**I95. What did you learn about the business?**

Compliance is mostly about proof: reviewers need the exact quote and the reason, and what the system could not check matters as much as what it flagged.

*Strong evidence looks like: Insight that changed a decision.* **Self-score: 3/3**

**I96. What did you learn about engineering?**

Measure each stage, change one thing at a time, keep a test set untouched, and prefer deterministic checks over the LLM where possible.

*Strong evidence looks like: Specific practice tested under pressure.* **Self-score: 3/3**

**I97. Which one decision had the largest effect?**

Replacing pyannote with ECAPA embeddings plus clustering: it made the speech stage work on CPU with 2.25 percent DER. Second: the retrieval follow-up (52 to 100 percent).

*Strong evidence looks like: Traceable cause and measured result.* **Self-score: 3/3**

**I98. What question did I not ask that I should have?**

Did not ask: how would you protect real customer audio sent to a third-party provider? The answer today is that it is not protected enough for real data.

*Strong evidence looks like: Reveals an important risk or strength.* **Self-score: 2/3**

**I99. Give me one reason not to approve this project.**

It has not been shown to work on real calls and its precision means one in four flags is wrong; remedy: a pilot with expert-labelled real calls before any decision.

*Strong evidence looks like: Serious reason, evidence and possible remedy.* **Self-score: 3/3**

**I100. Give me your final case for approval.**

Approve a bounded pilot: verified regulatory grounding, a working pipeline, honest metrics, near-zero cost. Remaining risk: synthetic data and one-user design. Request: 100 expert-labelled calls and two months to add persistence and test on real English calls.

*Strong evidence looks like: Value, proof, remaining risk and clear request.* **Self-score: 3/3**
