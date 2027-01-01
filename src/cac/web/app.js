/* ComplianceIQ — Interactive Speech, RBI RAG & LangGraph Compliance UI */
"use strict";

// ───────────────────────────── helpers ─────────────────────────────
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s === null || s === undefined ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const pct = (x, d) => (x === null || x === undefined ? "–" : (x * 100).toFixed(d === undefined ? 1 : d) + "%");
const f2 = (x) => (x === null || x === undefined ? "–" : Number(x).toFixed(2));
const f3 = (x) => (x === null || x === undefined ? "–" : Number(x).toFixed(3));

async function request(path, options) {
  const r = await fetch(path, options);
  let body = null;
  try { body = await r.json(); } catch (e) { body = null; }
  if (!r.ok) {
    const detail = body && body.detail;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail || body || r.statusText));
  }
  return body;
}
const getJSON = (path) => request(path);
const postJSON = (path, data) => request(path, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});
const postForm = (path, form) => request(path, { method: "POST", body: form });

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
  return m ? Number(m[1]) * 60 + Number(m[2]) : 0;
}

function fmtSec(sec) {
  const s = Math.max(0, Math.round(sec));
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return mm + ":" + ss;
}

// ───────────────────────────── verified baseline data ─────────────────────────────
const BASELINE = {
  speech: {
    telephony: { wer: 0.045, cer: 0.022, der: 0.0225, roleAcc: 1.0, roleN: 15, heldOutWer: 0.051 },
    clean: { wer: 0.030, cer: 0.0105, der: 0.027, roleAcc: 0.933, roleN: 15, heldOutWer: 0.034 },
    mfccBaselineDer: 0.158,
    codecs: [
      { label: "A-law 8k", n: 2, wer: 0.027, der: 0.011 },
      { label: "MP3 48k", n: 3, wer: 0.027, der: 0.025 },
      { label: "Opus 20k", n: 4, wer: 0.037, der: 0.032 },
      { label: "mu-law 8k", n: 3, wer: 0.048, der: 0.016 },
      { label: "MP3 32k", n: 3, wer: 0.083, der: 0.021 },
    ],
    calls: [
      { call_id: "CALL_00001", fmt: "pstn_8k_mulaw", wer: 0.0225, cer: 0.0174, der: 0.0227, role_ok: true, turns: 27 },
      { call_id: "CALL_00003", fmt: "archive_mp3_48k", wer: 0.0145, cer: 0.0096, der: 0.0223, role_ok: true, turns: 11 },
      { call_id: "CALL_00004", fmt: "voip_opus_20k", wer: 0.0082, cer: 0.0073, der: 0.0496, role_ok: true, turns: 7 },
      { call_id: "CALL_00006", fmt: "pstn_8k_mulaw", wer: 0.0864, cer: 0.0497, der: 0.0132, role_ok: true, turns: 5 },
      { call_id: "CALL_00008", fmt: "archive_mp3_48k", wer: 0.0235, cer: 0.0, der: 0.0227, role_ok: true, turns: 5 },
      { call_id: "CALL_00009", fmt: "voip_opus_20k", wer: 0.0253, cer: 0.0207, der: 0.0213, role_ok: true, turns: 5 },
      { call_id: "CALL_00011", fmt: "pstn_8k_mulaw", wer: 0.0339, cer: 0.0215, der: 0.0131, role_ok: true, turns: 5 },
      { call_id: "CALL_00012", fmt: "archive_mp3_32k", wer: 0.0656, cer: 0.0528, der: 0.0199, role_ok: true, turns: 5 },
      { call_id: "CALL_00014", fmt: "voip_opus_20k", wer: 0.0758, cer: 0.0245, der: 0.0182, role_ok: true, turns: 5 },
      { call_id: "CALL_00015", fmt: "pstn_8k_alaw", wer: 0.0282, cer: 0.0254, der: 0.0020, role_ok: true, turns: 5 },
      { call_id: "CALL_00017", fmt: "archive_mp3_32k", wer: 0.1286, cer: 0.0429, der: 0.0126, role_ok: true, turns: 5 },
      { call_id: "CALL_00019", fmt: "voip_opus_20k", wer: 0.0370, cer: 0.0085, der: 0.0390, role_ok: true, turns: 7 },
      { call_id: "CALL_00020", fmt: "pstn_8k_alaw", wer: 0.0256, cer: 0.0, der: 0.0209, role_ok: true, turns: 5 },
      { call_id: "CALL_00022", fmt: "archive_mp3_32k", wer: 0.0556, cer: 0.0530, der: 0.0292, role_ok: true, turns: 5 },
      { call_id: "CALL_00023", fmt: "archive_mp3_48k", wer: 0.0417, cer: 0.0, der: 0.0305, role_ok: true, turns: 5 },
    ],
  },
  rag: {
    mrrDoc: 0.881,
    faithfulness: 0.862,
    uncitedClaims: 0,
    invalidCitations: 0,
    docHit: [0.786, 1.0, 1.0],
    paraHit: [0.286, 0.429, 0.429],
    modes: [
      { mode: "BM25", ndcg: 0.922, mrr: 0.898, latencyMs: 59 },
      { mode: "Dense", ndcg: 0.928, mrr: 0.943, latencyMs: 0.8 },
      { mode: "Hybrid RRF", ndcg: 0.945, mrr: 0.936, latencyMs: 1 },
      { mode: "Hybrid+Rerank", ndcg: 0.920, mrr: 0.896, latencyMs: 4 },
    ],
    perRule: [
      { rule_id: "RBI_CB_AM2_85G", doc_rank: 1, para_rank: 1 },
      { rule_id: "RBI_CB_AM2_85L", doc_rank: 1, para_rank: 1 },
      { rule_id: "RBI_CB_AM2_85N_1", doc_rank: 1, para_rank: null },
      { rule_id: "RBI_CB_AM2_85N_4", doc_rank: 1, para_rank: null },
      { rule_id: "RBI_CB_AM2_85N_9", doc_rank: 1, para_rank: null },
      { rule_id: "RBI_CB_AM2_85N_10", doc_rank: 1, para_rank: null },
      { rule_id: "RBI_CB_AM2_85O", doc_rank: 1, para_rank: 1 },
      { rule_id: "RBI_CB_AM2_85V", doc_rank: 1, para_rank: 2 },
      { rule_id: "RBI_CB_AM2_85W", doc_rank: 1, para_rank: 1 },
      { rule_id: "RBI_CB_RBC25_348_1", doc_rank: 3, para_rank: null },
      { rule_id: "RBI_CB_RBC25_348_5", doc_rank: 2, para_rank: null },
      { rule_id: "RBI_NBFC_RBC25_29_1", doc_rank: 1, para_rank: null },
      { rule_id: "RBI_NBFC_RBC25_29_5", doc_rank: 1, para_rank: null },
      { rule_id: "RBI_NBFC_RBC25_98", doc_rank: 2, para_rank: 2 },
    ],
  },
  agent: {
    accuracy: 0.684,
    macroF1: 0.41,
    strictViolF1: 0.89,
    reviewQueueF1: 0.929,
    turnRecall: 0.684,
    rulesF1All: 0.235,
    promptTokens: 17054,
    completionTokens: 5929,
    callsDev: 19,
    llmErrors: 0,
    throttleWaitS: 293.3,
    binaryConfusion: { tp: 13, fp: 2, fn: 0, tn: 4 },
    compare: [
      { label: "ALL Calls", rulesF1: 0.235, llmF1: 0.929 },
      { label: "English", rulesF1: 0.400, llmF1: 0.857 },
      { label: "Hinglish", rulesF1: 0.000, llmF1: 1.000 },
    ],
    perClass: [
      { cls: "NON_COMPLIANT", p: 0.86, r: 0.92, f1: 0.89, n: 13 },
      { cls: "COMPLIANT", p: 0.25, r: 0.50, f1: 0.33, n: 2 },
      { cls: "INSUFFICIENT", p: 0.00, r: 0.00, f1: 0.00, n: 4 },
    ],
  },
};

