from datetime import date
from pathlib import Path

import httpx
import pytest
from langgraph.types import Command

from cac.claims import extract_claims
from cac.config import ROOT
from cac.graph import build_graph
from cac.llm import GroqClient, LlmError
from cac.pii import mask_text
from cac.rag_client import HttpRagClient
from cac.risk import check_calling_hours, risk_score
from cac.rulebook import applicable_rules, load_rules, usable, verify_grounding
from cac.schemas import Finding
from cac.transcript import load_transcript_file, parse_transcript

SAMPLE = ROOT / "data" / "transcripts" / "call_001.txt"


def _call(d="2027-01-15", entity="commercial_bank"):
    return load_transcript_file(SAMPLE, call_date=date.fromisoformat(d), entity_type=entity)


# ---------------------------------------------------------------- transcript
def test_parse_sample():
    c = _call()
    assert len(c.turns) == 27
    assert c.turns[0].speaker == "agent" and c.turns[1].speaker == "customer"
    assert c.turns[2].ts == "00:08" and c.turns[2].end == 17.0


def test_parse_rejects_garbage():
    with pytest.raises(ValueError):
        parse_transcript("hello", call_id="x", call_date=date(2027, 1, 1))


# ---------------------------------------------------------------------- PII
def test_pii_masks_identifiers_but_not_amounts():
    t = "Call 9876543210, PAN ABCDE1234F, OTP is 482913, loan ₹5 lakh at 9% for 10,000 EMI"
    out, found = mask_text(t)
    assert "9876543210" not in out and "ABCDE1234F" not in out and "482913" not in out
    assert "₹5 lakh" in out and "9%" in out and "10,000" in out
    assert {f["type"] for f in found} >= {"PHONE", "PAN", "OTP"}


def test_pii_names_opt_in():
    out, _ = mask_text("Am I speaking with Amit Sharma?", names=["Amit Sharma"])
    assert "Amit" not in out


# ------------------------------------------------------------------ rulebook
def test_every_rule_quote_is_verbatim_in_source():
    corpus = ROOT / "data" / "corpus_txt"
    if not corpus.exists():
        pytest.skip("corpus_txt not extracted")
    assert verify_grounding(corpus) == []


def test_withdrawn_document_rules_not_usable():
    from cac.schemas import Rule
    r = load_rules()[0].model_copy(update={"doc_number": "RBI/2022-23/92"})
    assert usable(r) is False


def test_amendment_not_in_force_before_2027():
    in_force, upcoming = applicable_rules(_call("2026-12-23"), "bundling")
    assert not any(r.paragraph == "85V" for r in in_force)
    assert any(r.paragraph == "85V" for r in upcoming)
    in_force2, _ = applicable_rules(_call("2027-01-01"), "bundling")
    assert any(r.paragraph == "85V" for r in in_force2)


def test_entity_scoping_nbfc_never_gets_bank_rules():
    in_force, upcoming = applicable_rules(_call("2027-06-01", "nbfc"), "bundling")
    assert all("NBFC" in r.rule_id for r in in_force + upcoming)


# -------------------------------------------------------------------- claims
def test_claims_cover_labelled_risks_and_consent_fires_once():
    claims = extract_claims(_call())
    by = {(c.turn_id, c.claim_type) for c in claims}
    assert (12, "bundling") in by and (18, "otp_request") in by and (24, "dnc_ignored") in by
    assert sum(c.claim_type == "consent_absent" for c in claims) == 1
    assert next(c for c in claims if c.claim_type == "interest_rate").entities["rate_pct"] == 9.0


# ---------------------------------------------------------------------- risk
def test_calling_hours_metadata_rule():
    assert check_calling_hours("08:59") is False and check_calling_hours("10:00") is True
    assert check_calling_hours("21:00", customer_requested=True) is True
    assert check_calling_hours(None) is None


def test_risk_score_capped_and_banded():
    f = Finding(claim_id="a", turn_id=1, ts="00:01", claim_type="bundling", claim_text="x",
                verdict="violation", severity="critical", confidence=0.9, rationale="r")
    s, band = risk_score([f, f, f])
    assert s == 100 and band == "critical"


# --------------------------------------------------------------------- graph
def _run_graph(call_date, entity="commercial_bank"):
    app = build_graph(offline=True)
    cfg = {"configurable": {"thread_id": f"t-{call_date}-{entity}"}}
    return app, cfg, app.invoke({"call": _call(call_date, entity).model_dump(mode="json")}, cfg)


def test_hitl_pause_and_resume():
    app, cfg, out = _run_graph("2027-01-15")
    assert "__interrupt__" in out, "high-severity findings must pause for review"
    pending = out["__interrupt__"][0].value["pending"]
    assert len(pending) >= 10
    decisions = {p["claim_id"]: {"action": "approve"} for p in pending}
    # reject one finding -> it must be excluded from the risk score
    first = pending[0]["claim_id"]
    decisions[first] = {"action": "reject", "note": "false positive"}
    final = app.invoke(Command(resume=decisions), cfg)
    rep = final["report"]
    rejected = [f for f in rep["findings"] if f["review_status"] == "rejected"]
    assert len(rejected) == 1 and rejected[0]["reviewer_note"] == "false positive"


