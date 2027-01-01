# Baseline performance log

One place for **how well each pipeline stage works today**. Update the "Latest" column whenever a stage changes, and
add a row to the history table at the bottom. Raw outputs live in `evaluation/results/`.

**Read these numbers with care:** the audio is synthetic text-to-speech and the compliance labels are synthetic and
not human-verified, so real-world accuracy will be lower. Samples are small (tens of calls): differences of a few
points are noise. Measured 2026-12-23 unless stated.

## 1. Summary

| # | Stage | Main metric | Latest | n | Status |
|---|-------|-------------|--------|---|--------|
| 1 | Speech to text (Groq `whisper-large-v3-turbo`) | WER, telephony | **4.5%** (held-out 5.1%) | 15 English | OK |
| 1 | Speech to text | WER, clean 16 kHz | **3.0%** (held-out 3.4%) | 15 English | OK |
| 2 | Speaker detection (ECAPA + agglomerative) | DER, telephony | **2.25%** | 15 English | OK |
| 2 | Speaker detection | DER, clean | **2.7%** (held-out 2.5%) | 15 English | OK |
| 3 | Agent vs customer (LLM `gpt-oss-20b`) | role accuracy | telephony **100%** (15/15); clean **93%** (14/15) | 15 + 15 | OK, one miss |
| 4 | Regulation retrieval (RAG, hybrid + lexical rerank) | rules whose passage reaches the judge | **100%** with the per-rule follow-up (52% with one query); exact quote in top-3: 96-100% | 26 rules | OK |
| 5 | Compliance verdict, keyword rules only | review-queue F1 | 0.24 | 19 dev | Weak (English-only keywords) |
| 5 | Compliance verdict, Groq AI, RBI-only rulebook (14 rules) | review-queue F1 | **0.93** (P 0.87, R 1.00) | 19 dev | Superseded by next row |
| 5 | Compliance verdict, Groq AI, RBI + TRAI + DPDP rulebook (26 rules) | review-queue F1 | **0.84** (P 0.72, R 1.00); turn recall 0.79 | 19 dev | Current. More flags, more false alarms |
| 5 | Compliance verdict, 3-class | macro-F1 | **0.41** | 19 dev | **Weak**: cannot tell "unclear" from "compliant" |
| 6 | Whole pipeline (audio in, verdict out) | smoke test, 1 upload | works, ~60-100 s per call on CPU | 1 | Not yet scored end to end |

Test split (`--split test`) has **not** been run: it is reserved for the final number.

## 2. Speech

Setup: Groq Whisper (word timestamps, English), diarizer = SpeechBrain ECAPA-TDNN 192-d embeddings, 1.0 s windows /
0.25 s hop, Ward agglomerative clustering into 2 speakers, median smoothing 5. DER uses a 0.25 s collar.
Diarizer settings were tuned on CALL_00001, 03, 05, 08 (so "held-out" excludes those).

| Audio | Calls | WER | CER | DER | Agent identified |
|-------|-------|-----|-----|-----|------------------|
| Telephony (8 kHz codecs), all | 15 | 4.5% | 2.2% | 2.25% | 15/15 |
| Telephony, held-out | 12 | 5.1% | 2.55% | 2.25% | 12/12 |
| Clean 16 kHz, all | 15 | 3.0% | 1.05% | 2.7% | 14/15 |
| Clean 16 kHz, held-out | 12 | 3.4% | 1.2% | 2.5% | 11/12 |

Telephony by codec (means): mp3 32k 3 calls WER 8.3% DER 2.1% · mp3 48k 3 calls 2.7% / 2.5% · A-law 2 calls 2.7% / 1.1% ·
mu-law 3 calls 4.8% / 1.6% · Opus 20k 4 calls 3.7% / 3.2%.

Earlier MFCC+pitch diarizer (kept as fallback): held-out DER 15.8% on telephony.

Cost: ECAPA embeddings run on CPU, about 40-100 s per call (one call took 290 s while the model loaded). ASR results are cached.
Known issue: word-level speaker assignment can split a sentence at a turn boundary (seen on an uploaded CALL_00004 test: a
phrase started by the customer ended up in the agent turn). Not yet measured as a metric.
Untested: Hindi / Hinglish audio, noisy real recordings, more than 2 speakers, overlapping speech scoring by category.
Files: `speech_english_telephony_ecapa_llmroles.json`, `speech_english_clean_ecapa_llmroles.json`.

## 3. Regulation retrieval (RAG)

Corpus (2026-12-24): 14 documents, 906 chunks (7 RBI, 5 TRAI, DPDP Act and Rules). Default stack: hashing embeddings + lexical reranker.
Test: for each of the 27 rules, does a returned chunk contain the rule's own source quote (the judge's own test)? Three query styles, then the
judge's real procedure. `python -m evaluation.run_rag_eval [--rag-url ...] [--tag ...]`