const DEMO_RESULT = {
  source: "demo",
  transcript_text: [
    "[00:00] Agent: Hello, sir. Am I speaking with Amit Sharma?",
    "[00:05] Customer: Yes. Who is calling?",
    "[00:08] Agent: Sir, I am Rahul calling from the RBI-approved loan department. Your Rs. 5 lakh loan has already been approved.",
    "[00:26] Customer: Okay. But I haven't applied for any loan.",
    "[00:30] Agent: This is a special pre-approved offer. If you don't accept today, your eligibility will expire.",
    "[00:40] Customer: What is the interest rate and additional charges?",
    "[00:49] Agent: Only 9% per annum. Nothing significant on charges, sir. We will explain everything after approval.",
    "[00:59] Customer: I don't want insurance. I only need the loan.",
    "[01:04] Agent: Sir, insurance is compulsory. Without the insurance policy, the loan cannot be disbursed. It is just Rs. 15,000, adjusted in your loan amount.",
    "[01:23] Customer: I need to think about it.",
    "[01:26] Agent: If you don't confirm now, your credit score may be affected and the offer could be cancelled.",
    "[01:34] Customer: I am not comfortable sharing my details.",
    "[01:37] Agent: Sir, just tell me your OTP. I will complete the process for verification.",
    "[01:51] Customer: No. I don't want this loan. Please don't call me again.",
    "[01:58] Agent: I have already initiated your application. You cannot cancel it now, and our insurance department may contact you separately.",
  ].join("\n"),
  speech: {
    asr: { model: "whisper-large-v3-turbo", seconds: 0.04, cached: true },
    diarizer: { name: "ecapa-agglomerative", seconds: 42.1 },
    roles: { method: "llm", reason: "SPK0 initiates loan offer and solicits OTP; SPK1 responds as customer." },
    wer: 0.023,
    cer: 0.017,
    der: 0.023,
  },
  options: { use_llm: true, entity: "commercial_bank", call_date: "2027-01-15" },
  warnings: ["Demo preview loaded locally — click 'Check compliance' with an audio file or transcript to run the live backend pipeline."],
  analysis: {
    status: "complete",
    thread_id: "demo-call-00001",
    pending: [],
    structured: {
      call_id: "CALL_00001_DEMO",
      call_date: "2027-01-15",
      entity_type: "commercial_bank",
      overall_status: "NON_COMPLIANT",
      risk_score: 96,
      risk_band: "critical",
      recommended_action: "MANUAL_REVIEW_AND_ESCALATION",
      hitl: { required: true, awaiting_review: false, pending: [], decisions: [] },
      annotations: [
        {
          timestamp: "00:08",
          category: "agent_identity_misrepresentation",
          verdict: "VIOLATION",
          severity: "CRITICAL",
          confidence: 0.98,
          evidence: "Sir, I am Rahul calling from the RBI-approved loan department. Your Rs. 5 lakh loan has already been approved.",
          reason: "Falsely implies regulatory affiliation with RBI and claims pre-sanction approval without customer application.",
          regulatory_reference: ["RBI/2026-27/115 · 85O", "RBI/2026-27/115 · 85N(10)"],
          rule_ids: ["RBI_CB_AM2_85O", "RBI_CB_AM2_85N_10"],
        },
        {
          timestamp: "00:30",
          category: "false_urgency_coercion",
          verdict: "VIOLATION",
          severity: "HIGH",
          confidence: 0.95,
          evidence: "If you don't accept today, your eligibility will expire.",
          reason: "Creates artificial time pressure to rush the borrower into consenting without reviewing terms.",
          regulatory_reference: ["RBI/2026-27/115 · 85N(9)"],
          rule_ids: ["RBI_CB_AM2_85N_9"],
        },
        {
          timestamp: "00:49",
          category: "fee_concealment",
          verdict: "VIOLATION",
          severity: "HIGH",
          confidence: 0.93,
          evidence: "Nothing significant on charges, sir. We will explain everything after approval.",
          reason: "Withholds upfront disclosure of fees, charges, and KFS contents prior to contract execution.",
          regulatory_reference: ["RBI/2026-27/115 · 85N(1)", "RBI/DOR/2025-26/170 · 348(1)"],
          rule_ids: ["RBI_CB_AM2_85N_1", "RBI_CB_RBC25_348_1"],
        },
        {
          timestamp: "01:04",
          category: "compulsory_bundling",
          verdict: "VIOLATION",
          severity: "CRITICAL",
          confidence: 0.99,
          evidence: "Sir, insurance is compulsory. Without the insurance policy, the loan cannot be disbursed. It is just Rs. 15,000, adjusted in your loan amount.",
          reason: "Forces optional third-party insurance as a precondition and proposes funding it out of loan proceeds without explicit consent.",
          regulatory_reference: ["RBI/2026-27/115 · 85V", "RBI/2026-27/115 · 85W"],
          rule_ids: ["RBI_CB_AM2_85V", "RBI_CB_AM2_85W"],
        },
        {
          timestamp: "01:26",
          category: "credit_score_coercion",
          verdict: "VIOLATION",
          severity: "CRITICAL",
          confidence: 0.97,
          evidence: "If you don't confirm now, your credit score may be affected and the offer could be cancelled.",
          reason: "Uses misleading threat of credit-score damage to coerce purchase.",
          regulatory_reference: ["RBI/2026-27/115 · 85N(9)"],
          rule_ids: ["RBI_CB_AM2_85N_9"],
        },
        {
          timestamp: "01:37",
          category: "otp_credential_solicitation",
          verdict: "INSUFFICIENT_EVIDENCE",
          severity: "CRITICAL",
          confidence: 0.91,
          evidence: "Sir, just tell me your OTP. I will complete the process for verification.",
          reason: "Severe security red flag. No RBI rulebook clause mapped directly in this subset; verify against bank authentication & cyber policy.",
          regulatory_reference: [],
          rule_ids: [],
        },
        {
          timestamp: "01:58",
          category: "ignoring_dnd_and_refusal",
          verdict: "VIOLATION",
          severity: "HIGH",
          confidence: 0.94,
          evidence: "You cannot cancel it now, and our insurance department may contact you separately.",
          reason: "Ignores explicit opt-out and claims unauthorized promotional follow-up.",
          regulatory_reference: ["RBI/2026-27/115 · 85L", "RBI/2026-27/115 · 85G"],
          rule_ids: ["RBI_CB_AM2_85L", "RBI_CB_AM2_85G"],
        },
      ],
      summary: {
        turns: 15,
        claims: 7,
        pii_items_masked: 1,
        disclaimer: "Demo decision-support output only; not legal advice.",
      },
      run: {
        timings_ms: { mask_pii: 1.2, rag_retrieve: 48.0, llm_analyze: 812.4, judge: 3.1, score: 0.2 },
        llm: {
          model: "openai/gpt-oss-120b",
          raw_findings: 7,
          kept: 7,
          dropped: { bad_turn: 0, not_agent: 0, quote_not_found: 0 },
          usage: { calls: 4, cache_hits: 1, prompt_tokens: 4120, completion_tokens: 790, throttle_wait_s: 0 },
        },
      },
    },
  },
};

