# call_agent_compliance_check — Requirements Specification (v0.1)

Audio sales/collection call → ASR → diarization → claim extraction → RBI-grounded compliance check →
human review → scorecard. Free tooling only (Groq free tier, local OSS models).

Status: **requirements only; no code yet.** Open decisions are listed in §14 — confirm them before building.

---

## 1. Purpose and scope

### 1.1 Problem
Compliance teams review a tiny fraction of recorded calls. We automate a first pass: find what the agent
claimed or did, check it against the **RBI circulars in force on the call date**, and route only risky or
uncertain findings to a human.

### 1.2 In scope (v1)
1. Audio ingestion (file upload) → speech-to-text with word timestamps.
2. Speaker diarization and agent/customer role assignment.
3. Transcript normalisation and PII masking.
4. Claim extraction (LLM + classical prefilter).
5. Grounded compliance verdict per claim using the existing RAG engine.
6. LangGraph agent with routing, retry, state, checkpointing, human-in-the-loop.
7. Call summary, sentiment, intent, action items, risk scorecard.
8. Evaluation of every stage (WER/CER, DER, retrieval, extraction, violation F1, groundedness, latency, cost).
9. REST API + small review UI; Docker packaging.

### 1.3 Out of scope (v1)
- Live/streaming telephony integration (design note only; batch + turn-by-turn replay supported).
- Multilingual/Hinglish as a *target* (measured as a documented limitation, see §9.4).
- Legal advice; any non-RBI regulator; fine-tuning models.
- Real customer data. All v1 calls are synthetic or from licensed public datasets.

### 1.4 Users
| User | Need |
|---|---|
| Compliance/QA officer | Ranked review queue, evidence-backed findings, accept/edit/reject |
| Sales agent / manager | Call summary, action items, coaching ("what to say instead") |
| Engineer (the owner) | Reproducible metrics for every stage |

---

## 2. Relationship to the RAG project (`rag_service/` (vendored copy of Regulations-Tracking-RAG-System; no sibling repo needed))

### 2.1 What the RAG repo provides (verified in its code)
| Capability | Location |
|---|---|
| BM25 + dense + RRF + rerank retrieval, modes `bm25\|dense\|hybrid\|hybrid_rerank` | `retrieval/service.py` |
| `include_deprecated` audit switch; superseded versions excluded by default | `retrieval/service.py` |
| Result object with `doc_number, doc_title, section_ref, status, version_number, published_date, source_url, score, components` | `retrieval/types.py` |
| REST: `POST /api/search`, `POST /api/chat`, `GET /api/documents`, `POST /api/documents/upload`, `POST /api/reindex`, `GET /api/health` | `app/main.py` |
| Cited generation, extractive fallback, refusal gate, faithfulness check | `generation/answer.py`, `faithfulness.py` |
| Provider-switchable config via env | `core/config.py` |
| Retrieval eval (P@k, R@k, nDCG@10, MRR), 35 labelled queries anchored to `(doc, anchor-phrase)` | `evaluation/` |
| Seed corpus: KYC 2016 + 2026 amendment, Digital Lending, Stressed Assets, Customer Service, Credit/Debit Cards, PSL, Cyber Security | `corpus/seed/` |

### 2.2 Integration decision (recommended)
**Loose coupling over HTTP.** This project calls the RAG service through a `RagClient` interface
(`search(query, filters, as_of, top_k) -> list[Evidence]`). The default implementation hits
`POST /api/search`. A `LocalRagClient` (in-process import) may be added for tests.
Reasons: the RAG repo stays independently runnable and evaluable; this repo does not fork its code;
the interface makes the RAG backend swappable and is itself an architecture talking point.

### 2.3 Gaps in the RAG repo this project needs (minimal patches, made *in the RAG repo*)
| ID | Gap (verified) | Needed change | Priority |
|---|---|---|---|
| RAG-1 | `SearchRequest` has no date parameter; only `include_deprecated` | `as_of: date` — return the version in force on that date using `published_date/effective_date` already stored per version | Must |
| RAG-2 | No metadata filter in `search()` (only active/deprecated) | filter by `category` / `doc_number` (fields already exist on `Document`) | Must |
| RAG-3 | Refusal gate is a hard-coded word-overlap heuristic (`MIN_CONFIDENCE = 0.4`, `generation/answer.py`) | expose a retrieval-only confidence in the `/api/search` response, so *this* project owns its own, evaluated threshold | Should |
| RAG-4 | Seed corpus lacks recovery-agent/fair-practices, key-fact-statement, sales-conduct and consent material | ingest the documents in §8.1 (URLs and reference numbers verified 2026-12-23); record doc number, URL, fetch date, applicability, effective date | Must (content) |
| RAG-6 | Chunking is structure-aware but paragraph-level addressing (e.g. `85N(4)`) is not guaranteed | verify `section_ref` resolves to the paragraph number for the new directions; add a paragraph-aware splitter if not | Must |
| RAG-5 | `ChatRequest.message` capped at 2000 chars; no batch search | not needed if we call `/api/search` per claim; no change | — |