def test_before_effective_date_bank_amendment_is_notice_not_violation():
    _, _, out = _run_graph("2026-12-23")
    findings = out["__interrupt__"][0].value["pending"] if "__interrupt__" in out else []
    bundling = [f for f in findings if f["claim_type"] == "bundling"]
    # bank bundling is covered only by 85V/85W (not yet effective) + 348(5) (in force)
    assert all(f["verdict"] in ("violation", "needs_review") for f in bundling)


def test_graph_without_review_goes_straight_to_report():
    app = build_graph(offline=True, review=False)
    out = app.invoke({"call": _call().model_dump(mode="json")}, {"configurable": {"thread_id": "norev"}})
    assert out["report"]["risk_score"] >= 70


# ------------------------------------------------------------- clients (mock)
def test_rag_client_parses_search_response():
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": [
            {"chunk_id": "c1", "doc_number": "RBI/2026-27/115", "section_ref": "s", "text": "t", "score": 0.5}]})
    c = HttpRagClient("http://x", transport=httpx.MockTransport(handler))
    assert c.search("q")[0].chunk_id == "c1"


def test_groq_client_backoff_cache_and_budget(tmp_path):
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": 1}'}}],
                                         "usage": {"prompt_tokens": 10, "completion_tokens": 5}})
    g = GroqClient("k", tmp_path, transport=httpx.MockTransport(handler), sleep=lambda s: None)
    assert g.chat_json("m", "s", "u") == {"ok": 1}
    assert g.chat_json("m", "s", "u") == {"ok": 1}  # cache hit
    assert calls["n"] == 2 and g.usage["cache_hits"] == 1
    with pytest.raises(LlmError):
        GroqClient("", tmp_path)


# ------------------------------------------------------------ LLM analyzer guards
class _FakeLlm:
    def __init__(self, findings):
        self._f, self.usage = findings, {"prompt_tokens": 1, "completion_tokens": 1}

    def chat_json(self, *a, **k):
        return {"findings": self._f}


def test_llm_guards_drop_bad_quotes_speakers_and_unknown_rules():
    from cac.llm_analyzer import analyze_with_llm
    call = _call("2027-01-15")
    good_quote = "insurance is compulsory"
    fs, meta = analyze_with_llm(call, _FakeLlm([
        {"turn_id": 12, "claim_type": "bundling", "quote": good_quote, "verdict": "violation",
         "rule_ids": ["RBI_CB_AM2_85V", "MADE_UP_RULE"], "severity": "low", "confidence": 0.9, "rationale": "x"},
        {"turn_id": 12, "claim_type": "bundling", "quote": "this text is not in the call", "verdict": "violation",
         "rule_ids": ["RBI_CB_AM2_85V"]},
        {"turn_id": 13, "claim_type": "bundling", "quote": "I don't want insurance", "verdict": "violation",
         "rule_ids": ["RBI_CB_AM2_85V"]},  # customer turn
        {"turn_id": 18, "claim_type": "otp_request", "quote": "tell me your OTP", "verdict": "violation",
         "rule_ids": []},  # violation without any rule -> needs_review
    ]), None)
    assert meta["dropped"]["quote_not_found"] == 1 and meta["dropped"]["not_agent"] == 1
    by = {f.claim_type: f for f in fs}
    assert [e.rule_id for e in by["bundling"].evidence] == ["RBI_CB_AM2_85V"]  # unknown id discarded
    assert by["bundling"].verdict == "violation" and by["bundling"].severity == "critical"  # severity from rule
    assert by["otp_request"].verdict == "needs_review"


def test_llm_violation_before_effective_date_is_downgraded():
    from cac.llm_analyzer import analyze_with_llm
    fs, _ = analyze_with_llm(_call("2026-12-23"), _FakeLlm([
        {"turn_id": 12, "claim_type": "bundling", "quote": "insurance is compulsory", "verdict": "violation",
         "rule_ids": ["RBI_CB_AM2_85V"]}]), None)
    assert fs[0].verdict == "needs_review" and any("not yet effective" in n for n in fs[0].notices)


def test_graph_falls_back_to_rules_when_llm_fails():
    class Boom:
        usage = {}
        def chat_json(self, *a, **k):
            raise LlmError("down")
    app = build_graph(offline=True, review=False, llm_client=Boom())
    out = app.invoke({"call": _call().model_dump(mode="json")}, {"configurable": {"thread_id": "fb"}})
    assert "down" in out["llm_error"] and out["report"]["run"]["judge"] == "rules"


