# Project log — call_agent_compliance_check

Newest entries at the bottom of each section. Dates are session dates (2026-12-23). "Verified" = I ran it and saw the
output; "Untested" = written but not exercised here.

## 1. Where we are (snapshot)

| Layer | State | Evidence |
|---|---|---|
| RAG over real RBI circulars (`rag_service/` (vendored copy of Regulations-Tracking-RAG-System; no sibling repo needed)) | Works; 7 real docs / 457 chunks in `data/regrag_real.db`; hashing embeddings + lexical reranker (the repo defaults) | health check + search queries |
| Rulebook (14 validated rules, quotes verified verbatim vs RBI text) | Works | `test_every_rule_quote_is_verbatim_in_source` |
| Text pipeline (mask PII → claims → judge → LangGraph → HITL → scorecard) | Works | 19 tests pass; CLI runs |
| Groq LLM analyzer (single request per call, guarded) | Works, dev F1 0.93 (n=19, see §3) | `evaluation/results/dev_llm_gptoss120b.txt` |
| Speech: Groq Whisper ASR + WER/CER | Works | CALL_00001: WER 1.9% clean / 2.3% telephony |
| Speech: diarization (SpeechBrain ECAPA embeddings + agglomerative clustering) + LLM role assignment (agent vs customer) | **Works**: English telephony n=15, held-out DER 2.25%, role accuracy 15/15 | `evaluation/results/speech_english_telephony_ecapa_llmroles.json` |
| pyannote.audio | **Dropped** (replaced by ECAPA + agglomerative; MFCC+pitch diarizer kept as light fallback) | — |
| faster-whisper provider | Written, **untested** (not installed) | — |
| Web UI (3 tabs) + FastAPI backend (`python -m cac.api`, port 8080; auto-starts RAG on 8000) | **Works via API** (all endpoints exercised live); page JS parses and element ids check out, but **I have not seen it rendered in a browser** | `tests/test_speech_api.py` (33 tests total pass), live curl runs |

## 2. Timeline — what happened

1. Analysed the setup guide for the RBI RAG repo and listed the gaps to fill: agentic AI, speech, evaluation, production.
2. Cloned the RAG repo. Found its `corpus/seed` files are **synthetic fixtures**, not real circulars.
3. Wrote `REQUIREMENTS.md` (spec, decisions: HTTP integration with the RAG repo, English-first, CPU only, FastAPI UI,
   agglomerative diarization instead of NeMo, banks + NBFCs, sales calls first / collections later).