Until RAG-1/2 land, this project degrades gracefully: `as_of` ignored with a logged warning; category
filter applied client-side on `doc_number`.

---

## 3. System overview

```
audio ─► [A. Audio prep] ─► [B. ASR] ─► [C. Diarization] ─► [D. Align + roles] ─► turns.json
turns.json ─► [E. PII mask] ─► [F. Prefilter] ─► [G. Claim extraction] ─► [H. Retrieve (RagClient)]
          ─► [I. Judge] ─► [J. Risk score] ─► (HITL interrupt?) ─► [K. Report]
Stages E–K orchestrated by one LangGraph graph; stages A–D are a separate pipeline whose output
is the same `Transcript` schema used by text-only calls.
```
Text-only transcripts are first-class inputs (needed for tests, ground truth, and cheap evaluation).

---

## 4. Functional requirements

Each requirement has an ID and an acceptance criterion (AC). MoSCoW priority: **M**ust / **S**hould / **C**ould.

### 4.1 Audio ingestion & prep
| ID | Requirement | AC | P |
|---|---|---|---|
| A-1 | Accept wav/mp3/m4a/flac upload (≤ 25 MB, ≤ 10 min) | rejects others with 415/413; stores file under a call id | M |
| A-2 | Convert to 16 kHz mono PCM (ffmpeg); retain original channels if stereo | unit test on stereo fixture keeps 2 channels | M |
| A-3 | Detect channel layout; if stereo with distinct speakers per channel, use channel-split mode | flag `diarization_mode: channel\|model` on the call | S |
| A-4 | Voice-activity detection to drop silence | ASR time reduced vs. no-VAD on a fixture | S |

### 4.2 ASR
| ID | Requirement | AC | P |
|---|---|---|---|
| S-1 | Pluggable `ASRProvider`: `faster_whisper` (local) and `groq_whisper` (API) | both return `[{word,start,end,conf}]` + segments | M |
| S-2 | Configurable model size/compute type via env | `.env` switch changes provider without code change | M |
| S-3 | Retry/backoff on Groq 429; fall back to local provider | simulated 429 test passes | M |
| S-4 | Cache ASR output by file hash + model | second run on same file makes 0 ASR calls | S |
| S-5 | Language fixed to English in v1; detected language logged | non-English call flagged `needs_review` | S |

### 4.3 Diarization & alignment
| ID | Requirement | AC | P |
|---|---|---|---|
| D-1 | `DiarizationProvider`: `channel_split` (stereo, planned), `ecapa` (default: SpeechBrain ECAPA-TDNN speaker embeddings per 1.0 s window, 0.25 s hop -> scikit-learn `AgglomerativeClustering`, Ward, two-speaker prior, median smoothing) and `agglomerative` (MFCC+pitch features, no deep model; fallback when torch is unavailable). pyannote.audio was dropped (gated model + HF token) | provider chosen per request; no gated model needed | M |
| D-2 | Align word timestamps to speaker segments → speaker-labelled turns | each word has exactly one speaker; overlapping speech tolerated | M |
| D-3 | Assign roles `agent`/`customer` **by LLM** reading the speaker-labelled transcript (one request/call, JSON `{agent, customer, confidence, reason}`), with `first speaker = agent` as the fallback if the LLM is down or inconsistent | role accuracy vs RTTM measured (EV-4) | M |
| D-4 | Low-confidence role assignment sets `needs_review` | threshold configurable | S |

### 4.4 Transcript, PII masking
| ID | Requirement | AC | P |
|---|---|---|---|
| T-1 | Canonical `Transcript` schema (§6): turns, speaker role, timestamps, ASR confidence | Pydantic validated | M |
| T-2 | Accept text transcripts (JSON/TXT) through the same schema | ingest test | M |
| T-3 | PII masking before any external API call: phone, Aadhaar, PAN, account/card numbers, email; reversible mapping kept locally | unit tests with positive and negative cases; no raw PII in outbound payload logs | M |
| T-4 | Mask never alters amounts/rates/percentages | regression test | M |