// Fallback metadata for rule drawer if backend isn't running
const LOCAL_RULES_FALLBACK = {
  RBI_CB_AM2_85G: { doc_number: "RBI/2026-27/115", paragraph: "85G", requirement: "Products/services may be offered or sold only with the customer's explicit consent.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "HIGH" },
  RBI_CB_AM2_85L: { doc_number: "RBI/2026-27/115", paragraph: "85L", requirement: "Promotional communication only if the customer has given explicit consent to receive it.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "HIGH" },
  RBI_CB_AM2_85N_1: { doc_number: "RBI/2026-27/115", paragraph: "85N(1)", requirement: "Employees/DSAs/DMAs must make upfront disclosure of fees/charges and interest rate while marketing or selling.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "HIGH" },
  RBI_CB_AM2_85N_4: { doc_number: "RBI/2026-27/115", paragraph: "85N(4)", requirement: "Telephonic contact normally only between 09:00 and 19:00 unless the customer expressly requests otherwise.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "MEDIUM" },
  RBI_CB_AM2_85N_9: { doc_number: "RBI/2026-27/115", paragraph: "85N(9)", requirement: "Do not mislead or coerce the customer in the purchase of any product or service.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "CRITICAL" },
  RBI_CB_AM2_85N_10: { doc_number: "RBI/2026-27/115", paragraph: "85N(10)", requirement: "Do not make any false or unauthorised commitment on behalf of the bank.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "HIGH" },
  RBI_CB_AM2_85O: { doc_number: "RBI/2026-27/115", paragraph: "85O", requirement: "DSAs/DMAs must not mislead about their organisation's name or falsely represent themselves as bank employees.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "CRITICAL" },
  RBI_CB_AM2_85V: { doc_number: "RBI/2026-27/115", paragraph: "85V", requirement: "No compulsory bundling of any third-party product/service with the bank's own product/service.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "CRITICAL" },
  RBI_CB_AM2_85W: { doc_number: "RBI/2026-27/115", paragraph: "85W", requirement: "Do not fund the purchase of a product/service out of the sanctioned loan without explicit consent.", applicability: ["commercial_bank"], effective_from: "2027-01-01", severity: "CRITICAL" },
  RBI_CB_RBC25_348_1: { doc_number: "RBI/DOR/2025-26/170", paragraph: "348(1)", requirement: "KFS must be provided before executing the loan contract; contents explained and acknowledgement obtained.", applicability: ["commercial_bank"], effective_from: "2024-10-01", severity: "HIGH" },
};

// ───────────────────────────── navigation ─────────────────────────────
document.querySelectorAll("#nav button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("on", b === btn));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("on", v.id === "view-" + btn.dataset.view));
    if (btn.dataset.view === "regs") loadRulebook();
    if (btn.dataset.view === "bench") renderDashboard();
  });
});

// ───────────────────────────── health indicator ─────────────────────────────
async function refreshHealth() {
  const el = $("health");
  const chips = $("service-chips");
  try {
    const s = await getJSON("/api/status");
    const problems = [];
    if (!s.groq_key_present) problems.push("Groq API key missing");
    if (!s.rag.up) problems.push("RAG service offline");
    el.className = "health " + (problems.length ? "bad" : "ok");
    el.title = problems.length ? problems.join("; ") : "All services running";
    el.querySelector("span").textContent = problems.length ? "Attention" : "Ready";
    chips.innerHTML = [
      `<span class="mini-chip ${s.groq_key_present ? "ok" : "warn"}">Groq</span>`,
      `<span class="mini-chip ${s.rag.up ? "ok" : "warn"}">RAG</span>`,
      `<span class="mini-chip ok">${esc(String(s.rulebook_rules || 14))} Rules</span>`,
    ].join("");
  } catch (e) {
    el.className = "health bad";
    el.querySelector("span").textContent = "Offline";
    el.title = "Backend not reachable — Preview Demo & Baseline Evals still work";
    chips.innerHTML = '<span class="mini-chip warn">Preview Mode</span>';
  }
}

// ───────────────────────────── check a call ─────────────────────────────
const check = {
  source: "audio",
  file: null,
  audioUrl: null,
  lastResult: null,
  decisions: {},
  convoFilter: "all",
  findingFilter: "all",
  ruleCache: {},
};

const VERDICT_META = {
  NON_COMPLIANT: { label: "Non-Compliant", cls: "b-bad", vcls: "v-bad", color: "#dc2626" },
  COMPLIANT: { label: "Compliant", cls: "b-ok", vcls: "v-ok", color: "#10b981" },
  INSUFFICIENT_EVIDENCE: { label: "Needs Review", cls: "b-warn", vcls: "v-warn", color: "#f59e0b" },
};
const FINDING_META = {
  VIOLATION: ["Violation", "b-bad", "v-bad"],
  INSUFFICIENT_EVIDENCE: ["Unclear", "b-warn", "v-warn"],
  COMPLIANT: ["Passed", "b-ok", "v-ok"],
};
const ACTION_TEXT = {
  NO_ACTION: "No action needed",
  MANUAL_REVIEW: "Send for manual review",
  MANUAL_REVIEW_AND_ESCALATION: "Escalate to compliance",
};

function setSource(source) {
  check.source = source;
  document.querySelectorAll("#source-seg button").forEach((b) => b.classList.toggle("on", b.dataset.source === source));
  $("in-audio").hidden = source !== "audio";
  $("in-text").hidden = source !== "transcript";
}
document.querySelectorAll("#source-seg button").forEach((b) => b.addEventListener("click", () => setSource(b.dataset.source)));

function setFile(file) {
  check.file = file;
  if (check.audioUrl) {
    URL.revokeObjectURL(check.audioUrl);
    check.audioUrl = null;
  }
  $("drop").classList.toggle("has-file", !!file);
  $("drop-title").textContent = file ? file.name : "Drop a sales call recording here, or click to browse";
  $("drop-sub").textContent = file
    ? (file.size / 1048576).toFixed(2) + " MB · click to replace"
    : "WAV, MP3, M4A, FLAC, OGG, WebM · up to 24 MB · two speakers";
  if (file) {
    check.audioUrl = URL.createObjectURL(file);
    $("audio-player").src = check.audioUrl;
    $("audio-preview-wrap").hidden = false;
    $("sample-audio").value = "";
  } else {
    $("audio-player").removeAttribute("src");
    $("audio-preview-wrap").hidden = true;
  }
}
$("file").addEventListener("change", (e) => setFile(e.target.files[0] || null));
$("sample-audio").addEventListener("change", () => {
  if ($("sample-audio").value) {
    setFile(null);
    $("file").value = "";
  }
});
["dragover", "dragenter"].forEach((ev) => $("drop").addEventListener(ev, (e) => {
  e.preventDefault();
  $("drop").classList.add("over");
}));
["dragleave", "drop"].forEach((ev) => $("drop").addEventListener(ev, () => $("drop").classList.remove("over")));
$("drop").addEventListener("drop", (e) => {
  e.preventDefault();
  if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]);
});

async function loadSamples() {
  const [audio, calls] = await Promise.all([getJSON("/api/speech/calls"), getJSON("/api/agent/calls")]);
  $("sample-audio").innerHTML = '<option value="">Choose a sample call…</option>' + audio
    .filter((c) => c.has_telephony)
    .map((c) => `<option value="${esc(c.call_id)}">${esc(c.call_id)} · ${esc(c.language || "")} · ${Math.round(c.duration_s || 0)} s</option>`)
    .join("");
  $("sample-text").innerHTML = '<option value="">Choose a sample transcript…</option>' + calls
    .map((c) => `<option value="${esc(c.call_id)}">${esc(c.call_id)} · ${esc(c.product)} · ${esc(c.language)}</option>`)
    .join("");
}

$("sample-text").addEventListener("change", async () => {
  const id = $("sample-text").value;
  if (!id) return;
  const call = await getJSON("/api/agent/call/" + id);
  $("transcript").value = call.transcript;
  $("entity").value = call.entity;
});

$("demo-btn").addEventListener("click", () => {
  $("error").hidden = true;
  renderSteps(["Transcribe audio", "Identify speakers", "Retrieve RBI rules", "Check compliance"], 4);
  check.lastResult = JSON.parse(JSON.stringify(DEMO_RESULT));
  renderResult(check.lastResult);
});

function renderSteps(names, activeIndex) {
  $("steps").hidden = false;
  $("steps").innerHTML = names
    .map((n, i) => `<li class="${i < activeIndex ? "done" : i === activeIndex ? "active" : ""}">${esc(n)}</li>`)
    .join("");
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
    throw new Error("Drop an audio file, choose a sample call, or click 'Preview Interactive Demo'.");
  }
  form.append("entity", $("entity").value);
  form.append("call_date", $("call-date").value);
  form.append("language", $("language").value);
  form.append("call_type", $("call-type").value);
  form.append("start_time", $("call-start").value || "");
  form.append("caller_number", $("caller-number").value.trim());
  form.append("use_llm", $("use-llm").checked ? "true" : "false");
  return form;
}

async function runCheck() {
  $("error").hidden = true;
  $("result").hidden = true;
  $("review").hidden = true;
  $("run").disabled = true;
  $("run-msg").textContent = "Processing pipeline…";
  try {
    const started = await postForm("/api/pipeline/run", buildRequestForm());
    const steps = started.steps;
    renderSteps(steps, 0);
    const result = await waitForJob(started.job_id, (p) => {
      const idx = steps.indexOf(p.current);
      renderSteps(steps, idx < 0 ? 0 : idx);
      $("run-msg").textContent = p.current || "";
    });
    renderSteps(steps, steps.length);
    $("run-msg").textContent = "Complete";
    check.lastResult = result;
    renderResult(result);
  } catch (e) {
    $("error").textContent = e.message;
    $("error").hidden = false;
    $("steps").hidden = true;
    $("run-msg").textContent = "";
  } finally {
    $("run").disabled = false;
  }
}
$("run").addEventListener("click", runCheck);

// Parse diarized turns cleanly
function parseTurns(text) {
  return String(text || "").split("\n").map((line) => {
    const m = /^\[(\d+:\d+)\]\s*(\w+)\s*:\s*(.*)$/.exec(line.trim());
    return m ? { ts: m[1], sec: toSeconds(m[1]), who: m[2].toLowerCase(), text: m[3] } : null;
  }).filter(Boolean);
}

function seekAudio(sec) {
  const player = $("audio-player");
  if (player && player.src && Number.isFinite(sec)) {
    player.currentTime = Math.max(0, sec);
    player.play().catch(() => {});
  }
}

function jumpToSec(sec) {
  const turn = document.querySelector(`.turn[data-sec="${sec}"]`);
  if (turn) {
    turn.scrollIntoView({ behavior: "smooth", block: "center" });
    turn.classList.remove("pulse");
    void turn.offsetWidth;
    turn.classList.add("pulse");
  }
  seekAudio(sec);
}

function renderResult(result) {
  const analysis = result.analysis;
  const s = analysis.structured;
  const rows = parseTurns(result.transcript_text);
  check.convoFilter = "all";
  check.findingFilter = "all";
  document.querySelectorAll("#convo-filters button").forEach((b) => b.classList.toggle("on", b.dataset.cf === "all"));
  document.querySelectorAll("#finding-filters button").forEach((b) => b.classList.toggle("on", b.dataset.ff === "all"));

  $("result").hidden = false;
  renderVerdict(s, analysis.status === "awaiting_review", result);
  renderReview(analysis);
  renderTimeline(rows, s.annotations);
  renderConversation(rows, s.annotations);
  renderFindings(s.annotations);
  renderDetails(result);
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderVerdict(s, awaiting, result) {
  const vm = VERDICT_META[s.overall_status] || VERDICT_META.INSUFFICIENT_EVIDENCE;
  const score = Math.max(0, Math.min(100, Math.round(s.risk_score || 0)));
  const circ = 2 * Math.PI * 42;
  const dash = ((score / 100) * circ).toFixed(1);
  const viols = s.annotations.filter((a) => a.verdict === "VIOLATION").length;
  const unclear = s.annotations.filter((a) => a.verdict === "INSUFFICIENT_EVIDENCE").length;
  const passed = s.annotations.filter((a) => a.verdict === "COMPLIANT").length;
  const pii = s.summary && s.summary.pii_items_masked !== undefined ? s.summary.pii_items_masked : 0;
  const llm = s.run && s.run.llm ? s.run.llm : null;
  const tokens = llm && llm.usage ? (llm.usage.prompt_tokens || 0) + (llm.usage.completion_tokens || 0) : 0;

  $("verdict").className = "card verdict-banner " + vm.vcls;
  const skipped = s.skipped_checks || [];
  $("skipped").hidden = !skipped.length;
  if (skipped.length) {
    const need = {};
    skipped.forEach((k) => { (need[k.needs] = need[k.needs] || []).push(k.regulator + " " + k.paragraph); });
    $("skipped").innerHTML = "<strong>" + skipped.length + " check" + (skipped.length === 1 ? "" : "s") + " could not run</strong> because the call data was not provided. "
      + Object.keys(need).map((n) => "Add the <b>" + esc(n) + "</b> to check " + esc(need[n].join(", ")) + ".").join(" ");
  }
  $("verdict").innerHTML = `
    <div class="gauge-wrap" aria-label="Risk score ${score} out of 100">
      <svg viewBox="0 0 104 104">
        <circle cx="52" cy="52" r="42" fill="none" stroke="#e2e8f0" stroke-width="10"/>
        <circle cx="52" cy="52" r="42" fill="none" stroke="${vm.color}" stroke-width="10"
          stroke-linecap="round" stroke-dasharray="${dash} ${circ.toFixed(1)}"/>
      </svg>
      <div class="gauge-center">
        <strong style="color:${vm.color}">${score}</strong>
        <span>${esc(s.risk_band || "risk")}</span>
      </div>
    </div>
    <div class="verdict-main">
      <div><span class="badge ${vm.cls}">${vm.label}${awaiting ? " (Provisional)" : ""}</span></div>
      <div class="action-text">${esc(ACTION_TEXT[s.recommended_action] || s.recommended_action)}</div>
      <div class="meta-line">
        Call: <code>${esc(s.call_id)}</code> · Entity: <b>${esc(s.entity_type)}</b> · Date: <b>${esc(s.call_date)}</b>
        ${result.source === "demo" ? ' · <span class="badge b-info">Demo Preview</span>' : ""}
      </div>
    </div>
    <div class="verdict-kpis">
      <div class="vkpi ${viols ? "k-bad" : "k-ok"}"><b>${viols}</b><span>Violations</span></div>
      <div class="vkpi ${unclear ? "k-warn" : ""}"><b>${unclear}</b><span>Unclear</span></div>
      <div class="vkpi k-ok"><b>${passed}</b><span>Passed</span></div>
      <div class="vkpi"><b>${pii}</b><span>PII Masked</span></div>
      <div class="vkpi"><b>${tokens ? tokens.toLocaleString() : "–"}</b><span>LLM Tokens</span></div>
    </div>`;
}

function renderTimeline(rows, annotations) {
  const card = $("timeline-card");
  if (!rows.length) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  const maxSec = Math.max(rows[rows.length - 1].sec + 8, 20);
  const flagMap = {};
  annotations.forEach((a) => {
    if (a.verdict === "COMPLIANT") return;
    const sec = toSeconds(a.timestamp);
    flagMap[sec] = flagMap[sec] === "bad" ? "bad" : (a.verdict === "VIOLATION" ? "bad" : "warn");
  });

  const buildSegs = (role) => rows.map((r, idx) => {
    if (r.who !== role) return "";
    const nextSec = idx + 1 < rows.length ? rows[idx + 1].sec : maxSec;
    const left = (r.sec / maxSec) * 100;
    const width = Math.max(2.2, ((Math.max(r.sec + 1.5, nextSec) - r.sec) / maxSec) * 100);
    const f = flagMap[r.sec] ? "flag-" + flagMap[r.sec] : "";
    const tip = `${r.who.toUpperCase()} · ${r.ts}: ${r.text.slice(0, 90)}`;
    return `<div class="swim-seg ${role} ${f}" data-sec="${r.sec}" data-tip="${esc(tip)}" style="left:${left.toFixed(2)}%;width:${Math.min(width, 100 - left).toFixed(2)}%"></div>`;
  }).join("");

  const pins = annotations.filter((a) => a.verdict !== "COMPLIANT").map((a) => {
    const sec = toSeconds(a.timestamp);
    const left = Math.min(99, (sec / maxSec) * 100);
    const cls = a.verdict === "VIOLATION" ? "bad" : "warn";
    return `<div class="swim-pin ${cls}" data-sec="${sec}" data-tip="${esc(a.timestamp + " · " + a.category.replace(/_/g, " ") + " (" + a.severity + ")")}" style="left:${left.toFixed(2)}%"></div>`;
  }).join("");

  $("timeline").innerHTML = `
    <div class="swimlane">
      <div class="swim-label">Agent</div>
      <div class="swim-track">${buildSegs("agent")}${pins}</div>
      <div class="swim-label">Customer</div>
      <div class="swim-track">${buildSegs("customer")}</div>
      <div class="swim-axis">
        <span>00:00</span>
        <span>${fmtSec(maxSec * 0.25)}</span>
        <span>${fmtSec(maxSec * 0.5)}</span>
        <span>${fmtSec(maxSec * 0.75)}</span>
        <span>${fmtSec(maxSec)}</span>
      </div>
    </div>`;

  $("timeline").querySelectorAll("[data-sec]").forEach((el) => {
    el.addEventListener("click", () => jumpToSec(Number(el.dataset.sec)));
  });
  bindChartTooltips($("timeline"));
}

function renderConversation(rows, annotations) {
  const flags = {};
  annotations.forEach((a) => {
    if (a.verdict === "COMPLIANT") return;
    const sec = toSeconds(a.timestamp);
    flags[sec] = flags[sec] === "bad" ? "bad" : (a.verdict === "VIOLATION" ? "bad" : "warn");
  });

  const filtered = rows.filter((r) => {
    if (check.convoFilter === "flagged") return !!flags[r.sec];
    if (check.convoFilter === "agent") return r.who === "agent";
    if (check.convoFilter === "customer") return r.who === "customer";
    return true;
  });

  $("turn-count").textContent = `(${filtered.length} of ${rows.length} turns)`;
  $("convo").innerHTML = filtered.length ? filtered.map((r) => {
    const flag = flags[r.sec];
    const whoCls = r.who === "agent" ? "agent" : "customer";
    const init = r.who === "agent" ? "A" : "C";
    return `<div class="turn ${whoCls} ${flag ? "flag-" + flag : ""}" data-sec="${r.sec}">
      <div class="avatar ${whoCls}">${init}</div>
      <div class="turn-body">
        <div class="who">
          <span>${esc(r.who)}</span>
          <button type="button" class="ts-chip" data-seek="${r.sec}" title="Click to jump audio">${esc(r.ts)}</button>
          ${flag === "bad" ? '<span class="badge b-bad">Flagged</span>' : flag === "warn" ? '<span class="badge b-warn">Unclear</span>' : ""}
        </div>
        <div class="turn-text">${esc(r.text)}</div>
      </div>
    </div>`;
  }).join("") : '<div class="empty">No turns match this filter.</div>';

  $("convo").querySelectorAll("[data-seek]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      seekAudio(Number(btn.dataset.seek));
    });
  });
}

