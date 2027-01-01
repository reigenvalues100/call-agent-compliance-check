/* Call Compliance Check - UI logic. Sections: helpers · navigation · health · check-a-call · regulations · benchmarks */
"use strict";

// ───────────────────────────── helpers ─────────────────────────────
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s === null || s === undefined ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const pct = (x, d) => (x === null || x === undefined ? "–" : (x * 100).toFixed(d === undefined ? 1 : d) + "%");
const f2 = (x) => (x === null || x === undefined ? "–" : Number(x).toFixed(2));

async function request(path, options) {
  const r = await fetch(path, options);
  let body = null;
  try { body = await r.json(); } catch (e) { /* non-JSON error body */ }
  if (!r.ok) {
    const detail = body && body.detail;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail || body || r.statusText));
  }
  return body;
}
const getJSON = (path) => request(path);
const postJSON = (path, data) => request(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
const postForm = (path, form) => request(path, { method: "POST", body: form });

/** Poll a background job until it finishes. onProgress receives {done,total,current}. */
async function waitForJob(jobId, onProgress) {
  for (;;) {
    const job = await getJSON("/api/jobs/" + jobId);
    if (onProgress) onProgress(job.progress);
    if (job.status === "done") return job.result;
    if (job.status === "error") throw new Error(job.error);
    await new Promise((resolve) => setTimeout(resolve, 1200));
  }
}

function toSeconds(ts) {
  const m = /^(\d+):(\d+)/.exec(ts || "");
  return m ? Number(m[1]) * 60 + Number(m[2]) : -1;
}

// ───────────────────────────── navigation ─────────────────────────────
document.querySelectorAll("#nav button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("on", b === btn));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("on", v.id === "view-" + btn.dataset.view));
    if (btn.dataset.view === "regs") loadRulebook();
  });
});

// ───────────────────────────── health indicator ─────────────────────────────
async function refreshHealth() {
  const el = $("health");
  try {
    const s = await getJSON("/api/status");
    const problems = [];
    if (!s.groq_key_present) problems.push("Groq API key missing");
    if (!s.rag.up) problems.push("regulations service offline (rules-only mode)");
    el.className = "health " + (problems.length ? "bad" : "ok");
    el.title = problems.length ? problems.join("; ") : "All services running";
    el.querySelector("span").textContent = problems.length ? "Attention" : "Ready";
  } catch (e) {
    el.className = "health bad"; el.querySelector("span").textContent = "Offline"; el.title = "Cannot reach the server";
  }
}

// ───────────────────────────── check a call ─────────────────────────────
const check = { source: "audio", file: null, lastResult: null, decisions: {} };
const VERDICT_LABEL = { NON_COMPLIANT: ["Non-compliant", "b-bad"], COMPLIANT: ["Compliant", "b-ok"], INSUFFICIENT_EVIDENCE: ["Needs review", "b-warn"] };
const FINDING_LABEL = { VIOLATION: ["Violation", "b-bad"], INSUFFICIENT_EVIDENCE: ["Unclear", "b-warn"], COMPLIANT: ["OK", "b-ok"] };
const ACTION_TEXT = { NO_ACTION: "No action needed", MANUAL_REVIEW: "Send for manual review", MANUAL_REVIEW_AND_ESCALATION: "Escalate to compliance" };

function setSource(source) {
  check.source = source;
  document.querySelectorAll("#source-seg button").forEach((b) => b.classList.toggle("on", b.dataset.source === source));
  $("in-audio").hidden = source !== "audio";
  $("in-text").hidden = source !== "transcript";
}
document.querySelectorAll("#source-seg button").forEach((b) => b.addEventListener("click", () => setSource(b.dataset.source)));

// file picker + drag-and-drop (a chosen file and a sample are mutually exclusive)
function setFile(file) {
  check.file = file;
  $("drop").classList.toggle("has-file", !!file);
  $("drop-title").textContent = file ? file.name : "Drop an audio file here, or click to browse";
  $("drop-sub").textContent = file ? (file.size / 1048576).toFixed(1) + " MB · click to change" : "WAV, MP3, M4A, FLAC, OGG · up to 24 MB · two speakers";
  if (file) $("sample-audio").value = "";
}
$("file").addEventListener("change", (e) => setFile(e.target.files[0] || null));
$("sample-audio").addEventListener("change", () => { if ($("sample-audio").value) { setFile(null); $("file").value = ""; } });
["dragover", "dragenter"].forEach((ev) => $("drop").addEventListener(ev, (e) => { e.preventDefault(); $("drop").classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => $("drop").addEventListener(ev, () => $("drop").classList.remove("over")));
$("drop").addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]); });