### 4.5 Prefilter & claim extraction
| ID | Requirement | AC | P |
|---|---|---|---|
| C-1 | Rule layer (numbers, %, "guarantee", "no charges", "pay today", time-of-day, threats) flags candidate turns | recall measured against labels (EV-5) | M |
| C-2 | scikit-learn classifier (TF-IDF + logistic regression) scores "regulatory claim vs chatter"; compared with rules-only and LLM-only | cost/accuracy table | S |
| C-3 | Prefilter is tuned for **recall ≥ 0.98**; precision secondary | EV-5 gate | M |
| C-4 | LLM extracts structured claims from flagged turns (+ one turn of context): `{turn_id, speaker, claim_text, claim_type, entities{amount,rate,days,…}, disclosure_given?}` | JSON-schema valid ≥ 98% | M |
| C-5 | Claim taxonomy (v1): `fee_charges`, `interest_rate`, `guarantee_approval`, `recovery_conduct`, `contact_timing`, `kyc_requirement`, `digital_lending_disclosure`, `data_consent`, `grievance_redressal`, `other` | each has ≥ 3 labelled examples | M |
| C-6 | Detect **omissions**: required disclosures never stated by the agent (e.g. key fact statement, grievance channel) via per-call-type checklist grounded in RAG | omission F1 reported separately | S |
| C-7 | Invalid LLM JSON: one repair retry → else mark claim `needs_review` | test | M |

### 4.6 Grounded compliance check
| ID | Requirement | AC | P |
|---|---|---|---|
| G-1 | Convert claim → retrieval query (rule-based template; LLM rewrite on low confidence, max 1 retry) | retry bounded | M |
| G-2 | Call `RagClient.search` with `mode=hybrid_rerank`, `top_k` configurable, `as_of=call_date` (RAG-1), category filter by claim type (RAG-2) | request logged | M |
| G-3 | Judge LLM outputs `{verdict, severity, rationale, evidence[{doc_number,section_ref,quote}], confidence}` | quote must be a substring of a retrieved chunk (verified programmatically) | M |
| G-4 | Verdicts: `compliant`, `violation`, `unverifiable`, `needs_review` | enum-validated | M |
| G-5 | If retrieval confidence < threshold → `unverifiable` with **no** LLM judgement | refusal sweep (EV-7) | M |
| G-6 | A violation without a verifiable quote is downgraded to `needs_review` | test | M |
| G-7 | Severity ∈ {low, medium, high, critical} from a configurable rule table keyed by claim_type/verdict | table in config | M |
| G-8 | Superseded circulars never used for judgement unless `as_of` predates the amendment | amendment-case test using the RAG repo's KYC 2016→2026 pair | M |

### 4.7 Agent workflow (LangGraph)
| ID | Requirement | AC | P |
|---|---|---|---|
| W-1 | Typed `CallState` (call, transcript, claims, evidence, verdicts, risk, review status, run metadata) | Pydantic/TypedDict | M |
| W-2 | Nodes: `classify_call_type → prefilter → extract_claims → route → retrieve → judge → score_risk → hitl_gate → report` | graph diagram generated from code | M |
| W-3 | Conditional routing: non-regulatory turns skip retrieval; low-confidence retrieval loops back once with a rewritten query | bounded loop (≤1) | M |
| W-4 | Tools exposed to nodes: `search_rbi`, `get_circular_version`, `get_call_metadata` (SQL) | tool-call logs in the run record | S |
| W-5 | **HITL**: findings with severity ≥ high **or** confidence < threshold pause the run via LangGraph `interrupt`; resume after reviewer decision | pause/resume integration test | M |
| W-6 | Checkpointing (SQLite saver), thread id = call id; resumable after process restart | restart test | M |
| W-7 | Reviewer actions: approve / edit verdict / reject; decision, reviewer id, timestamp persisted (audit trail) | DB rows | M |
| W-8 | Per-node timeout and error capture; a failed node never loses completed work | fault-injection test | S |

