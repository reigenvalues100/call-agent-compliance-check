# Sales-Call Compliance Agent for Indian Banking (RBI, TRAI, DPDP)

**Type:** Personal end-to-end GenAI project · **Status:** working prototype, evaluated on synthetic data · **Cost:** runs on a CPU laptop with free tools only
**Code:** private GitHub repository `call-agent-compliance-check` (shareable on request)

## One-line summary

A speech-to-verdict system that checks bank and NBFC sales and collections calls against RBI, TRAI and DPDP rules, cites the exact clause and sentence behind every flag, and sends only uncertain cases to a human reviewer.

## CV bullets (pick 3 to 5)

- Built an end-to-end compliance agent in Python: audio → speech recognition → speaker separation → PII masking → claim extraction → retrieval over regulations → LLM judge → risk score → human review → report, with a FastAPI web app.
- Cut speaker-labelling error from **15.8% to 2.25%** (diarisation error rate, English telephony) by replacing a hand-built MFCC approach with ECAPA speaker embeddings and agglomerative clustering, CPU only; an LLM then identified agent vs customer correctly on 15 of 15 calls. Word error rate 4.5% on 8 kHz telephony audio.
- Designed a regulation-grounded rulebook of **27 rules across RBI, TRAI and DPDP**, each with a verbatim source quote verified automatically against the original document text; found and corrected errors in a supplied analysis (a withdrawn circular, wrong dates, a misdated amendment) by reading the originals.
- Raised the share of required rules reaching the LLM judge from **52% to 100%** with a rule-specific follow-up retrieval step on top of hybrid search (BM25 + embeddings + rank fusion + reranking); benchmarked three neural embedding and reranker options and rejected them on speed and accuracy.
- Achieved **recall 1.00 / precision 0.72 (F1 0.84)** on a 19-call held-out dev set, against **F1 0.24** for a keyword baseline; kept a separate test split untouched for a final one-time run.
- Added deterministic checks for rules that need call metadata (calling hours, 140/1600 number series) and a visible "checks that could not run" notice so missing data never reads as a pass.
- Wrote **46 automated tests**, an evaluation harness (WER, CER, DER, precision/recall/F1, retrieval hit rates), a baseline-performance log, and a project log of every experiment, including the failed ones.

## Problem and approach

| | |
|---|---|
| **Problem** | Compliance teams can review only a small sample of calls by hand, so breaches (missing disclosures, mis-selling, calls outside permitted hours, wrong calling series) surface late. |
| **Approach** | Check every call automatically; show the rule, quote and turn behind each flag; keep a person in the loop for high-severity or low-confidence findings; report what could not be checked. |
| **Scope** | Banks and NBFCs; outbound sales first, collections partly; English first (Hinglish transcripts scored, Hinglish audio untested). |

## Pipeline

```
Audio / transcript
  → ASR (Whisper large-v3-turbo via Groq, word timestamps)
  → Speaker separation (SpeechBrain ECAPA embeddings + Ward clustering)
  → Agent/customer role assignment (LLM)
  → PII masking (PAN, Aadhaar, phone, card, OTP, account, email)
  → Claim extraction
  → Retrieval: hybrid search over 14 regulation documents (906 chunks) + per-rule follow-up
  → Judge (LLM, rule-restricted, quote-verified) + deterministic metadata checks
  → Risk score (0-100) → Human review (LangGraph interrupt) → Report
```

## Tech stack

Python · FastAPI · LangGraph · Groq API (Whisper, gpt-oss models) · SpeechBrain / PyTorch (CPU) · scikit-learn (clustering) · SQLite · BM25 + dense retrieval with rank fusion and reranking · Pydantic · pytest · HTML/CSS/JS front end

## Results at a glance

| Stage | Measure | Result | Sample |
|---|---|---|---|
| Speech to text | Word error rate | 4.5% telephony, 3.0% clean | 15 + 15 English calls |
| Speaker separation | Diarisation error rate | 2.25% (from 15.8%) | 15 English telephony calls |
| Agent vs customer | Role accuracy | 15/15 telephony, 14/15 clean | 15 + 15 calls |
| Retrieval | Rule's own quote in top 3 | 100% (exact quote), 96% (paraphrase) | 26 rules |
| Retrieval | Rules reaching the judge | 52% → 100% | 23 claim-mapped rules |
| Compliance verdict | Review-queue F1 | 0.84 (P 0.72, R 1.00); keyword baseline 0.24 | 19 dev calls |
| Quality | Automated tests | 46 passing | n/a |

## Key engineering decisions

- **Replaced pyannote with embeddings + clustering** because there was no GPU; measured a large error reduction and kept an LLM for role assignment.
- **Rules as data, not code:** a JSON rulebook with effective dates, applicability by entity and call type, severity, and a verified quote, so new regulations can be added without touching Python.
- **Guards around the LLM:** it may cite only rules that apply on the call date, a violation needs a verbatim quote, outputs are schema-validated, and low confidence goes to a person.
- **Measured before keeping:** neural embeddings and rerankers (bge-small, MiniLM, bge-reranker-base) gave no gain or were too slow on CPU, so the simpler lexical reranker stayed.
- **Honest evaluation:** dev/test split fixed up front, test split never run, results labelled as synthetic-data results.
- **Free-tier engineering:** token throttle, disk cache and backoff to live within an 8,000 tokens-per-minute limit.

## Limits (state these plainly)

- All calls are synthetic and labels are author-made, not expert-verified; real-world accuracy will be lower.
- Compliance numbers come from 19 dev calls; the held-out test split has not been run.
- Precision is 0.72, so about one in four flags is a false alarm; a human reviews every serious flag.
- Single-user prototype: job and review state is in memory, there is no login, and audio is sent to an external speech API.
- Hinglish audio, noisy real recordings and more than two speakers are untested.

## Possible next steps (shows direction)

Expert-labelled real calls, precision tuning of the judge, persistent job store and queue, authentication and audit log, cost and latency tracking per call, Hinglish speech evaluation.

## 30-second spoken version

"I built a system that listens to bank sales calls and checks them against RBI, telecom and data-protection rules. It separates the two speakers, finds what the salesperson claimed, looks up the exact rule, decides if it was broken, and shows the sentence and the clause. Uncertain cases go to a human. On my test calls it caught every violation but about a quarter of its flags were false alarms, so I know where to improve next. It runs on a laptop with free tools."