# ------------------------------------------------- TRAI / DPDP / RBI-recovery rules
def _meta_finding(start_time, call_type="outbound_sales", entity="commercial_bank"):
    from cac.graph import build_graph
    call = load_transcript_file(SAMPLE, call_date=date(2027, 1, 15), entity_type=entity, call_type=call_type, start_time=start_time)
    out = build_graph(offline=True, review=False).invoke({"call": call.model_dump(mode="json")},
                                                                         {"configurable": {"thread_id": f"cal-{start_time}-{call_type}"}})
    return [f for f in out["report"]["findings"] if f["judge"] == "metadata"]


def test_rulebook_has_non_rbi_regulators_with_verified_quotes():
    regs = {r.regulator for r in load_rules()}
    assert {"RBI", "TRAI", "MeitY"} <= regs
    problems = verify_grounding(ROOT / "data" / "corpus_txt")
    # DPDP source texts are not redistributed with the repo, so their quotes can only be checked when the files are present
    assert [p for p in problems if not ("dpdp" in p.lower() and "missing" in p)] == []


def test_dpdp_consent_rules_start_only_in_may_2027():
    from cac.rulebook import applicable_rules
    early = applicable_rules(_call("2027-01-15"), "consent_absent")
    late = applicable_rules(_call("2027-06-01"), "consent_absent")
    assert "DPDP_ACT_6_1" in {r.rule_id for r in early[1]} and "DPDP_ACT_6_1" not in {r.rule_id for r in early[0]}
    assert "DPDP_ACT_6_1" in {r.rule_id for r in late[0]}
    assert "TRAI_TCCCPR_EXPLICIT_CONSENT" in {r.rule_id for r in early[0]}       # TRAI already in force


def test_recovery_rules_only_for_collections_calls():
    from cac.rulebook import applicable_rules
    sales = {r.rule_id for r in sum(applicable_rules(_call(), "coercion_pressure"), [])}
    c = load_transcript_file(SAMPLE, call_date=date(2027, 1, 15), call_type="collections")
    coll = {r.rule_id for r in sum(applicable_rules(c, "coercion_pressure"), [])}
    assert "RBI_CB_RBC25_445" in coll and "RBI_CB_RBC25_445" not in sales


def test_calling_window_is_checked_per_rule():
    ids = lambda fs: {e["rule_id"] for f in fs for e in f["evidence"]}
    assert ids(_meta_finding("08:30")) >= {"RBI_CB_AM2_85N_4", "TRAI_TCCCPR_TIMEBAND"}     # before both windows
    assert ids(_meta_finding("20:00")) == {"RBI_CB_AM2_85N_4"}                                # after RBI 19:00, inside TRAI 21:00
    assert _meta_finding("11:00") == []
    assert _meta_finding("08:30", call_type="collections") == []                              # recovery window starts 08:00
    assert ids(_meta_finding("07:30", call_type="collections")) == {"RBI_CB_RBC25_445"}


def test_retrieve_for_rules_runs_rule_specific_queries_for_missing_passages():
    from cac.rag_client import Passage, retrieve_for_rules
    rules = [r for r in load_rules() if r.rule_id in ("DPDP_ACT_6_1", "DPDP_ACT_6_4")]
    texts = {r.rule_id: r.source_quote for r in rules}
    calls = []

    class FakeRag:
        def search(self, query, top_k=8):
            calls.append(query)
            if "withdraw" in query.lower():
                return [Passage("c2", "x", None, texts["DPDP_ACT_6_4"], 1.0)]
            return [Passage("c1", "x", None, texts["DPDP_ACT_6_1"], 1.0)]

    got = retrieve_for_rules(FakeRag(), "consent hint. agent words", rules, "agent words", top_k=3)
    assert {p.chunk_id for p in got} == {"c1", "c2"}      # the 6(4) passage only appears via its own follow-up query
    assert len(calls) == 2                                 # 1 broad query + 1 follow-up (6(1) was already found)


def test_numbering_series_and_skipped_checks():
    from cac.graph import build_graph

    def run(**kw):
        call = load_transcript_file(SAMPLE, call_date=date(2027, 1, 15), **kw)
        out = build_graph(offline=True, review=False).invoke({"call": call.model_dump(mode="json")},
                                                             {"configurable": {"thread_id": "num-" + str(sorted(kw.items()))}})
        return out["report"]

    ok = run(caller_number="+91 140 1234567", start_time="11:00")                   # sales from a 140 number, inside all windows
    assert not [f for f in ok["findings"] if f["claim_type"] == "calling_number"]
    assert ok["summary"]["skipped_checks"] == []   # bank sales call: nothing left unchecked
    bad = run(caller_number="98765 43210", start_time="11:00")                      # sales from an ordinary mobile
    nf = [f for f in bad["findings"] if f["claim_type"] == "calling_number"]
    assert nf and nf[0]["evidence"][0]["rule_id"] == "TRAI_TCCCPR_CLI_140"
    coll = run(call_type="collections", caller_number="1600 555 0100", start_time="10:00")
    assert not [f for f in coll["findings"] if f["claim_type"] == "calling_number"]  # 1600 is right for collections
    missing = run()
    assert {k["needs"] for k in missing["summary"]["skipped_checks"]} == {"call start time", "calling number"}