### 4.8 Outputs
| ID | Requirement | P |
|---|---|---|
| O-1 | Call summary (≤ 150 words), customer intent, per-call and per-turn sentiment | M |
| O-2 | Action items (owner: agent/customer/compliance, due hint) | M |
| O-3 | Scorecard: risk 0–100 (documented formula), findings with turn id, timestamp, quote, citation, severity | M |
| O-4 | Coaching suggestion per violation ("compliant phrasing") | S |
| O-5 | Export JSON + readable HTML/Markdown report | S |
| O-6 | Agent-assist: customer question → cited answer through RAG `/api/chat` | C |
| O-7 | Cross-call topic clustering (TF-IDF/embeddings + KMeans) of customer questions/objections | S |

### 4.10 Regulatory rulebook (structured rules on top of the RAG corpus)
Principle: **the LLM is never the source of truth; every finding links to a rule, paragraph, document version
and effective date.** Retrieval supplies the passage; the rulebook supplies applicability, severity and
detectability.

| ID | Requirement | AC | P |
|---|---|---|---|
| R-1 | `Rule` records (schema below) derived from circular paragraphs by LLM-assisted extraction **then human validation**; only `validated=true` rules are used in judgements | validation flag enforced in code | M |
| R-2 | Each rule carries: `rule_id`, `document`, `doc_number`, `paragraph`, `requirement` (verbatim or near-verbatim), `category`, `applicability` (entity types), `effective_from`, `effective_to?`, `severity`, `detection_type` (`lexical` \| `semantic` \| `omission` \| `metadata`), `call_types` | schema-validated | M |
| R-3 | Applicability filter: a rule applies only if the call's `entity_type` (`commercial_bank` \| `nbfc` \| `fintech_lsp`), `call_type` and `call_date` match | `as_of` + applicability tests | M |
| R-4 | `metadata` rules are checked deterministically, not by LLM (e.g. calling window 09:00–19:00 from call timestamp, absent express customer request) | unit tests | M |
| R-5 | Sales-conduct rules and recovery rules live in separate rule sets; recovery rules are **not** applied to sales calls | `call_type` scoping test | M |
| R-6 | Judge receives rule + retrieved passage; verdict cites `rule_id` **and** the verbatim passage quote (G-3) | integration test | M |
| R-7 | Rules not yet in force on the call date are excluded, but surfaced as `upcoming_rule_notice` for informational output | amendment test (see §8.1, effective 2027-01-01) | S |
| R-8 | Rulebook versioned with the corpus; reports record the rulebook version | field in report | S |

Rule schema example:
```json
{ "rule_id": "RBI_CB_RBC_2025_AM2_85N_4", "regulator": "RBI",
  "document": "Commercial Banks - Responsible Business Conduct Directions, 2025, as amended by Second Amendment Directions, 2026",
  "doc_number": "RBI/2026-27/115", "paragraph": "85N(4)",
  "category": "calling_hours",
  "requirement": "Telephonic contacts normally between 09:00 and 19:00 unless the customer expressly requests/authorises otherwise",
  "applicability": ["commercial_bank"], "call_types": ["outbound_sales"],
  "effective_from": "2027-01-01", "severity": "medium",
  "detection_type": "metadata", "validated": true }
```

Detection categories (v1 taxonomy, each mapped to rules during phase 0/1; *proposed monitoring categories — not every category has an identical prohibition for every entity type*):
agent identification/misrepresentation · customer consent (incl. promotional) · mis-selling/suitability ·
interest-rate disclosure · fee/charge disclosure & KFS · compulsory bundling · customer privacy/data sharing ·
coercion · calling hours · false/unauthorised commitments · grievance redressal.

### 4.9 API & UI
| ID | Requirement | P |
|---|---|---|
| API-1 | `POST /calls` (audio or transcript), `GET /calls/{id}`, `POST /calls/{id}/analyze`, `GET /calls/{id}/status` | M |
| API-2 | `GET /reviews/pending`, `POST /findings/{id}/review` | M |
| API-3 | `GET /calls/{id}/report`, `GET /health` (includes RAG reachability) | M |
| API-4 | Async job execution with status polling; idempotent re-analysis | M |
| API-5 | Pydantic request/response models; request ids in logs; OpenAPI docs | M |
| UI-1 | Minimal review UI: transcript with highlighted claims, evidence panel, approve/edit/reject; audio playback seek by timestamp | S |

---