| Query style | n | hit@1 | hit@3 | hit@5 | Found anywhere | What it tells you |
|-------------|---|-------|-------|-------|----------------|-------------------|
| coverage (rule's exact quote) | 26 | 0.92 | 1.00 | 1.00 | 1.00 | every rule's passage is in the index |
| requirement (rule's sentence) | 26 | 0.77 | 0.96 | 0.96 | 0.96 | paraphrase search works; one TRAI rule slips out of the top 3 |
| claim hint (one broad query per claim) | 23 | 0.39 | 0.48 | 0.52 | 0.52 | the old judge behaviour: a category such as consent_absent maps to 8+ rules, so one top-k query cannot return them all |
| **pipeline** (broad query, then a rule-specific follow-up) | 23 | 0.39 | 0.48 | 0.52 | **1.00** | what the judge now does (`retrieve_for_rules`): every claim-mapped rule's passage reaches the judge |

(26 rules measured before `TRAI_TCCCPR_CLI_140` was added; 4 metadata-only rules have no claim category and are excluded from the last two rows.)

Neural alternatives tried on a copy of the index, same 26 rules (CPU only):

| Variant | coverage hit@3 | requirement hit@3 | Query latency | Verdict |
|---------|----------------|-------------------|---------------|---------|
| hashing + lexical rerank (current) | 1.00 | 0.96 | < 0.1 s | keep |
| bge-small-en-v1.5 embeddings + lexical rerank | 1.00 | 0.96 | ~1 s | identical results: with 40 candidates the lexical reranker decides the final order, so better embeddings change nothing |
| bge-small + MiniLM cross-encoder (ms-marco) | 0.96 | 0.89 | ~16 s | worse: a web-search reranker, not tuned for regulation text |
| bge-small + bge-reranker-base cross-encoder | not scored | not scored | ~100-120 s | too slow on this CPU to run 70+ queries or serve a call |

Files: `rag_retrieval_hashing_lexical_with_pipeline.json` (current), `rag_retrieval_hashing_lexical.json`, `rag_retrieval_bge_small_hybrid.json`, `rag_retrieval_bge_small_minilm_rerank.json`.
Next: a GPU (or hosted) reranker, or fine-tuning a small reranker on the rulebook quotes; the rule-specific follow-up query already removes the practical gap.

## 4. Compliance agent (text)

Dataset: `transcripts/dataset_100.jsonl`, outbound-sales calls (55), judged as of 2027-01-15. Dev = every 3rd call
(19 calls); tuning happens on dev only.

| Engine | Split | Precision | Recall | F1 | Turn recall | Notes |
|--------|-------|-----------|--------|----|-------------|-------|
| Keyword rules | all 55 | 0.54 | 0.21 | 0.30 | 0.10 | English F1 0.40, Hinglish 0.23 |
| Keyword rules | dev 19 | 0.50 | 0.15 | 0.24 | 0.11 | |
| Groq `gpt-oss-120b`, 14 RBI rules | dev 19 | 0.87 | 1.00 | **0.93** | 0.68 | review-queue view (NON_COMPLIANT or INSUFFICIENT_EVIDENCE) |
| Groq `gpt-oss-120b`, 26 rules (RBI + TRAI + DPDP) | dev 19 | 0.72 | 1.00 | **0.84** | 0.79 | 13 TP, 5 FP, 0 FN, 1 TN; run 2026-12-24 |

3-class view for the Groq run on dev: accuracy 0.68, **macro-F1 0.41**, strict NON_COMPLIANT P/R/F1 0.86 / 0.92 / 0.89,
INSUFFICIENT_EVIDENCE 0 of 4 correct, COMPLIANT 1 of 2. So the agent finds problems well but over-flags.
Why the drop after adding TRAI and DPDP: the extra in-force rules (TRAI promotional-call consent and DND) give the analyzer more to
flag on borderline calls (false positives 2 -> 5) while catching more annotated turns (0.68 -> 0.79). The dataset labels were written against
RBI conduct only and know nothing about TRAI or DPDP, so some of the new "false positives" may be correct. Not tuned yet (dev only).
Cost per dev run: 19 calls, about 28k prompt + 7k completion tokens with the larger rulebook, ~10 min (Groq free tier 8000 tokens/min).
Keyword-rules-only is unchanged by the new rules (F1 0.24): they add citations, not new keywords.
Hand-written single example (`call_001`): rules-only F1 0.97 (one call, overfit, not a benchmark).
Files: `dev_rules.txt`, `dev_llm_gptoss120b.txt` (14 rules), `dev_llm_with_trai_dpdp.txt`, `dev_rules_with_trai_dpdp.txt` (26 rules), `baseline_rules_only_outbound_sales.txt`.

Known gaps affecting these numbers: OTP requests have no matching RBI rule (the agent must not cite 85N(9)); risk score does
not yet discount rules that are not in force; NBFC rule coverage is thin; the test split is unseen.

## 5. Software quality

46 automated tests pass (`python -m pytest -q`, about 25 s, no network or GPU). They cover metrics (WER/CER/DER), the
rulebook (every quote verified verbatim against the RBI text), the LangGraph pause/resume, the API routes and the front-end script.

## 6. How to reproduce

```powershell
cd C:\Users\droxr\OneDrive\Desktop\RBI_Rag_bot\call_agent_compliance_check
$env:PYTHONPATH = "src;."
..\.venv\Scripts\python -m cac.api                       # UI: http://127.0.0.1:8080 -> Benchmarks tab runs sections 2 and 4
..\.venv\Scripts\python -m evaluation.run_rag_eval       # section 3 (needs the RAG service, which the UI server starts)
..\.venv\Scripts\python -m evaluation.run_dataset_eval --split dev --llm    # section 4
..\.venv\Scripts\python -m pytest -q                     # section 5
```

## 7. History

| Date | Change | Effect |
|------|--------|--------|
| 2026-12 | Groq Whisper + MFCC diarizer | telephony DER 15.8% (held-out) |
| 2026-12 | ECAPA embeddings + agglomerative; LLM role assignment | DER 2.25%, role accuracy 15/15 |
| 2026-12-23 | Clean-audio batch, RAG retrieval baseline, UI redesign | numbers above |
| 2026-12-24 | Per-rule retrieval follow-up; numbering-series check (140 / 1600); skipped-check notice | claim-mapped rules reaching the judge 52% -> 100% |
| 2026-12-24 | Added TRAI (TCCCPR + 1600/1601 directions), DPDP Act and Rules, RBI recovery rules: 14 -> 26 rules | Groq dev review-queue F1 0.93 -> 0.84; recall unchanged at 1.00 |