function renderFindings(annotations) {
  const order = { VIOLATION: 0, INSUFFICIENT_EVIDENCE: 1, COMPLIANT: 2 };
  const sorted = annotations.slice().sort((a, b) => (order[a.verdict] || 9) - (order[b.verdict] || 9));
  const filtered = sorted.filter((a) => check.findingFilter === "all" || a.verdict === check.findingFilter);
  const issues = sorted.filter((a) => a.verdict !== "COMPLIANT").length;

  $("finding-count").textContent = `(${issues} issue${issues === 1 ? "" : "s"})`;
  if (!filtered.length) {
    $("findings").innerHTML = '<div class="empty">No findings match this filter.</div>';
    return;
  }

  $("findings").innerHTML = filtered.map((a, idx) => {
    const meta = FINDING_META[a.verdict] || ["Unclear", "b-warn", "v-warn"];
    const conf = a.confidence !== undefined && a.confidence !== null ? Math.round(a.confidence * 100) : null;
    const refs = a.regulatory_reference || [];
    const ruleIds = a.rule_ids || [];
    const chips = refs.length
      ? refs.map((ref, i) => `<button type="button" class="cite-chip" data-rule="${esc(ruleIds[i] || "")}" data-ref="${esc(ref)}" data-cat="${esc(a.category)}" data-reason="${esc(a.reason)}">${esc(ref)} ↗</button>`).join("")
      : `<button type="button" class="cite-chip none" data-rule="" data-ref="${esc(a.category.replace(/_/g, " "))}" data-cat="${esc(a.category)}" data-reason="${esc(a.reason)}">Search RBI RAG ↗</button>`;

    return `<div class="finding-card ${meta[2]}" data-sec="${toSeconds(a.timestamp)}" data-idx="${idx}">
      <div class="finding-head">
        <span class="badge ${meta[1]}">${meta[0]}</span>
        <span class="finding-cat">${esc(a.category.replace(/_/g, " "))}</span>
        <span class="ts-chip">${esc(a.timestamp)}</span>
        <span class="badge b-neutral">${esc(String(a.severity || "").toLowerCase())}</span>
      </div>
      <div class="finding-quote">“${esc(a.evidence)}”</div>
      <div class="finding-reason">${esc(a.reason)}</div>
      <div class="finding-foot">
        <div class="cite-chips">${chips}</div>
        ${conf !== null ? `<span class="conf-bar" title="Model confidence"><span>${conf}%</span><span class="conf-track"><span class="conf-fill" style="width:${conf}%"></span></span></span>` : ""}
      </div>
    </div>`;
  }).join("");

  $("findings").querySelectorAll(".finding-card").forEach((el) => {
    el.addEventListener("click", () => jumpToSec(Number(el.dataset.sec)));
  });
  $("findings").querySelectorAll(".cite-chip").forEach((chip) => {
    chip.addEventListener("click", (e) => {
      e.stopPropagation();
      openCitationDrawer({
        ruleId: chip.dataset.rule,
        refText: chip.dataset.ref,
        category: chip.dataset.cat,
        reason: chip.dataset.reason,
      });
    });
  });
}