## 5. Non-functional requirements
| ID | Requirement |
|---|---|
| NF-1 Latency | Report real-time factor per stage. Target (CPU, `small` model, 3-min call): end-to-end < 5× audio duration; text-only compliance path < 20 s p95 on Groq. Targets are provisional until measured in phase 0. |
| NF-2 Cost | Log tokens, ASR seconds, and a "paid-equivalent $" per call even though tiers are free; per-run token budget with hard stop. |
| NF-3 Quota resilience | Exponential backoff on 429; disk cache keyed by `(provider, model, prompt hash)`; deterministic offline mode (`extractive`/mock LLM) so CI needs no key. |
| NF-4 Reliability | Idempotent jobs; resumable runs; every external call has timeout + retry policy. |
| NF-5 Security/Privacy | Secrets only in `.env` (git-ignored); PII masked before external calls; audio and transcripts stored locally; synthetic data only in repo; model-licence and dataset-licence notes in README. |
| NF-6 Observability | Structured JSON logs; `runs` table (run id, stage timings, model, tokens, cost, versions of RAG corpus and models); optional MLflow. |
| NF-7 Reproducibility | Pinned dependencies; seeds; eval outputs written to `evaluation/results/<timestamp>/` with config snapshot. |
| NF-8 Portability | Runs on Windows CPU (primary dev box); Docker compose brings up RAG service + this service; CPU-only is the target; GPU not assumed. |
| NF-9 Testing | pytest unit + integration; one deterministic end-to-end test using a tiny audio fixture and mock LLM. |

---

## 6. Data contracts (summary)

```jsonc
// Transcript
{ "call_id": "...", "call_date": "2026-03-14", "call_type": "personal_loan_sales",
  "source": "audio|text", "diarization_mode": "channel|model|none",
  "turns": [ { "turn_id": 7, "speaker": "agent|customer|unknown", "start": 41.2, "end": 48.9,
               "text": "...", "asr_conf": 0.93, "pii_masked": true } ] }

// Claim
{ "claim_id": "...", "turn_id": 7, "claim_type": "fee_charges", "claim_text": "...",
  "entities": {"amount": null, "rate": null}, "prefilter": {"rule": true, "clf": 0.91} }

// Finding
{ "claim_id": "...", "verdict": "violation", "severity": "high", "confidence": 0.82,
  "rationale": "...", "evidence": [ { "doc_number": "RBI/...", "section_ref": "...",
  "quote": "...", "version_number": 2, "chunk_id": "..." } ],
  "review": { "status": "pending|approved|edited|rejected", "by": null, "at": null } }
```

---

## 7. Free technology stack (decided unless noted)
| Concern | Choice |
|---|---|
| LLM | Groq free tier: `llama-3.1-8b-instant` (extraction/summary), `llama-3.3-70b-versatile` (judge). Verify availability in console; model ids are config, not code |
| ASR | `faster-whisper` (local, default) + Groq `whisper-large-v3-turbo` (optional) |
| Diarization | Default: channel split (stereo) or **agglomerative clustering** over SpeechBrain ECAPA-TDNN speaker embeddings (`speechbrain/spkrec-ecapa-voxceleb`, ungated, CPU, needs torch) with an energy gate, `sklearn.cluster.AgglomerativeClustering`; agent/customer roles by LLM. NeMo and pyannote **not used** |
| TTS for test audio | Piper (or Coqui) with ≥ 2 voices |
| Audio | ffmpeg, `soundfile`/`librosa`, Silero VAD or faster-whisper VAD |
| Orchestration | LangGraph, LangChain core, `langgraph-checkpoint-sqlite` |
| RAG | existing repo (HTTP) |
| ML | scikit-learn |
| API/UI | FastAPI, Pydantic v2, SQLAlchemy 2, SQLite → optional Postgres; FastAPI + Jinja2 + HTMX for the review UI (no Streamlit) |
| Eval | `jiwer` (WER/CER), in-repo DER (`speech/metrics.py`), existing retrieval metrics, RAGAS (Groq as judge), custom F1/confusion |
| Tracking | SQL `runs` table; MLflow optional |
| Quality | pytest, ruff, GitHub Actions |
| Packaging | Docker/compose; deploy to HF Spaces or GCP Cloud Run free tier (verify current quotas) |

---

