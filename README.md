# call_agent_compliance_check

Sales-call compliance agent grounded in RBI regulations. See `REQUIREMENTS.md` for the full spec.
Status: **working end to end** - audio or transcript in, verdict + risk score + evidence out.

```
audio -> ASR (Groq Whisper) -> speaker detection (ECAPA embeddings + clustering) -> agent/customer roles (LLM)
      -> PII mask -> claim extraction -> rulebook + RAG -> LangGraph judge -> risk score -> human review -> report
```

**Web UI:** `python -m cac.api` then open http://127.0.0.1:8080 - three views: *Check a call* (main flow),
*Regulations* (search the RBI corpus), *Benchmarks* (accuracy numbers). Measured baselines: `BASELINE_PERFORMANCE.md`.
Day-to-day history and next steps: `PROJECT_LOG.md`.

## Code map
```
src/cac/
  config.py schemas.py        settings, data models
  transcript.py pii.py claims.py rulebook.py judge.py risk.py llm_analyzer.py graph.py   compliance logic
  output.py evalcore.py       structured JSON output, dataset evaluation (P/R/F1)
  speech/                     asr.py diarize.py roles.py pipeline.py metrics.py (WER/CER/DER)
  api/                        main.py (wiring) state.py services.py routes/{pipeline,benchmarks,rag,agent,system}.py
  web/                        index.html app.css app.js
evaluation/                   run_*.py scripts + results/
tests/                        pytest (no network needed)
```

## Run
```powershell
# one-time: create a venv inside this project and install everything (app + bundled RAG service)
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"

# 1) the RAG service is bundled in rag_service/ (index already built in rag_service/data/regrag_real.db);
#    the web app starts it automatically. To run it by hand instead:
cd rag_service
$env:DATABASE_URL="sqlite:///./data/regrag_real.db"
..\.venv\Scripts\python -m uvicorn app.main:app --port 8000
# to rebuild the index from the PDFs in rag_service/corpus/raw:  python -m ingestion.reindex --reset --path corpus/raw
cd ..

# 2) analyse a call
$env:PYTHONPATH="src"
.\.venv\Scripts\python -m cac.run data\transcripts\call_001.txt --entity commercial_bank --call-date 2027-01-15
.\.venv\Scripts\python -m cac.run data\transcripts\call_001.txt --entity nbfc --call-date 2026-12-23 --offline

# tests / evaluation
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m evaluation.run_text_eval
```
`--review auto` auto-approves the human-review step (demo); `interactive` prompts per finding; `none` skips it.

## Key design rules
- A violation is only reported with an **in-force, validated rule** whose quote is verbatim in the RBI text
  (`tests/test_core.py::test_every_rule_quote_is_verbatim_in_source`).
- Rules not yet effective (e.g. the 2026 Second Amendment before 2027-01-01) give `needs_review` + notice.
- Rules are scoped by entity type (bank vs NBFC); withdrawn documents are excluded.
- No rule for a high-risk behaviour (e.g. OTP request) → routed to a human, never silently cleared.
- PII is masked before any external call.

## Data
`data/corpus_txt/` is extracted text of the real RBI PDFs (used to verify rule quotes; re-create with pypdf from
`rag_service/corpus/raw`). Transcripts/labels are synthetic and author-labelled.