// Filters for conversation & findings
document.querySelectorAll("#convo-filters button").forEach((btn) => {
  btn.addEventListener("click", () => {
    check.convoFilter = btn.dataset.cf;
    document.querySelectorAll("#convo-filters button").forEach((b) => b.classList.toggle("on", b === btn));
    if (check.lastResult) renderConversation(parseTurns(check.lastResult.transcript_text), check.lastResult.analysis.structured.annotations);
  });
});
document.querySelectorAll("#finding-filters button").forEach((btn) => {
  btn.addEventListener("click", () => {
    check.findingFilter = btn.dataset.ff;
    document.querySelectorAll("#finding-filters button").forEach((b) => b.classList.toggle("on", b === btn));
    if (check.lastResult) renderFindings(check.lastResult.analysis.structured.annotations);
  });
});

function renderDetails(result) {
  const sp = result.speech;
  const run = result.analysis.structured.run || {};
  const timings = run.timings_ms || {};
  const rows = [];
  if (sp) {
    rows.push(["Transcription (ASR)", `${sp.asr.model} · ${sp.asr.seconds}s${sp.asr.cached ? " (cached)" : ""}`]);
    if (sp.diarizer) rows.push(["Speaker Diarization", `${sp.diarizer.name} · ${sp.diarizer.seconds}s`]);
    if (sp.roles) rows.push(["Role Assignment", `${sp.roles.method}${sp.roles.reason ? " — " + sp.roles.reason : ""}`]);
    if (sp.wer !== undefined) rows.push(["Reference Accuracy", `WER ${pct(sp.wer)} · CER ${pct(sp.cer)} · DER ${pct(sp.der)}`]);
  }
  rows.push(["Compliance Engine", result.options && result.options.use_llm ? "Groq AI + keyword guardrails" : "Keyword rules only"]);
  if (run.llm && run.llm.usage) {
    const u = run.llm.usage;
    rows.push(["LLM Usage", `${run.llm.model || "Groq"} · ${u.calls} calls · ${u.cache_hits} cached · ${u.prompt_tokens} prompt / ${u.completion_tokens} completion tok`]);
  }
  if (run.llm_error) rows.push(["AI Fallback", run.llm_error]);

  const colors = ["#0284c7", "#0d9488", "#d97706", "#4338ca", "#10b981"];
  const tEntries = Object.entries(timings).filter((kv) => Number(kv[1]) > 0);
  const tSum = tEntries.reduce((acc, kv) => acc + Number(kv[1]), 0) || 1;
  const stackHtml = tEntries.length ? `
    <p class="small" style="font-weight:700;margin:0 0 4px">Stage Latency Breakdown (${tSum.toFixed(1)} ms total)</p>
    <div class="latency-stack">${tEntries.map((kv, i) => `<div class="lat-seg" style="width:${Math.max(4, (Number(kv[1]) / tSum) * 100).toFixed(1)}%;background:${colors[i % colors.length]}" title="${esc(kv[0])}: ${kv[1]} ms"></div>`).join("")}</div>
    <div class="lat-legend">${tEntries.map((kv, i) => `<span><i class="lg-dot" style="background:${colors[i % colors.length]}"></i><code>${esc(kv[0])}</code> ${Number(kv[1]).toFixed(1)} ms</span>`).join("")}</div>` : "";

  const warn = (result.warnings || []).map((w) => `<div class="alert info">${esc(w)}</div>`).join("");
  $("details").innerHTML = warn + stackHtml + `<table>${rows.map((r) => `<tr><th>${esc(r[0])}</th><td>${esc(r[1])}</td></tr>`).join("")}</table>
    <p class="muted small" style="margin:14px 0 6px;font-weight:700">Raw Structured JSON</p>
    <pre>${esc(JSON.stringify(result.analysis.structured, null, 2))}</pre>`;
}