## 8. Data requirements
| Dataset | Use | Source / how | Size |
|---|---|---|---|
| RBI circulars | RAG corpus + rulebook | repo seed + §8.1 list | ≥ 8 documents incl. ≥ 2 amendment pairs |
| Scripts (labelled) | ground truth for claims & verdicts | LLM-drafted, **hand-edited**; each turn labelled `{claim_type, verdict, circular_ref, severity}` | 30 calls (6–12 turns… up to ~40 turns) |
| Hard set | untouched until final report | hand-written ambiguous/subtle calls | 8 calls |
| Synthetic audio | WER/DER/E2E | TTS of the scripts, 2 voices; variants: clean, noisy (+SNR), 8 kHz telephony, stereo-split & mono-mixed | 30 × variants |
| Public speech data | sanity-check WER/DER | LibriSpeech (WER), AMI (DER) — **check licences** | small subsets |
| Gold retrieval set | EV-2 | claim → `(doc_number, anchor phrase)` in the RAG repo's format | ≥ 60 claims |
| Splits | tune on 20 scripts; report on 10 held-out + hard set | fixed seeds, never re-split | — |

### 8.1 RBI corpus for sales-call compliance
Checked against rbi.org.in on 2026-12-23: each URL resolves and the reference number/title below matches the page.
"Verified" = reference number and title seen; paragraph-level content for the rest is still to be read in phase 0.

| # | Document | Ref / date | RBI URL | Why | Status |
|---|---|---|---|---|---|
| 1 | Digital Lending Directions, 2025 | RBI/2025-26/36, 8 May 2025 | `BS_ViewMasDirections.aspx?id=12848` | disclosures, LSP conduct, grievance, data | Verified |
| 2 | Key Facts Statement for Loans & Advances | RBI/2024-25/18, 15 Apr 2024 | `NotificationUser.aspx?Id=12663` | rate/fee/APR misrepresentation | Verified |
| 3 | Commercial Banks – Responsible Business Conduct Directions, 2025 (updated 1 Oct 2026) | RBI/2025-26/170, 28 Nov 2025 | `BS_ViewMasDirections.aspx?id=13140` | bank conduct, disclosures | Verified (large page ~0.8 MB) |
| 4 | Commercial Banks – RBC **Second Amendment** Directions, 2026 | RBI/2026-27/115, 15 Jun 2026; **effective 1 Jan 2027** | `NotificationUser.aspx?Id=13485` | consent (85G), employee/DSA conduct incl. calling hours 09:00–19:00 (85N), DSA misrepresentation (85O), mis-selling definition | Verified (85G, 85N, 85O, hours, effective date seen) |
| 5 | NBFC – Responsible Business Conduct Directions, 2025 | RBI/DOR/2025-26/362 (as stated by source), 28 Nov 2025 | `BS_ViewMasDirections.aspx?id=12942` | Fair Practices Code, KFS, DSA/recovery agents | **Page loads; reference number not yet confirmed — verify in phase 0** |
| 6 | Outsourcing – Recovery Agents | RBI/2022-23/108, 12 Aug 2022 | `NotificationUser.aspx?Id=12378` | recovery/harassment (separate rule set, R-5) | Verified |
| 7 | Credit & Debit Card Issuance and Conduct Directions, 2022 (updated 7 Mar 2024) | RBI/2022-23/92, 21 Apr 2022 | `BS_ViewMasterDirections.aspx?id=12300` | unsolicited cards, agent conduct, mis-selling | Verified |
| 8 | KYC Master Direction | already in seed (2016 + 2026 amendment) | repo | onboarding calls | In repo |
| 9 | Integrated Ombudsman Scheme | FAQ page only in source | `FAQs.aspx?Id=3407` | grievance escalation wording | To verify; low priority |

Notes:
- **Temporal test case for free:** today is 2026-12-23 and item 4 takes effect 2027-01-01. A call dated 2026-12 must *not* be judged against 85N/85G as binding, while a 2027-01 call must. This is the `as_of` acceptance test (G-8/R-7).
- Item 4 modifies item 3; ingest as an amendment relationship (supersede/modify at paragraph level), not as a replacement of the whole direction — extend RAG-1 accordingly.
- Entity scoping: items 3–4 apply to commercial banks; item 5 to NBFCs. Never apply a rule outside its `applicability`.
- Download PDFs/HTML into `data/corpus_raw/` with fetch date and SHA-256; rbi.org.in occasionally changes pages.

### 8.2 Non-RBI sources (v2, not in v1 scope)
TRAI TCCCPR (unsolicited commercial communication, preferences), DPDP Act 2023 + rules (consent/personal data),
Consumer Protection Act 2019 (misleading representation), and the organisation's own telemarketing/DSA policy.
Rulebook schema already supports `regulator` ≠ RBI. v1 reports state: *RBI-only coverage; TRAI/DPDP not assessed.*