async function loadSamples() {
  const [audio, calls] = await Promise.all([getJSON("/api/speech/calls"), getJSON("/api/agent/calls")]);
  $("sample-audio").innerHTML = '<option value="">Choose a sample call…</option>' + audio.filter((c) => c.has_telephony)
    .map((c) => `<option value="${esc(c.call_id)}">${esc(c.call_id)} · ${esc(c.language || "")} · ${Math.round(c.duration_s || 0)} s</option>`).join("");
  $("sample-text").innerHTML = '<option value="">Choose a sample transcript…</option>' + calls
    .map((c) => `<option value="${esc(c.call_id)}">${esc(c.call_id)} · ${esc(c.product)} · ${esc(c.language)}</option>`).join("");
}
$("sample-text").addEventListener("change", async () => {
  const id = $("sample-text").value;
  if (!id) return;
  const call = await getJSON("/api/agent/call/" + id);
  $("transcript").value = call.transcript;
  $("entity").value = call.entity;
});

// run
function renderSteps(names, activeIndex) {
  $("steps").hidden = false;
  $("steps").innerHTML = names.map((n, i) => `<li class="${i < activeIndex ? "done" : i === activeIndex ? "active" : ""}">${esc(n)}</li>`).join("");
}

function buildRequestForm() {
  const form = new FormData();
  const sampleAudio = $("sample-audio").value;
  if (check.source === "transcript") {
    form.append("source", "transcript");
    form.append("transcript", $("transcript").value);
  } else if (check.file) {
    form.append("source", "audio_upload");
    form.append("file", check.file);
  } else if (sampleAudio) {
    form.append("source", "audio_sample");
    form.append("sample_id", sampleAudio);
  } else {
    throw new Error("Add an audio file or choose a sample call first.");
  }
  form.append("entity", $("entity").value);
  form.append("call_date", $("call-date").value);
  form.append("language", $("language").value);
  form.append("use_llm", $("use-llm").checked ? "true" : "false");
  return form;
}

async function runCheck() {
  $("error").hidden = true; $("result").hidden = true; $("review").hidden = true;
  $("run").disabled = true; $("run-msg").textContent = "";
  try {
    const started = await postForm("/api/pipeline/run", buildRequestForm());
    const steps = started.steps;
    renderSteps(steps, 0);
    const result = await waitForJob(started.job_id, (p) => {
      const idx = steps.indexOf(p.current);
      renderSteps(steps, idx < 0 ? 0 : idx);
    });
    renderSteps(steps, steps.length);
    check.lastResult = result;
    renderResult(result);
  } catch (e) {
    $("error").textContent = e.message; $("error").hidden = false; $("steps").hidden = true;
  } finally {
    $("run").disabled = false;
  }
}
$("run").addEventListener("click", runCheck);