4. Verified the user-supplied corpus list against rbi.org.in; downloaded 7 real PDFs; ingested to a separate DB.
   Findings: Second Amendment (RBI/2026-27/115) paragraphs 85G–85W verified, **effective 2027-01-01**; cards Master
   Direction 2022 PDF is watermarked **Withdrawn** (excluded from judgements); RAG engine files 85G–85O under one
   wrong heading (paragraph addressing is the rulebook's job).
5. Built text pipeline + 14-rule rulebook + LangGraph graph with interrupt-based HITL + CLI + tests.
   First run on the user's sample (`data/transcripts/call_001.txt`): rules-only F1 0.97 on that one call — **overfit to one call**.
6. User added `transcripts/` (101 calls, annotations, 23 calls of audio+RTTM). Rules-only baseline on outbound-sales
   calls: recall 0.21 (English 0.31, Hinglish 0.15) — keyword rules do not generalise.
7. Groq key: first test returned 401 because **my test script sent the quotes around the value**; the app's loader
   strips them and the key works. Groq model list on this key has no Llama models → switched to `openai/gpt-oss-120b`
   (judge) / `openai/gpt-oss-20b` (extract). Limits seen: **8000 tokens/min, 100 requests/window, shared across models**.
8. Built single-pass LLM analyzer with guards (rule ids restricted to the applicable list; violation requires an in-force
   rule; quote must appear in an agent turn) + throttled/caching Groq client. Dev split (19 calls): F1 0.24 → 0.93.
9. Speech layer: from-scratch WER/CER/DER, Groq Whisper provider, MFCC+pitch agglomerative diarizer, alignment, roles.
   Diarizer tuned on 4 calls: mean DER 0.17/0.25 (clean/telephony) → 0.04/0.14.
10. Diarizer re-tuned (0.75 s windows, 0.25 s hop, MFCC means + 3x pitch, median-7, Ward). CALL_00001 clean DER 0.015.
11. Built the 3-tab UI + API (speech / RAG / agentic evaluator), job runner, HITL over HTTP (pause -> `/api/agent/review` -> resume),
    dataset evaluation core (`evalcore.py`) reading `dataset_100.jsonl`, structured output in the dataset's own schema.
12. Ran everything live through the API: RAG search + cited answer, speech single + 15-call English telephony batch, agent analyze
    with Groq + RAG + HITL, dataset eval jobs (rules and LLM, dev split). Wrote this log.

13. Replaced pyannote with SpeechBrain ECAPA-TDNN embeddings (1.0 s windows, 0.25 s hop) + Ward agglomerative clustering (2 speakers, median-5 smoothing); an LLM (gpt-oss-20b) reads the diarized transcript and decides which speaker is the agent vs customer (heuristic fallback). English telephony, 15 calls: held-out (12) WER 5.1%, CER 2.55%, **DER 2.25%** (was 15.8% with MFCC); role accuracy 12/12 held-out, 15/15 overall. Torch (CPU) + speechbrain installed in the shared venv. ~60-100 s CPU per call.

14. **UI redesign + backend split.** The three-tab engineer layout was replaced by an input -> output flow (Check a call / Regulations / Benchmarks; minimal near-monochrome style). New `POST /api/pipeline/run` takes an uploaded audio file, a sample call or pasted text and runs everything as one job with visible steps. `api/main.py` was split into `state.py`, `services.py` and `routes/*`; the web page into `index.html`, `app.css`, `app.js`. Added `BASELINE_PERFORMANCE.md` and `evaluation/run_rag_eval.py`. 40 tests pass.

15. **Beyond RBI: TRAI + DPDP + RBI recovery.** Downloaded and read the originals (saved in `corpus/raw_other/`, text in `data/corpus_txt/`): TRAI TCCCPR 2018 consolidated to 21 May 2026, its Third (18 Sep 2026) and Fourth (4 Nov 2026) Amendments, the 1600-series Direction (19 Nov 2025), the 1601-series Direction (27 Nov 2026), the DPDP Act 2023 and the DPDP Rules 2025. All indexed in the RAG service (14 documents, 906 chunks). Rulebook grew from 14 to 26 rules, each quote verified verbatim (`data/rulebook/add_non_rbi_rules.py`): 6 TRAI, 3 DPDP, 2 RBI recovery (collections calls only), 1 NBFC telemarketer-registration. New: per-rule calling windows (`Rule.time_window`: RBI sales 09-19, TRAI promotional 10-21, RBI recovery 08-19), claim type `promo_in_service_call`, UI fields Call type and Call start time. **Corrections to the pasted analysis:** (a) the Aug 2022 recovery circular RBI/2022-23/108 is watermarked *Withdrawn*; the live text is para 445 of RBI/DOR/2025-26/170 (banks) and para 100 of RBI/DOR/2025-26/362 (NBFCs); (b) RBI/2026-27/115 is dated 15 Jun 2026, not 6 Aug 2026; (c) the IIBF recovery-agent certificate is already required by para 448 of the 2025 bank directions, not only from 2027; (d) TRAI's Third and Fourth Amendments (Sep and Nov 2026) postdate the "Second Amendment" it described.

16. **Retrieval + metadata gaps.** (a) New `retrieve_for_rules`: after the broad query, each rule whose passage did not come back gets its own follow-up query; claim-mapped rules reaching the judge went from 52% to 100%. Neural alternatives (bge-small embeddings; MiniLM and bge-reranker-base cross-encoders) were measured and rejected on speed or accuracy (see BASELINE_PERFORMANCE section 3). (b) Rules that need data a transcript lacks are no longer silent: UI/API accept a calling number and call start time; wrong series (promotional not from 140, collections not from 1600) is flagged; anything still not checkable is listed under the verdict as "N checks could not run". New rule `TRAI_TCCCPR_CLI_140`; 27 rules; 46 tests.

## 3. Results so far (with caveats)

**Compliance analyzer — outbound sales, dev split (every 3rd call by id = 19 calls)**

| Mode | Precision | Recall | F1 | Turn recall |
|---|---|---|---|---|
| Keyword rules | 0.50 | 0.15 | 0.24 | 0.11 |
| Groq gpt-oss-120b | 0.87 | 1.00 | 0.93 | 0.68 |

**Same dev split, scored on the dataset's 3-class `overall_status` (via UI/API eval job; LLM results were cache hits and match the CLI run)**

| Mode | accuracy | macro-F1 | strict NON_COMPLIANT P/R/F1 | review-queue P/R/F1 |
|---|---|---|---|---|
| Keyword rules | 0.11 | 0.09 | 1.00 / 0.15 / 0.27 | 0.50 / 0.15 / 0.24 |
| Groq gpt-oss-120b | 0.68 | **0.41** | 0.86 / 0.92 / 0.89 | 0.87 / 1.00 / 0.93 |

LLM 3-class confusion (gold rows): NON_COMPLIANT 12 correct / 1 INSUFF. / 0 COMPLIANT; INSUFFICIENT_EVIDENCE **0 of 4 correct** (3 -> COMPLIANT, 1 -> NON_COMPLIANT);
COMPLIANT 1 of 2 correct. **The 0.93 headline is the binary review-queue view; the model cannot yet tell INSUFFICIENT_EVIDENCE from COMPLIANT.**

Caveats: n=19 (only 6 gold-negative calls; 2 false alarms there); labels are synthetic and not human-verified;
entity inferred from institution type; calls judged as of 2027-01-15 (assumption). **Test split not run yet** — run it once.

**Speech — English telephony batch, 15 calls (Groq whisper-large-v3-turbo; agglomerative diarizer)**

| Subset | n | WER | CER | DER |
|---|---|---|---|---|
| Held-out (not used for diarizer tuning) | 12 | 5.1% | 2.6% | 15.8% |
| Tuning calls | 3 | 2.0% | 0.9% | 18.8% |

By codec (held-out): alaw n=2 DER 0.07 · mp3_48k n=1 0.12 · mp3_32k n=3 0.14 · opus_20k n=4 0.20 · mulaw n=2 0.21.
Worst: CALL_00009 (opus) 0.35, CALL_00012 (mp3_32k) 0.25. Hinglish calls (8) not scored (romanised refs). Clean-variant batch not yet run.

**Speech — CALL_00001 only (earlier single-call check)**

| Variant | WER | CER | DER |
|---|---|---|---|
| clean 16 kHz | 0.019 | 0.015 | 0.015 |
| telephony 8 kHz µ-law | 0.023 | 0.017 | 0.409 |

Caveats: synthetic TTS speech is far cleaner than real calls (flatters WER); diarizer config was tuned on
CALL_00001/03/05/08 so those four are **not** held-out; a 23-call sweep is pending.

## 4. Known issues / decisions to revisit

- **3-class weakness**: INSUFFICIENT_EVIDENCE vs COMPLIANT is not learned (prompt says "compliant" only for properly disclosed statements; the
  analyzer rarely emits it, and `overall_status` maps no findings -> COMPLIANT). Needs prompt work on dev, then maybe an explicit
  "disclosure present / missing" pass. Only 2 gold-COMPLIANT + 4 INSUFFICIENT calls in dev: collect more before tuning.
- **RAG ranking** for "insurance compulsory" puts an RTGS/NEFT passage between the two bundling hits; extractive answer header can be garbled
  (Hindi title text). Compare bge embeddings + cross-encoder.
- **Telephony diarization is weak on some codecs** (held-out mean DER 0.16; CALL_00001 mulaw 0.41; opus/mulaw worst). Ideas: noise-robust features,
  VAD, speaker embeddings (SpeechBrain ECAPA) — done: ECAPA reduced held-out DER to 0.022 (English telephony; other codecs/languages untested).
- **Role assignment** ("first speaker = agent") flipped on telephony CALL_00001. Better: classify role from text
  (greeting / company name / selling language) or from the compliance LLM.
- **Risk score** counts `needs_review` findings at half weight even when their rule is not yet in force → pre-2027 calls can
  score 100. Discount findings whose rules are not in force.
- **OTP requests**: LLM sometimes cites 85N(9) (coercion) for them; there is no RBI rule on OTPs in the corpus → should stay `needs_review`.
- NBFC rule coverage is thin (only KFS paras 29(1)/29(5) and 98); many NBFC findings are "no rule mapped".
- Dataset families not in the rulebook yet: foreclosure/penal charges, cooling-off, grievance/ombudsman, property documents, pool accounts.
- Hinglish: WER vs romanised references is not meaningful (script/spelling mismatch). Report WER on English calls only.
- RAG retrieval hit rate on in-force rules 0.67–0.83 with default hashing embeddings; `requirements-ml.txt` (bge + cross-encoder) not yet compared.
- Audio folder has **23** calls; the dataset notes say 101 (OneDrive sync / generator still running?). Code globs the folder, so more files are picked up automatically.
- Groq key value is visible in the editor selection in screenshots/IDE — rotate if it was ever shared.

## 5. Next steps (ordered)

1. **Open the UI in a browser and fix whatever looks wrong** (not yet seen rendered). Run the clean-variant speech batch. Run ECAPA on Hinglish/other-language calls and clean variant.
2. Prompt/rulebook fixes on **dev only**: INSUFFICIENT_EVIDENCE vs COMPLIANT, OTP handling, missed identity/approval cases, risk-score discounting; then run the **test split once**.
3. Text-based role assignment; telephony diarization improvements.
4. Extend rulebook to the dataset's other rule families; NBFC Fair Practices Code pass; human validation of rules.
5. Compare RAG with bge embeddings + cross-encoder; add RAGAS-style groundedness.
6. Human-check a sample of dataset labels (synthetic labels may be wrong).
7. Optional: faster-whisper; compare on DER/WER.
8. Dockerise; Postgres/pgvector option; deploy.

## 6. How to run (see README.md for more)

```powershell
cd C:\Users\droxr\OneDrive\Desktop\RBI_Rag_bot\call_agent_compliance_check
$env:PYTHONPATH = "src"
..\.venv\Scripts\python -m cac.api        # UI at http://127.0.0.1:8080 (auto-starts the RAG service; stop with Ctrl+C)
..\.venv\Scripts\python -m pytest -q
```