### 8.3 Scope assumptions (answering the open scoping questions)
| Question | v1 assumption | Why |
|---|---|---|
| Institution | `entity_type` is a call attribute; rules tagged for **commercial banks and NBFCs**; synthetic calls for both | applicability logic is a core feature |
| Product | **Personal loans and credit cards** | best-covered by items 1–7 |
| Call type | **Outbound sales** (primary), inbound acquisition (same rules). **Collections/recovery = separate rule set**, deferred to v1.1 | R-5; avoids mixing rule sets |

Caveat to state in the README: synthetic/TTS data is cleaner than real calls and inflates metrics.

---

## 9. Evaluation requirements

### 9.1 Metrics per stage
| ID | Stage | Metrics | Compared variants |
|---|---|---|---|
| EV-1 | ASR | WER, CER, real-time factor | faster-whisper tiny/small/medium vs Groq turbo; clean vs noisy vs 8 kHz |
| EV-2 | Retrieval | P@k, R@k, nDCG@10, MRR | bm25 / dense / hybrid / hybrid+rerank; hashing vs bge embeddings; with/without `as_of`+category filter |
| EV-3 | Diarization | DER (miss/false-alarm/confusion), MFCC vs ECAPA embeddings (+ channel-split when stereo); sweep of window length and k | clean vs noisy |
| EV-4 | Role assignment | accuracy | heuristic vs LLM |
| EV-5 | Prefilter | recall (gate ≥ 0.98), precision, LLM-calls saved | rules vs clf vs LLM-only |
| EV-6 | Extraction | claim-level P/R/F1, schema-valid rate | 8B vs 70B |
| EV-7 | Refusal gate | false-refusal vs false-answer across threshold sweep | RAG's 0.4 heuristic vs tuned |
| EV-8 | Verdicts | per-type P/R/F1, 4-class confusion matrix, omission F1 | 8B vs 70B judge; with/without rewrite loop |
| EV-9 | Groundedness | RAGAS faithfulness / answer relevancy / context precision & recall; "quote-is-verbatim" rate | — |
| EV-10 | End-to-end | violation F1 from **audio** vs from **gold transcript** (the gap = cost of ASR/diarization errors) | clean / noisy / telephony |
| EV-11 | HITL | % escalated, reviewer override rate, simulated review-minutes saved | thresholds |
| EV-12 | Ops | p50/p95 latency per node, tokens/call, paid-equivalent $/call | — |

### 9.2 Gates (CI, on the text-only deterministic path)
Fail the build if: schema-valid rate < 98%, prefilter recall < 0.98, nDCG@10 drops > 0.03, violation F1 drops > 0.05 versus
the committed baseline in `evaluation/baselines.json`.

### 9.3 Reporting
`docs/results.md` auto-generated: one table per EV, ablation table, 3 worked failure cases with root cause.

### 9.4 Known-limitation section (required)
Hinglish/accented speech WER on a small hand-recorded or TTS sample; overlapping speech; telephony degradation.

---

## 10. Proposed repository layout
```
call_agent_compliance_check/
  REQUIREMENTS.md  README.md  pyproject.toml  .env.example  Dockerfile  docker-compose.yml
  src/cac/
    config.py  schemas.py  db.py
    audio/      prep.py  vad.py
    speech/     asr_base.py  asr_faster_whisper.py  asr_groq.py  diarize.py (ecapa + mfcc)  diarize_channel.py (planned)  align.py  roles.py
    text/       pii.py  normalise.py
    ml/         prefilter_rules.py  prefilter_clf.py  cluster_topics.py
    llm/        client.py (Groq, cache, backoff, budget)  prompts/  schemas.py
    rag/        client.py (RagClient, HttpRagClient, LocalRagClient)  query_builder.py
    agent/      state.py  graph.py  nodes/  tools.py  hitl.py  risk.py
    api/        main.py  routers/  deps.py
  data/         scripts/  audio/  labels/  gold_retrieval/   (synthetic only)
  evaluation/   asr.py  diarization.py  retrieval.py  extraction.py  verdicts.py  refusal_sweep.py  ragas_run.py  e2e.py  baselines.json  results/
  tests/        unit/  integration/  fixtures/
  scripts/      make_synthetic_audio.py  seed_rag.ps1
  docs/         architecture.md  results.md  decisions.md
```

