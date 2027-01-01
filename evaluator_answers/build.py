"""Build Project_evaluator_answers.md and .pdf from the question bank and source/answers_*.txt."""
import re, sys, subprocess, html
from pathlib import Path
import markdown
HERE = Path(__file__).parent
BANK = HERE.parent.parent / "Project evaluator question bank.md"
SECTIONS = {"B": "1. Business objective", "S": "2. System design", "D": "3. Data and modelling choices",
            "E": "4. Evaluation and quality", "P": "5. Production, security and cost", "I": "6. Impact, ownership and defence"}
ans = {}
for p in sorted((HERE / "source").glob("answers_*.txt")):
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            i, sc, a = ln.split("|", 2); ans[i] = (int(sc), a.strip())
# parse bank
rows, sec, sub, intro = [], None, None, {}
for ln in BANK.read_text(encoding="utf-8").splitlines():
    if ln.startswith("## "): sec = ln[3:]; sub = None
    elif ln.startswith("### "): sub = ln[4:]
    else:
        m = re.match(r"\| ([BSDEPI]\d+) \| (.*?) \| (.*) \|$", ln)
        if m: rows.append((sec, sub, m.group(1), m.group(2), m.group(3)))
missing = [r[2] for r in rows if r[2] not in ans]; extra = set(ans) - {r[2] for r in rows}
assert not missing and not extra, (missing, extra)
print("questions", len(rows))
def avg(xs): return sum(xs) / len(xs)
sec_scores = {s: avg([ans[r[2]][0] for r in rows if r[0] == s]) for s in dict.fromkeys(r[0] for r in rows)}
overall = avg([v[0] for v in ans.values()])
dist = {k: sum(1 for v in ans.values() if v[0] == k) for k in range(4)}
out = ["# Project evaluation: Sales-Call Compliance Agent", "",
"Answers to the *Project evaluator question bank* (600 questions), written from the project's own code, results and logs. Date: 2026-12-26.", "",
"**Project label (question I93): proof of concept.** One user, synthetic data, no production controls.", "",
"## How to read this", "",
"- Each answer states what the project actually did. Where something was not done, it says so (score 0 or 1) instead of guessing.",
"- **Self-score** uses the bank's own 0-3 guide: 0 no answer or nothing exists; 1 definitions or intent only; 2 a reasoned choice with some verifiable artefact; 3 trade-offs, numbers, a failure and a lesson, backed by data or tests.",
"- Evidence sits in `BASELINE_PERFORMANCE.md`, `PROJECT_LOG.md`, `evaluation/results/` and the 46 automated tests.",
"- Numbers come from small, synthetic data: 19 dev calls for compliance, 15 calls per speech condition, 26 rules for retrieval. The test split has never been run.", "",
"## Project snapshot", "",
"| Item | Value |", "| --- | --- |",
"| What it does | Audio or transcript in; diarised, PII-masked, rule-checked, cited verdict with risk score and human review out |",
"| Regulations covered | RBI (banks and NBFCs, recovery), TRAI TCCCPR and 1600/1601 directions, DPDP Act and Rules: 27 rules, 14 indexed documents, 906 chunks |",
"| Models | Groq Whisper large-v3-turbo (speech), SpeechBrain ECAPA with agglomerative clustering (speakers), gpt-oss-20b (roles, extraction), gpt-oss-120b (judge) |",
"| Retrieval | BM25 plus hashing embeddings, rank fusion, lexical reranker, then a follow-up query per missed rule |",
"| Speech results | WER 4.5% and DER 2.25% (English telephony, 15 calls); roles 15/15 |",
"| Retrieval results | Rule quote found at top 3: 1.00 (coverage), 0.96 (requirement); claim-mapped rules reaching the judge: 52% to 100% |",
"| Compliance results (19 dev calls) | Review queue precision 0.72, recall 1.00, F1 0.84; keyword-only F1 0.24; 3-class macro-F1 0.41 |",
"| Tests | 46 pass |", "",
"## Scorecard", "", "| Section | Self-score (average of 0-3) |", "| --- | --- |"]
for s, v in sec_scores.items(): out.append(f"| {s} | {v:.2f} |")
out += [f"| **All 600 questions** | **{overall:.2f}** |", "",
f"Answer counts by score: 3 = {dist[3]}, 2 = {dist[2]}, 1 = {dist[1]}, 0 = {dist[0]}.", "",
"**Strongest:** problem scoping and honest limits, speech and retrieval measurement, rulebook grounding with verified quotes, experiment records (including failed ones), the dev/test discipline.", "",
"**Weakest:** real users and business case (no evidence), production operations (persistence, security, monitoring, deployment, rollback), error-class analysis, and anything needing real calls or human-verified labels.", "",
"**Biggest single risk:** every compliance number comes from 19 synthetic dev calls whose labels are not human-verified, and precision (0.72) is not yet good enough to avoid reviewer overload.", ""]
cur_sec = cur_sub = None
for s, sb, i, q, ev in rows:
    if s != cur_sec: out += ["", f"## {s}", ""]; cur_sec = s; cur_sub = None
    if sb != cur_sub: out += [f"### {sb}", ""]; cur_sub = sb
    sc, a = ans[i]
    out += [f"**{i}. {q}**", "", f"{a}", "", f"*Strong evidence looks like: {ev}.* **Self-score: {sc}/3**", ""]
md = "\n".join(out)
(HERE / "Project_evaluator_answers.md").write_text(md, encoding="utf-8")
body = markdown.markdown(md, extensions=["tables"])
css = """body{font-family:Segoe UI,Arial,sans-serif;font-size:10.5pt;line-height:1.45;color:#1a1a1a;max-width:none}
h1{font-size:20pt;border-bottom:2px solid #333;padding-bottom:6px}h2{font-size:15pt;margin-top:26px;border-bottom:1px solid #bbb;page-break-before:auto}
h3{font-size:12pt;color:#234;margin-top:18px}p{margin:4px 0 6px}table{border-collapse:collapse;width:100%;margin:8px 0;font-size:9.5pt}
td,th{border:1px solid #bbb;padding:4px 7px;text-align:left;vertical-align:top}th{background:#eef1f5}em{color:#555}
p strong:first-child{color:#0b3d6b}@page{size:A4;margin:16mm 14mm}"""
page = HERE / "Project_evaluator_answers.html"
page.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Project evaluation</title><style>{css}</style></head><body>{body}</body></html>", encoding="utf-8")
edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
pdf = HERE / "Project_evaluator_answers.pdf"
import tempfile, time
pdf.unlink(missing_ok=True)
prof = tempfile.mkdtemp(prefix="edge_pdf_")
subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={prof}", f"--print-to-pdf={pdf}", page.as_uri()], timeout=240)
for _ in range(60):
    if pdf.exists() and pdf.stat().st_size > 10000: break
    time.sleep(1)
assert pdf.exists(), "PDF not created"
page.unlink()
import shutil; shutil.rmtree(prof, ignore_errors=True)
print("pdf bytes", pdf.stat().st_size)
print("scores", {k: round(v, 2) for k, v in sec_scores.items()}, "overall", round(overall, 2), dist)