// result rendering
function renderResult(result) {
  const analysis = result.analysis, s = analysis.structured;
  $("result").hidden = false;
  const verdict = VERDICT_LABEL[s.overall_status];
  const awaiting = analysis.status === "awaiting_review";
  $("verdict").innerHTML = `
    <div><span class="badge ${verdict[1]}">${verdict[0]}${awaiting ? " (provisional)" : ""}</span></div>
    <div class="stat"><b>${Math.round(s.risk_score)}<small class="muted"> / 100</small></b><span>Risk score · ${esc(s.risk_band)}</span></div>
    <div class="stat"><b>${esc(ACTION_TEXT[s.recommended_action] || s.recommended_action)}</b><span>Recommended action</span></div>
    <div class="stat"><b>${s.annotations.filter((a) => a.verdict === "VIOLATION").length}</b><span>Violations</span></div>`;
  renderReview(analysis);
  renderConversation(result.transcript_text, s.annotations);
  renderFindings(s.annotations);
  renderDetails(result);
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderConversation(text, annotations) {
  const flags = {};
  annotations.forEach((a) => {
    if (a.verdict === "COMPLIANT") return;
    const sec = toSeconds(a.timestamp);
    flags[sec] = flags[sec] === "bad" ? "bad" : (a.verdict === "VIOLATION" ? "bad" : "warn");
  });
  const rows = text.split("\n").map((line) => {
    const m = /^\[(\d+:\d+)\]\s*(\w+)\s*:\s*(.*)$/.exec(line.trim());
    return m ? { ts: m[1], who: m[2].toLowerCase(), text: m[3] } : null;
  }).filter(Boolean);
  $("convo").innerHTML = rows.length ? rows.map((r) => {
    const flag = flags[toSeconds(r.ts)];
    return `<div class="turn ${r.who === "agent" ? "agent" : ""} ${flag ? "flag-" + flag : ""}" data-sec="${toSeconds(r.ts)}">
      <div class="who">${esc(r.who)} · ${esc(r.ts)}</div>${esc(r.text)}</div>`;
  }).join("") : `<div class="empty">${esc(text) || "No transcript"}</div>`;
}

function renderFindings(annotations) {
  const order = { VIOLATION: 0, INSUFFICIENT_EVIDENCE: 1, COMPLIANT: 2 };
  const sorted = annotations.slice().sort((a, b) => order[a.verdict] - order[b.verdict]);
  const issues = sorted.filter((a) => a.verdict !== "COMPLIANT"), ok = sorted.filter((a) => a.verdict === "COMPLIANT");
  const card = (a) => {
    const [label, cls] = FINDING_LABEL[a.verdict];
    return `<div class="finding" data-sec="${toSeconds(a.timestamp)}">
      <div class="head"><span class="badge ${cls}">${label}</span><span class="cat">${esc(a.category.replace(/_/g, " "))}</span>
        <span class="ts">${esc(a.timestamp)}</span><span class="muted small">${esc(a.severity.toLowerCase())}</span></div>
      <div class="quote">“${esc(a.evidence)}”</div>
      <div>${esc(a.reason)}</div>
      <div class="ref">${a.regulatory_reference.length ? esc(a.regulatory_reference.join(" · ")) : "No specific RBI paragraph mapped"}</div>
    </div>`;
  };
  $("finding-count").textContent = `(${issues.length} issue${issues.length === 1 ? "" : "s"})`;
  $("findings").innerHTML = (issues.length ? issues.map(card).join("") : '<div class="empty">No issues found.</div>')
    + (ok.length ? `<details style="margin-top:12px"><summary class="muted">${ok.length} passed check${ok.length === 1 ? "" : "s"}</summary>${ok.map(card).join("")}</details>` : "");
  $("findings").querySelectorAll(".finding").forEach((el) => el.addEventListener("click", () => {
    const turn = document.querySelector(`.turn[data-sec="${el.dataset.sec}"]`);
    if (!turn) return;
    turn.scrollIntoView({ behavior: "smooth", block: "center" });
    turn.classList.remove("pulse"); void turn.offsetWidth; turn.classList.add("pulse");
  }));
}

function renderDetails(result) {
  const sp = result.speech, run = result.analysis.structured.run || {};
  const rows = [];
  if (sp) {
    rows.push(["Transcription", `${sp.asr.model} · ${sp.asr.seconds}s${sp.asr.cached ? " (cached)" : ""}`]);
    if (sp.diarizer) rows.push(["Speaker detection", `${sp.diarizer.name} · ${sp.diarizer.seconds}s`]);
    if (sp.roles) rows.push(["Who is the agent", `${sp.roles.method}${sp.roles.reason ? " – " + sp.roles.reason : ""}`]);
    if (sp.wer !== undefined) rows.push(["Accuracy vs reference (sample only)",
      `WER ${pct(sp.wer)} · CER ${pct(sp.cer)} · DER ${pct(sp.der)} · agent identified ${sp.roles && sp.roles.correct ? "correctly" : "incorrectly"}`]);
  }
  rows.push(["Analysis", result.options && result.options.use_llm ? "Groq AI with keyword-rule guardrails" : "keyword rules only"]);
  if (run.llm_error) rows.push(["AI fallback", run.llm_error]);
  const warn = (result.warnings || []).map((w) => `<div class="alert bad" style="margin-top:8px">${esc(w)}</div>`).join("");
  $("details").innerHTML = warn + `<table>${rows.map((r) => `<tr><th>${esc(r[0])}</th><td>${esc(r[1])}</td></tr>`).join("")}</table>
    <p class="muted small" style="margin-top:12px">Raw JSON</p><pre>${esc(JSON.stringify(result.analysis.structured, null, 2))}</pre>`;
}

// human review (only when the agent is unsure about a finding)
function renderReview(analysis) {
  const box = $("review");
  check.decisions = {};
  if (analysis.status !== "awaiting_review") { box.hidden = true; return; }
  box.hidden = false;
  box.innerHTML = `<h2>${analysis.pending.length} finding${analysis.pending.length === 1 ? "" : "s"} need your decision</h2>
    <p class="muted small" style="margin-top:-6px">The AI was unsure. Confirm real issues and dismiss false alarms, then finish.</p>
    ${analysis.pending.map((p) => `<div class="item"><div><b>${esc(p.claim_type.replace(/_/g, " "))}</b> <span class="muted small">${esc(p.ts)}</span>
        <div class="small">“${esc(p.claim_text)}”</div></div>
        <div><button class="btn sm" data-id="${esc(p.claim_id)}" data-action="approve">Confirm issue</button>
        <button class="btn sm" data-id="${esc(p.claim_id)}" data-action="reject">Dismiss</button></div></div>`).join("")}
    <div class="actions"><button class="btn primary" id="review-done">Finish review</button></div>`;
  box.querySelectorAll("button[data-id]").forEach((b) => b.addEventListener("click", () => {
    check.decisions[b.dataset.id] = { action: b.dataset.action, note: "" };
    box.querySelectorAll(`button[data-id="${b.dataset.id}"]`).forEach((x) => x.classList.remove("on-ok", "on-bad"));
    b.classList.add(b.dataset.action === "approve" ? "on-bad" : "on-ok");
  }));
  $("review-done").addEventListener("click", finishReview);
}

async function finishReview() {
  const analysis = check.lastResult.analysis;
  const decisions = {};
  analysis.pending.forEach((p) => { decisions[p.claim_id] = check.decisions[p.claim_id] || { action: "approve", note: "" }; });
  try {
    const final = await postJSON("/api/agent/review", { thread_id: analysis.thread_id, decisions: decisions });
    check.lastResult.analysis = final;
    renderResult(check.lastResult);
  } catch (e) {
    $("error").textContent = e.message; $("error").hidden = false;
  }
}

// ───────────────────────────── regulations ─────────────────────────────
async function searchRegulations() {
  const query = $("q").value.trim();
  if (query.length < 2) return;
  const mode = document.querySelector('input[name="qmode"]:checked').value;
  $("regs-out").innerHTML = '<div class="card muted">Searching…</div>';
  try {
    const entity = $("entity").value;
    const data = await postJSON("/api/rag/" + mode, { query: query, top_k: 6, entity: entity });
    $("regs-out").innerHTML = mode === "answer" ? renderAnswer(data) : renderHits(data.results);
  } catch (e) {
    $("regs-out").innerHTML = `<div class="alert bad">${esc(e.message)}</div>`;
  }
}
function renderHits(results) {
  if (!results.length) return '<div class="card muted">No matching passages.</div>';
  return '<div class="card">' + results.map((r) => {
    const g = r.governance || {};
    const tag = g.status && g.status !== "active" && g.status !== "unknown" ? ` <span class="badge b-warn">${esc(g.status)}</span>` : "";
    return `<div class="hit"><div class="doc">${esc(r.title || r.doc_number)}${tag}</div>
      <div class="muted small">${esc(r.doc_number)}${r.section_ref ? " · " + esc(r.section_ref) : ""}</div><p>${esc((r.text || r.snippet || "").slice(0, 700))}</p></div>`;
  }).join("") + "</div>";
}
function renderAnswer(a) {
  return `<div class="card"><p style="white-space:pre-wrap;margin-top:0">${esc(a.answer)}</p>
    ${a.citations.map((c) => `<div class="hit"><div class="doc">[${c.n}] ${esc(c.doc_number)} <span class="muted small">${esc(c.section_ref || "")}</span></div><p>${esc(c.snippet)}</p></div>`).join("")}</div>`;
}
$("q-search").addEventListener("click", searchRegulations);
$("q").addEventListener("keydown", (e) => { if (e.key === "Enter") searchRegulations(); });

let rulebookLoaded = false;
async function loadRulebook() {
  if (rulebookLoaded) return;
  const data = await getJSON("/api/rag/rules");
  rulebookLoaded = true;
  $("rulebook").innerHTML = `<table><tr><th>Rule</th><th>Requirement</th><th>Applies to</th><th>Effective</th></tr>` + data.rules.map((r) => `
    <tr><td>${esc(r.rule_id)}<div class="muted small">${esc(r.doc_number)} · ${esc(r.paragraph)}</div></td><td>${esc(r.requirement)}</td>
    <td>${esc(r.applicability.join(", "))}</td><td>${esc(r.effective_from)}${r.in_force ? "" : ' <span class="badge b-warn">not yet</span>'}</td></tr>`).join("") + "</table>";
}

// ───────────────────────────── benchmarks ─────────────────────────────
function tiles(items) {
  return '<div class="tiles">' + items.map((i) => `<div class="tile"><b>${i[1]}</b><span>${esc(i[0])}</span></div>`).join("") + "</div>";
}
async function runBenchmark(button, out, start, render) {
  button.disabled = true; out.innerHTML = '<div class="progress-line">Starting…</div>';
  try {
    const job = await start();
    const result = await waitForJob(job.job_id, (p) => {
      out.innerHTML = `<div class="progress-line">Running… ${p.done}/${p.total || "?"} ${esc(p.current)}</div>`;
    });
    out.innerHTML = render(result);
  } catch (e) {
    out.innerHTML = `<div class="alert bad" style="margin-top:12px">${esc(e.message)}</div>`;
  } finally { button.disabled = false; }
}

$("b-speech").addEventListener("click", () => runBenchmark($("b-speech"), $("b-speech-out"),
  () => postJSON("/api/speech/batch", { variant: $("b-variant").value, diarizer: $("b-diar").value, english_only: true, limit: Number($("b-limit").value) }),
  (r) => tiles([["Word error (WER)", pct(r.mean.wer)], ["Character error (CER)", pct(r.mean.cer)], ["Speaker error (DER)", pct(r.mean.der)],
                ["Agent identified", r.role_accuracy === null ? "–" : pct(r.role_accuracy, 0)], ["Calls", r.n]])
    + `<table><tr><th>Call</th><th>Format</th><th class="num">WER</th><th class="num">CER</th><th class="num">DER</th><th>Agent found</th></tr>`
    + r.rows.map((x) => `<tr><td>${esc(x.call_id)}</td><td>${esc(x.format)}</td><td class="num">${pct(x.wer)}</td><td class="num">${pct(x.cer)}</td>
        <td class="num">${pct(x.der)}</td><td>${x.role_correct === null ? "–" : x.role_correct ? "yes" : "no"}</td></tr>`).join("") + "</table>"
    + (r.errors.length ? `<div class="alert bad" style="margin-top:12px">${r.errors.length} call(s) failed: ${esc(r.errors[0].error)}</div>` : "")
    + `<p class="muted small">${esc(r.note)}</p>`));

$("b-comp").addEventListener("click", () => runBenchmark($("b-comp"), $("b-comp-out"),
  () => postJSON("/api/agent/eval", { split: $("b-split").value, use_llm: $("b-llm").value === "1" }),
  (r) => {
    const m = r.metrics.ALL;
    if (!m) return '<div class="alert bad">No results</div>';
    const q = m.binary_review_queue, n = m.binary_non_compliant_strict;
    return tiles([["Calls", m.calls], ["Accuracy", pct(m.accuracy)], ["Macro F1", f2(m.macro_f1)],
                  ["Violations: precision", f2(n.precision)], ["Violations: recall", f2(n.recall)], ["Violations: F1", f2(n.f1)],
                  ["Review queue F1", f2(q.f1)]])
      + `<table><tr><th>Class</th><th class="num">Precision</th><th class="num">Recall</th><th class="num">F1</th><th class="num">Calls</th></tr>`
      + Object.keys(m.per_class).map((c) => `<tr><td>${esc(c)}</td><td class="num">${f2(m.per_class[c].precision)}</td><td class="num">${f2(m.per_class[c].recall)}</td>
          <td class="num">${f2(m.per_class[c].f1)}</td><td class="num">${m.per_class[c].support}</td></tr>`).join("") + "</table>"
      + `<p class="muted small">${esc(r.caveats.join(" "))}</p>`;
  }));

// ───────────────────────────── start ─────────────────────────────
refreshHealth();
setInterval(refreshHealth, 30000);
loadSamples().catch((e) => { $("run-msg").textContent = "Could not load samples: " + e.message; });