---

## 11. Phased delivery
| Phase | Scope | Exit criteria |
|---|---|---|
| 0 | Run RAG repo; install bge + reranker; record retrieval baseline; fetch missing circulars (RAG-4); smoke-test faster-whisper & the agglomerative diarizer on 1 file; measure real-time factor | baseline tables + feasibility notes |
| 1 | `schemas`, PII masking, 30 labelled scripts + hard set, gold retrieval set, prefilter (rules+clf) | EV-5 recall ≥ 0.98 |
| 2 | LLM client (cache/backoff), claim extraction, `RagClient`, judge, quote-verification, RAG-1/2 patches | EV-6/8 baseline |
| 3 | LangGraph graph, routing/rewrite loop, checkpoints, HITL interrupt + review API | pause/resume test green |
| 4 | Audio: TTS generator, prep, ASR, diarization, alignment, roles | EV-1/3/4 tables |
| 5 | End-to-end audio → report; outputs (summary, sentiment, actions, scorecard); API; review UI | EV-10 table |
| 6 | RAGAS, refusal sweep, ablations, runs table, CI gates, clustering | full `results.md` |
| 7 | Docker/compose, deploy, README, demo recording | public link |

Text path (phases 1–3) is built **before** audio so ASR noise never hides logic bugs.

---

## 12. Risks
| Risk | Impact | Mitigation |
|---|---|---|
| Groq free-tier limits / model deprecation | stalls evals | cache, 8B for cheap steps, offline mock, model ids in config |
| Agglomerative diarization less accurate than neural end-to-end (short turns, overlap, similar voices) | DER high on mono | channel-split when stereo; two-speaker prior; tune window/overlap; report DER honestly; role-labelling and `needs_review` guard against swaps |
| Synthetic data flatters metrics | credibility | noise/8 kHz variants, hard set, explicit disclosure |
| Small/outdated RBI corpus | weak retrieval, wrong verdicts | RAG-4; record doc numbers + fetch dates; show amendments case |
| LLM judge hallucinated quotes | false violations | G-3/G-6 verbatim-quote enforcement |
| Heuristic refusal gate mis-set | wrong answers or over-refusal | EV-7 sweep |
| ASR errors on numbers ("two" vs "ten" percent) | wrong verdicts | keep ASR confidence on entities; low-confidence numeric claims → `needs_review` |
| Scope creep | never ships | MoSCoW + phase gates |

---

## 13. Definition of done (v1)
1. `docker compose up` brings up RAG service + this service; one command analyses a sample audio call.
2. Report shows transcript with roles, ≥ 1 cited violation with verbatim evidence, HITL pause/resume demonstrated.
3. `docs/results.md` contains EV-1…EV-12 tables with honest limitations.
4. CI green on the deterministic path; no secrets in git history.
5. README explains architecture, decisions, how to reproduce every number.

---

## 14. Decisions (confirmed 2026-12-23)
| # | Decision | Rationale |
|---|---|---|
| 1 | RAG integration over **HTTP** via `RagClient` | keeps both projects independent and swappable |
| 2 | **Patch the RAG repo** for `as_of` + category filter (RAG-1/2) | needed for correct temporal verdicts; small, additive, tested |
| 3 | **English-only** v1; Hinglish measured as a limitation | safest ASR/diarization quality |
| 4 | **Diarization: SpeechBrain ECAPA embeddings + agglomerative clustering (+ LLM role assignment); NeMo and pyannote rejected** | no GPU; NeMo is heavy, Linux-first and awkward on Windows CPU; agglomerative is free, ungated, explainable, and uses scikit-learn. Trade-off: higher DER than neural end-to-end, which we measure and disclose |
| 5 | **CPU only**: faster-whisper `small` int8 (local) + Groq Whisper for fast dev/eval | no GPU |
| 6 | **FastAPI + Jinja2/HTMX** review UI | production-style, one framework |
| 7 | Domain: retail lending / credit-card sales + collections | matches seed corpus |

| 8 | **Both banks and NBFCs** in v1 → NBFC direction (§8.1 item 5) is a must-have; its reference number must be confirmed in phase 0 | confirmed by user |

Corpus list for RAG-4 is now §8.1. Remaining open: confirm the NBFC direction's reference number (item 5), and confirm the scope assumptions in §8.3 (override if you target only banks or only NBFCs).