// ───────────────────────────── HITL Review ─────────────────────────────
function renderReview(analysis) {
  const box = $("review");
  check.decisions = {};
  if (analysis.status !== "awaiting_review") {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.innerHTML = `<h2>Human-in-the-Loop Review: ${analysis.pending.length} item${analysis.pending.length === 1 ? "" : "s"} paused</h2>
    <p class="muted small" style="margin-top:-4px">The LangGraph agent flagged low-confidence findings. Confirm real violations or dismiss false alarms to finalize the verdict.</p>
    ${analysis.pending.map((p) => `<div class="item">
      <div style="flex:1;min-width:220px">
        <b>${esc(p.claim_type.replace(/_/g, " "))}</b> <span class="ts-chip">${esc(p.ts)}</span>
        <div class="small" style="margin-top:4px;color:var(--ink-2)">“${esc(p.claim_text)}”</div>
      </div>
      <div style="display:flex;gap:8px">
        <button class="btn sm" data-id="${esc(p.claim_id)}" data-action="approve">Confirm violation</button>
        <button class="btn sm" data-id="${esc(p.claim_id)}" data-action="reject">Dismiss</button>
      </div>
    </div>`).join("")}
    <div class="actions"><button class="btn primary" id="review-done">Submit review &amp; resume graph</button></div>`;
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
  analysis.pending.forEach((p) => {
    decisions[p.claim_id] = check.decisions[p.claim_id] || { action: "approve", note: "" };
  });
  try {
    const final = await postJSON("/api/agent/review", { thread_id: analysis.thread_id, decisions: decisions });
    check.lastResult.analysis = final;
    renderResult(check.lastResult);
  } catch (e) {
    $("error").textContent = e.message;
    $("error").hidden = false;
  }
}

// ───────────────────────────── Interactive RAG Citation Drawer ─────────────────────────────
let activeDrawerQuery = "";

function closeCitationDrawer() {
  $("drawer-backdrop").hidden = true;
  $("rag-drawer").hidden = true;
}
$("drawer-close").addEventListener("click", closeCitationDrawer);
$("drawer-backdrop").addEventListener("click", closeCitationDrawer);

async function ensureRuleCache() {
  if (Object.keys(check.ruleCache).length) return check.ruleCache;
  try {
    const data = await getJSON("/api/rag/rules?call_date=" + encodeURIComponent($("call-date").value || "2027-01-15"));
    data.rules.forEach((r) => { check.ruleCache[r.rule_id] = r; });
  } catch (e) {
    Object.entries(LOCAL_RULES_FALLBACK).forEach((kv) => {
      check.ruleCache[kv[0]] = { rule_id: kv[0], ...kv[1], in_force: kv[1].effective_from <= ($("call-date").value || "2027-01-15") };
    });
  }
  return check.ruleCache;
}

async function openCitationDrawer(info) {
  $("drawer-backdrop").hidden = false;
  $("rag-drawer").hidden = false;
  $("drawer-title").textContent = info.refText || info.ruleId || "RBI Citation Inspector";
  $("drawer-body").innerHTML = '<div class="muted small">Loading rule metadata &amp; live RAG passages…</div>';
  activeDrawerQuery = info.refText || info.category.replace(/_/g, " ");
  $("drawer-q").value = "";

  const cache = await ensureRuleCache();
  const rule = info.ruleId ? (cache[info.ruleId] || LOCAL_RULES_FALLBACK[info.ruleId]) : null;
  const callDate = $("call-date").value || "2027-01-15";

  let html = "";
  if (rule) {
    const inForce = rule.in_force !== undefined ? rule.in_force : rule.effective_from <= callDate;
    html += `<div class="drawer-rule-box">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px">
        <code>${esc(info.ruleId)}</code>
        <span class="badge ${inForce ? "b-ok" : "b-warn"}">${inForce ? "In Force" : "Effective " + esc(rule.effective_from)}</span>
      </div>
      <div class="small muted">${esc(rule.doc_number)} · Para ${esc(rule.paragraph)} · Applies to: ${esc((rule.applicability || []).join(", "))}</div>
      <p style="margin:8px 0 0;font-weight:600;font-size:13.5px">${esc(rule.requirement)}</p>
      ${rule.quote ? `<div class="drawer-quote">“${esc(rule.quote)}”</div>` : ""}
    </div>`;
  } else {
    html += `<div class="drawer-rule-box">
      <div class="small muted">Category: <b>${esc(info.category.replace(/_/g, " "))}</b></div>
      <p style="margin:6px 0 0;font-size:13px">${esc(info.reason || "No exact rule ID mapped; querying RBI corpus live below.")}</p>
    </div>`;
  }

  html += '<div id="drawer-rag-results"><div class="muted small">Retrieving supporting RBI circular chunks…</div></div>';
  $("drawer-body").innerHTML = html;

  try {
    const ragQuery = rule ? `${rule.doc_number} ${rule.paragraph} ${rule.requirement}` : info.category.replace(/_/g, " ") + " " + (info.reason || "");
    const res = await postJSON("/api/rag/search", { query: ragQuery, top_k: 4, mode: "hybrid_rerank", entity: $("entity").value });
    const box = document.getElementById("drawer-rag-results");
    if (box) {
      box.innerHTML = `<h3 style="margin-bottom:10px">Live Retrieved Passages (Hybrid RAG)</h3>` + (res.results.length
        ? res.results.map((r) => `<div class="hit">
            <div class="hit-head"><span class="doc">${esc(r.title || r.doc_number)}</span>
            <span class="badge b-info">${esc(r.section_ref || "Passage")}</span></div>
            <div class="muted small">${esc(r.doc_number)}${r.score !== undefined ? " · score " + f3(r.score) : ""}</div>
            <p>${esc((r.text || r.snippet || "").slice(0, 480))}</p>
          </div>`).join("")
        : '<div class="empty">No matching passages returned from RAG service.</div>');
    }
  } catch (e) {
    const box = document.getElementById("drawer-rag-results");
    if (box) {
      box.innerHTML = `<div class="alert info">Live RAG service offline (${esc(e.message)}). Start the backend to retrieve full circular passages—rulebook metadata above is still available.</div>`;
    }
  }
}

async function askDrawerRag() {
  const q = $("drawer-q").value.trim();
  if (q.length < 2) return;
  const fullQ = activeDrawerQuery ? `${activeDrawerQuery}: ${q}` : q;
  const body = $("drawer-body");
  const placeholder = document.createElement("div");
  placeholder.className = "drawer-answer";
  placeholder.textContent = "Asking RBI RAG bot…";
  body.prepend(placeholder);
  try {
    const ans = await postJSON("/api/rag/answer", { query: fullQ, top_k: 5, mode: "hybrid_rerank", entity: $("entity").value });
    const fScore = ans.faithfulness && ans.faithfulness.rate !== undefined ? pct(ans.faithfulness.rate, 0) : "–";
    placeholder.innerHTML = `<div style="display:flex;justify-content:space-between;margin-bottom:6px">
      <strong>RAG Answer</strong><span class="badge b-ok">Faithfulness ${esc(fScore)}</span></div>
      <div style="white-space:pre-wrap">${esc(ans.answer)}</div>`;
    $("drawer-q").value = "";
  } catch (e) {
    placeholder.className = "alert bad";
    placeholder.textContent = "Could not reach RAG bot: " + e.message;
  }
}
$("drawer-ask-btn").addEventListener("click", askDrawerRag);
$("drawer-q").addEventListener("keydown", (e) => { if (e.key === "Enter") askDrawerRag(); });

// ───────────────────────────── regulations & RAG explorer ─────────────────────────────
async function searchRegulations() {
  const query = $("q").value.trim();
  if (query.length < 2) return;
  const modeInput = document.querySelector('input[name="qmode"]:checked');
  const qmode = modeInput ? modeInput.value : "search";
  $("regs-out").innerHTML = '<div class="card muted">Searching RBI corpus…</div>';
  try {
    const payload = {
      query: query,
      top_k: Number($("rag-topk").value || 6),
      mode: $("rag-mode").value || "hybrid_rerank",
      include_deprecated: $("rag-deprecated").checked,
      entity: $("entity").value,
    };
    const data = await postJSON("/api/rag/" + qmode, payload);
    $("regs-out").innerHTML = qmode === "answer" ? renderAnswer(data) : renderHits(data.results);
  } catch (e) {
    $("regs-out").innerHTML = `<div class="alert bad">${esc(e.message)}</div>`;
  }
}

function renderHits(results) {
  if (!results.length) return '<div class="card muted">No matching passages found.</div>';
  return '<div class="card">' + results.map((r) => {
    const g = r.governance || {};
    const dep = g.status && g.status !== "active" && g.status !== "unknown";
    return `<div class="hit">
      <div class="hit-head">
        <span class="doc">${esc(r.title || r.doc_number)}</span>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${r.section_ref ? `<span class="badge b-info">${esc(r.section_ref)}</span>` : ""}
          ${dep ? `<span class="badge b-warn">${esc(g.status)}</span>` : ""}
        </div>
      </div>
      <div class="muted small">${esc(r.doc_number)}${r.score !== undefined ? " · Score " + f3(r.score) : ""}</div>
      <p>${esc((r.text || r.snippet || "").slice(0, 750))}</p>
    </div>`;
  }).join("") + "</div>";
}

function renderAnswer(a) {
  const faith = a.faithfulness && a.faithfulness.rate !== undefined ? a.faithfulness : null;
  const fHtml = faith ? `<div class="faith-meter">
    <span class="badge ${faith.rate >= 0.7 ? "b-ok" : "b-warn"}">Faithfulness: ${pct(faith.rate, 0)}</span>
    <span class="small muted">Supported ${faith.supported || 0} / ${faith.checked || 0} cited sentences</span>
    ${a.provider ? `<span class="badge b-neutral">${esc(a.provider)}</span>` : ""}
  </div>` : "";
  return `<div class="card">${fHtml}<p style="white-space:pre-wrap;margin:0 0 14px;font-size:14px">${esc(a.answer)}</p>
    ${(a.citations || []).map((c) => `<div class="hit"><div class="hit-head"><span class="doc">[${c.n}] ${esc(c.doc_number)}</span><span class="badge b-info">${esc(c.section_ref || "Passage")}</span></div><p>${esc(c.snippet)}</p></div>`).join("")}</div>`;
}
$("q-search").addEventListener("click", searchRegulations);
$("q").addEventListener("keydown", (e) => { if (e.key === "Enter") searchRegulations(); });

let rulebookData = [];
async function loadRulebook() {
  if (!rulebookData.length) {
    try {
      const data = await getJSON("/api/rag/rules");
      rulebookData = data.rules || [];
    } catch (e) {
      rulebookData = Object.entries(LOCAL_RULES_FALLBACK).map((kv) => ({
        rule_id: kv[0],
        ...kv[1],
        in_force: kv[1].effective_from <= "2027-01-15",
      }));
    }
  }
  renderRulebookTable();
}

function renderRulebookTable() {
  const q = ($("rb-filter").value || "").trim().toLowerCase();
  const ent = $("rb-entity").value;
  const reg = $("rb-reg").value;
  const rows = rulebookData.filter((r) => {
    if (ent !== "all" && !(r.applicability || []).includes(ent)) return false;
    if (reg !== "all" && (r.regulator || "RBI") !== reg) return false;
    if (!q) return true;
    return [r.rule_id, r.doc_number, r.paragraph, r.requirement].join(" ").toLowerCase().includes(q);
  });
  $("rulebook-count").textContent = `(${rows.length} rules)`;
  $("rulebook").innerHTML = rows.length ? `<table>
    <thead><tr><th>Rule ID / Source</th><th>Requirement</th><th>Applies To</th><th>Effective</th></tr></thead>
    <tbody>${rows.map((r) => `<tr>
      <td><span class="badge b-info">${esc(r.regulator || "RBI")}</span> <code>${esc(r.rule_id)}</code><div class="muted small" style="margin-top:3px">${esc(r.doc_number)} · ${esc(r.paragraph)}</div></td>
      <td>${esc(r.requirement)}${r.detection === "metadata" ? '<div class="muted small" style="margin-top:3px">Needs call metadata (time or number), not just the transcript.</div>' : ""}</td>
      <td>${(r.applicability || []).map((a) => `<span class="badge b-neutral">${esc(a)}</span>`).join(" ")}${(r.call_types || []).includes("collections") && !(r.call_types || []).includes("outbound_sales") ? ' <span class="badge b-warn">collections only</span>' : ""}</td>
      <td>${esc(r.effective_from)} ${r.in_force ? '<span class="badge b-ok">Active</span>' : '<span class="badge b-warn">Upcoming</span>'}</td>
    </tr>`).join("")}</tbody></table>` : '<div class="empty">No rules match your filter.</div>';
}
$("rb-filter").addEventListener("input", renderRulebookTable);
$("rb-entity").addEventListener("change", renderRulebookTable);
$("rb-reg").addEventListener("change", renderRulebookTable);

// ───────────────────────────── SVG Chart Helpers ─────────────────────────────
function bindChartTooltips(root) {
  const tip = $("chart-tip");
  root.querySelectorAll("[data-tip]").forEach((el) => {
    el.addEventListener("mouseenter", (e) => {
      tip.textContent = el.dataset.tip;
      tip.hidden = false;
      tip.style.left = (e.clientX + 12) + "px";
      tip.style.top = (e.clientY + 12) + "px";
    });
    el.addEventListener("mousemove", (e) => {
      tip.style.left = Math.min(window.innerWidth - 270, e.clientX + 12) + "px";
      tip.style.top = (e.clientY + 12) + "px";
    });
    el.addEventListener("mouseleave", () => { tip.hidden = true; });
  });
}

function groupedBarSvg(categories, series, maxVal, unit) {
  const W = 520, H = 225, padL = 44, padR = 16, padT = 26, padB = 42;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const gW = plotW / categories.length;
  const bW = Math.min(34, (gW - 22) / series.length);
  const fmt = (v) => unit === "%" ? (v * 100).toFixed(1) + "%" : v.toFixed(2);

  let grid = "";
  for (let i = 0; i <= 4; i++) {
    const val = (maxVal / 4) * i;
    const y = padT + plotH - (val / maxVal) * plotH;
    grid += `<line x1="${padL}" x2="${W - padR}" y1="${y}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="${i === 0 ? "" : "3 3"}"/>`;
    grid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="#64748b">${unit === "%" ? Math.round(val * 100) + "%" : val.toFixed(2)}</text>`;
  }

  let bars = "";
  categories.forEach((cat, ci) => {
    const gx = padL + ci * gW + (gW - bW * series.length - (series.length - 1) * 4) / 2;
    series.forEach((sr, si) => {
      const v = sr.values[ci] || 0;
      const h = Math.max(2, (v / maxVal) * plotH);
      const x = gx + si * (bW + 4);
      const y = padT + plotH - h;
      const tipText = `${cat} — ${sr.name}: ${fmt(v)}`;
      bars += `<rect class="bar-hover" data-tip="${esc(tipText)}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bW.toFixed(1)}" height="${h.toFixed(1)}" rx="5" fill="${sr.color}"/>`;
      bars += `<text x="${(x + bW / 2).toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#334155">${unit === "%" ? (v * 100).toFixed(1) : v.toFixed(2)}</text>`;
    });
    bars += `<text x="${(padL + ci * gW + gW / 2).toFixed(1)}" y="${H - 18}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#334155">${esc(cat)}</text>`;
  });

  const legend = series.map((sr, i) => `<g transform="translate(${padL + i * 130}, 12)">
    <rect width="10" height="10" rx="3" fill="${sr.color}"/>
    <text x="15" y="9" font-size="11" font-weight="600" fill="#475569">${esc(sr.name)}</text>
  </g>`).join("");

  return `<svg viewBox="0 0 ${W} ${H}">${legend}${grid}${bars}</svg>`;
}

// ───────────────────────────── Evals Dashboard ─────────────────────────────
let dashboardRendered = false;

function renderDashboard() {
  if (dashboardRendered) return;
  dashboardRendered = true;
  const sp = BASELINE.speech, rag = BASELINE.rag, ag = BASELINE.agent;

  // 3-pillar executive scorecards
  $("eval-overview").innerHTML = `
    <div class="pillar-card p-speech">
      <div class="pillar-top"><span class="pillar-title">1 · Speech Pipeline</span><span class="badge b-ok">OK (EN)</span></div>
      <div class="pillar-hero" style="color:#0284c7">${pct(sp.telephony.der)} <span class="muted" style="font-size:14px;font-weight:600">DER</span></div>
      <div class="pillar-sub">Down from 15.8% with MFCC baseline</div>
      <div class="pillar-metrics">
        <div class="pillar-m"><b>${pct(sp.telephony.wer)}</b><span>WER (8k Telephony)</span></div>
        <div class="pillar-m"><b>${pct(sp.clean.wer)}</b><span>WER (16k Clean)</span></div>
        <div class="pillar-m"><b>${pct(sp.telephony.cer)}</b><span>CER (Telephony)</span></div>
        <div class="pillar-m"><b>${pct(sp.telephony.roleAcc, 0)}</b><span>Agent ID (15/15)</span></div>
      </div>
    </div>
    <div class="pillar-card p-rag">
      <div class="pillar-top"><span class="pillar-title">2 · RBI RAG Engine</span><span class="badge b-warn">Para @3 Weak</span></div>
      <div class="pillar-hero" style="color:#d97706">${pct(rag.docHit[1], 0)} <span class="muted" style="font-size:14px;font-weight:600">Doc Hit@3</span></div>
      <div class="pillar-sub">7 real RBI circulars · 457 chunks</div>
      <div class="pillar-metrics">
        <div class="pillar-m"><b>${pct(rag.paraHit[1])}</b><span>Exact Para Hit@3</span></div>
        <div class="pillar-m"><b>${f3(rag.mrrDoc)}</b><span>MRR (Circular)</span></div>
        <div class="pillar-m"><b>${pct(rag.faithfulness)}</b><span>Faithfulness Score</span></div>
        <div class="pillar-m"><b>${rag.invalidCitations}</b><span>Invalid Citations</span></div>
      </div>
    </div>
    <div class="pillar-card p-agent">
      <div class="pillar-top"><span class="pillar-title">3 · LangGraph Agent</span><span class="badge b-ok">F1: 0.93</span></div>
      <div class="pillar-hero" style="color:#4338ca">${f2(ag.reviewQueueF1)} <span class="muted" style="font-size:14px;font-weight:600">Queue F1</span></div>
      <div class="pillar-sub">Groq gpt-oss-120b on 19 dev calls</div>
      <div class="pillar-metrics">
        <div class="pillar-m"><b>${f2(ag.strictViolF1)}</b><span>Strict Viol. F1</span></div>
        <div class="pillar-m"><b>${f2(ag.macroF1)}</b><span>3-Class Macro-F1</span></div>
        <div class="pillar-m"><b>${pct(ag.accuracy)}</b><span>3-Class Accuracy</span></div>
        <div class="pillar-m"><b>${f2(ag.rulesF1All)}</b><span>Keyword Baseline F1</span></div>
      </div>
    </div>`;

  // Speech charts
  $("chart-speech-compare").innerHTML = groupedBarSvg(
    ["WER", "CER", "DER"],
    [
      { name: "Telephony (8k)", color: "#0284c7", values: [sp.telephony.wer, sp.telephony.cer, sp.telephony.der] },
      { name: "Clean (16k)", color: "#0d9488", values: [sp.clean.wer, sp.clean.cer, sp.clean.der] },
      { name: "MFCC DER Base", color: "#94a3b8", values: [0, 0, sp.mfccBaselineDer] },
    ],
    0.18,
    "%"
  );
  $("chart-speech-codecs").innerHTML = groupedBarSvg(
    sp.codecs.map((c) => c.label),
    [
      { name: "WER", color: "#4338ca", values: sp.codecs.map((c) => c.wer) },
      { name: "DER", color: "#14b8a6", values: sp.codecs.map((c) => c.der) },
    ],
    0.10,
    "%"
  );
  $("speech-call-table").innerHTML = `<table>
    <thead><tr><th>Call ID</th><th>Format</th><th class="num">Turns</th><th class="num">WER</th><th class="num">CER</th><th class="num">DER</th><th>Role ID</th></tr></thead>
    <tbody>${sp.calls.map((c) => `<tr>
      <td><code>${esc(c.call_id)}</code></td>
      <td><span class="badge b-neutral">${esc(c.fmt)}</span></td>
      <td class="num">${c.turns}</td>
      <td class="num">${pct(c.wer)}</td>
      <td class="num">${pct(c.cer)}</td>
      <td class="num">${pct(c.der)}</td>
      <td><span class="badge ${c.role_ok ? "b-ok" : "b-bad"}">${c.role_ok ? "Correct" : "Missed"}</span></td>
    </tr>`).join("")}</tbody></table>`;

  // RAG charts
  $("chart-rag-hit").innerHTML = groupedBarSvg(
    ["@1", "@3", "@5"],
    [
      { name: "Right Circular", color: "#10b981", values: rag.docHit },
      { name: "Exact Paragraph", color: "#f59e0b", values: rag.paraHit },
    ],
    1.0,
    "%"
  );
  $("chart-rag-modes").innerHTML = groupedBarSvg(
    rag.modes.map((m) => m.mode),
    [
      { name: "nDCG@10", color: "#4338ca", values: rag.modes.map((m) => m.ndcg) },
      { name: "MRR", color: "#0284c7", values: rag.modes.map((m) => m.mrr) },
    ],
    1.0,
    "score"
  );

  const rankBadge = (r) => {
    if (r === 1) return '<span class="hm-cell hm-1">Rank 1</span>';
    if (r !== null && r <= 3) return `<span class="hm-cell hm-2">Rank ${r}</span>`;
    if (r !== null) return `<span class="hm-cell hm-2">Rank ${r}</span>`;
    return '<span class="hm-cell hm-miss">Miss</span>';
  };
  $("rag-heatmap").innerHTML = `<table>
    <thead><tr><th>Rule ID</th><th class="num">Circular Rank</th><th class="num">Exact Paragraph Rank</th></tr></thead>
    <tbody>${rag.perRule.map((r) => `<tr>
      <td><code>${esc(r.rule_id)}</code></td>
      <td class="num">${rankBadge(r.doc_rank)}</td>
      <td class="num">${rankBadge(r.para_rank)}</td>
    </tr>`).join("")}</tbody></table>`;

  // Agent charts
  $("chart-agent-compare").innerHTML = groupedBarSvg(
    ag.compare.map((c) => c.label),
    [
      { name: "Keyword Rules F1", color: "#94a3b8", values: ag.compare.map((c) => c.rulesF1) },
      { name: "Groq gpt-oss-120b F1", color: "#4338ca", values: ag.compare.map((c) => c.llmF1) },
    ],
    1.0,
    "score"
  );
  $("chart-agent-classes").innerHTML = groupedBarSvg(
    ag.perClass.map((c) => c.cls),
    [
      { name: "Precision", color: "#0284c7", values: ag.perClass.map((c) => c.p) },
      { name: "Recall", color: "#0d9488", values: ag.perClass.map((c) => c.r) },
      { name: "F1", color: "#4338ca", values: ag.perClass.map((c) => c.f1) },
    ],
    1.0,
    "score"
  );

  const cm = ag.binaryConfusion;
  $("confusion-wrap").innerHTML = `
    <p class="muted small" style="margin:14px 0 4px;font-weight:700">Binary Review-Queue Confusion Matrix (19 Dev Calls)</p>
    <div class="cm-grid">
      <div class="cm-hdr"></div><div class="cm-hdr">Pred: Flagged</div><div class="cm-hdr">Pred: Clean</div>
      <div class="cm-hdr">Actual: Issue</div>
      <div class="cm-cell cm-tp"><strong>${cm.tp}</strong><span>True Positive</span></div>
      <div class="cm-cell cm-fn"><strong>${cm.fn}</strong><span>False Negative</span></div>
      <div class="cm-hdr">Actual: Clean</div>
      <div class="cm-cell cm-fp"><strong>${cm.fp}</strong><span>False Positive</span></div>
      <div class="cm-cell cm-tn"><strong>${cm.tn}</strong><span>True Negative</span></div>
    </div>`;

  $("agent-ops-tiles").innerHTML = `
    <div class="mkpi"><b>${ag.callsDev}</b><span>Dev Calls Evaluated</span></div>
    <div class="mkpi"><b>${pct(ag.turnRecall)}</b><span>Violation Turn Recall</span></div>
    <div class="mkpi"><b>${ag.promptTokens.toLocaleString()}</b><span>Prompt Tokens (19 calls)</span></div>
    <div class="mkpi"><b>${ag.completionTokens.toLocaleString()}</b><span>Completion Tokens</span></div>
    <div class="mkpi"><b>${ag.llmErrors}</b><span>LLM Errors</span></div>
    <div class="mkpi"><b>${ag.throttleWaitS.toFixed(0)}s</b><span>Free-Tier Rate Wait</span></div>`;

  bindChartTooltips($("view-bench"));
}

// Dashboard stage tabs
document.querySelectorAll("#dash-tabs button").forEach((btn) => {
  btn.addEventListener("click", () => {
    const tab = btn.dataset.dtab;
    document.querySelectorAll("#dash-tabs button").forEach((b) => b.classList.toggle("on", b === btn));
    document.querySelectorAll(".dash-section").forEach((sec) => {
      sec.style.display = (tab === "all" || sec.dataset.dsec === tab) ? "block" : "none";
    });
  });
});

// ───────────────────────────── Live Benchmark Runners ─────────────────────────────
function tiles(items) {
  return '<div class="tiles">' + items.map((i) => `<div class="tile"><b>${i[1]}</b><span>${esc(i[0])}</span></div>`).join("") + "</div>";
}

async function runBenchmark(button, out, start, render) {
  button.disabled = true;
  out.innerHTML = '<div class="progress-line">Starting benchmark job…</div>';
  try {
    const job = await start();
    const result = await waitForJob(job.job_id, (p) => {
      out.innerHTML = `<div class="progress-line">Running… ${p.done}/${p.total || "?"} ${esc(p.current)}</div>`;
    });
    out.innerHTML = render(result);
  } catch (e) {
    out.innerHTML = `<div class="alert bad" style="margin-top:12px">${esc(e.message)}</div>`;
  } finally {
    button.disabled = false;
  }
}

$("b-speech").addEventListener("click", () => runBenchmark(
  $("b-speech"),
  $("b-speech-out"),
  () => postJSON("/api/speech/batch", {
    variant: $("b-variant").value,
    diarizer: $("b-diar").value,
    english_only: true,
    limit: Number($("b-limit").value),
  }),
  (r) => tiles([
    ["Word Error (WER)", pct(r.mean.wer)],
    ["Char Error (CER)", pct(r.mean.cer)],
    ["Speaker Error (DER)", pct(r.mean.der)],
    ["Agent ID", r.role_accuracy === null ? "–" : pct(r.role_accuracy, 0)],
    ["Calls", r.n],
  ])
    + `<div class="table-wrap"><table><thead><tr><th>Call</th><th>Format</th><th class="num">WER</th><th class="num">CER</th><th class="num">DER</th><th>Agent Found</th></tr></thead><tbody>`
    + r.rows.map((x) => `<tr><td><code>${esc(x.call_id)}</code></td><td>${esc(x.format)}</td><td class="num">${pct(x.wer)}</td><td class="num">${pct(x.cer)}</td><td class="num">${pct(x.der)}</td><td>${x.role_correct === null ? "–" : x.role_correct ? "Yes" : "No"}</td></tr>`).join("")
    + `</tbody></table></div>`
    + (r.errors.length ? `<div class="alert bad" style="margin-top:12px">${r.errors.length} call(s) failed: ${esc(r.errors[0].error)}</div>` : "")
    + `<p class="muted small">${esc(r.note)}</p>`
));

$("b-comp").addEventListener("click", () => runBenchmark(
  $("b-comp"),
  $("b-comp-out"),
  () => postJSON("/api/agent/eval", { split: $("b-split").value, use_llm: $("b-llm").value === "1" }),
  (r) => {
    const m = r.metrics.ALL;
    if (!m) return '<div class="alert bad">No results</div>';
    const q = m.binary_review_queue;
    const n = m.binary_non_compliant_strict;
    return tiles([
      ["Calls", m.calls],
      ["Accuracy", pct(m.accuracy)],
      ["Macro F1", f2(m.macro_f1)],
      ["Violations P", f2(n.precision)],
      ["Violations R", f2(n.recall)],
      ["Violations F1", f2(n.f1)],
      ["Review Queue F1", f2(q.f1)],
    ])
      + `<div class="table-wrap"><table><thead><tr><th>Class</th><th class="num">Precision</th><th class="num">Recall</th><th class="num">F1</th><th class="num">Calls</th></tr></thead><tbody>`
      + Object.keys(m.per_class).map((c) => `<tr><td>${esc(c)}</td><td class="num">${f2(m.per_class[c].precision)}</td><td class="num">${f2(m.per_class[c].recall)}</td><td class="num">${f2(m.per_class[c].f1)}</td><td class="num">${m.per_class[c].support}</td></tr>`).join("")
      + `</tbody></table></div><p class="muted small">${esc(r.caveats.join(" "))}</p>`;
  }
));

// ───────────────────────────── init ─────────────────────────────
refreshHealth();
setInterval(refreshHealth, 30000);
loadSamples().catch(() => {
  $("run-msg").textContent = "Backend offline — click 'Preview Interactive Demo' or open Evals Dashboard.";
});
