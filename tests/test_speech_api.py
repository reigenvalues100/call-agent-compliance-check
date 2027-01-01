import os
import re

import pytest

from cac.config import ROOT
from cac.speech.metrics import cer, der, normalise, parse_rttm, wer

os.environ["CAC_AUTOSTART_RAG"] = "0"  # tests never spawn the RAG service


# ----------------------------------------------------------------- WER / CER
def test_wer_known_values():
    assert wer("a b c d", "a b c d")["wer"] == 0.0
    r = wer("the cat sat", "the dog sat")
    assert r["subs"] == 1 and r["wer"] == pytest.approx(0.3333, abs=1e-3)
    r = wer("one two three four", "one three four five six")
    assert (r["subs"], r["dels"], r["ins"]) == (0, 1, 2) or r["wer"] == pytest.approx(0.75)  # alignments tie
    assert wer("", "x")["wer"] is None


def test_normalise_handles_money_and_punctuation():
    assert normalise("Your ₹5 lakh loan, at 9%!") == "your rs 5 lakh loan at 9 percent"
    assert normalise("EMI ₹10,000") == "emi rs 10000"


def test_cer():
    assert cer("abc", "abd")["cer"] == pytest.approx(0.3333, abs=1e-3)


# ------------------------------------------------------------------------ DER
REF = [(0.0, 5.0, "Agent"), (5.0, 10.0, "Customer")]


def test_der_perfect_and_label_swap_invariant():
    assert der(REF, [(0, 5, "x"), (5, 10, "y")])["der"] == 0.0
    assert der(REF, [(0, 5, "y"), (5, 10, "x")])["der"] == 0.0  # optimal mapping


def test_der_one_speaker_is_about_half_confusion():
    r = der(REF, [(0, 10, "x")])
    assert 0.45 <= r["der"] <= 0.55 and r["confusion"] > 0.4 and r["missed"] == 0


def test_der_missed_and_false_alarm():
    assert der(REF, [(0, 5, "x")])["missed"] > 0.4
    assert der([(0, 5, "A")], [(0, 5, "x"), (6, 9, "x")])["false_alarm"] > 0.5


def test_parse_rttm_real_file():
    f = ROOT / "transcripts" / "audio" / "rttm" / "CALL_00001.rttm"
    if not f.exists():
        pytest.skip("dataset not present")
    segs = parse_rttm(f.read_text(encoding="utf-8"))
    assert segs[0][2] == "Agent" and segs[0][0] == pytest.approx(0.244)


# --------------------------------------------------------------------- output
def test_summarise_three_class_metrics():
    from cac.evalcore import summarise
    rows = [
        {"gold": "NON_COMPLIANT", "pred": "NON_COMPLIANT", "language": "English", "gold_ts": [5], "flagged_ts": [5]},
        {"gold": "NON_COMPLIANT", "pred": "COMPLIANT", "language": "English", "gold_ts": [9], "flagged_ts": []},
        {"gold": "COMPLIANT", "pred": "INSUFFICIENT_EVIDENCE", "language": "Hinglish", "gold_ts": [], "flagged_ts": []},
        {"gold": "COMPLIANT", "pred": "COMPLIANT", "language": "Hinglish", "gold_ts": [], "flagged_ts": []},
    ]
    m = summarise(rows)["ALL"]
    assert m["confusion"]["NON_COMPLIANT"]["COMPLIANT"] == 1
    assert m["per_class"]["NON_COMPLIANT"]["precision"] == 1.0 and m["per_class"]["NON_COMPLIANT"]["recall"] == 0.5
    assert m["binary_review_queue"]["fp"] == 1 and m["turn_recall"] == 0.5


# ------------------------------------------------------------------------ API
@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from cac.api.main import app
    with TestClient(app) as c:
        yield c


def test_index_and_status(client):
    r = client.get("/")
    assert r.status_code == 200 and "Check a call" in r.text and "/static/app.js" in r.text
    for asset in ("/static/app.js", "/static/app.css"):
        assert client.get(asset).status_code == 200
    s = client.get("/api/status").json()
    assert s["rulebook_rules"] == 27 and "agglomerative" in s["diarizers"]


def test_rules_endpoint_respects_date_and_entity(client):
    before = client.get("/api/rag/rules", params={"category": "bundling", "entity": "commercial_bank", "call_date": "2026-12-23"}).json()
    after = client.get("/api/rag/rules", params={"category": "bundling", "entity": "commercial_bank", "call_date": "2027-02-01"}).json()
    v = lambda d: {x["paragraph"]: x["in_force"] for x in d["rules"]}
    assert v(before)["85V"] is False and v(after)["85V"] is True
    nbfc = client.get("/api/rag/rules", params={"category": "bundling", "entity": "nbfc"}).json()
    assert all("nbfc" in x["applicability"] for x in nbfc["rules"])


def test_agent_analyze_pause_resume_structured_output(client):
    text = (ROOT / "data" / "transcripts" / "call_001.txt").read_text(encoding="utf-8")
    r = client.post("/api/agent/analyze", json={"transcript": text, "call_id": "t1", "entity": "commercial_bank",
                                                  "call_date": "2027-01-15", "use_llm": False, "use_rag": False}).json()
    assert r["status"] == "awaiting_review" and r["pending"]
    assert r["structured"]["hitl"]["awaiting_review"] is True
    decisions = {p["claim_id"]: {"action": "reject", "note": "test"} for p in r["pending"]}
    fin = client.post("/api/agent/review", json={"thread_id": r["thread_id"], "decisions": decisions}).json()
    s = fin["structured"]
    assert fin["status"] == "complete" and s["overall_status"] in ("NON_COMPLIANT", "INSUFFICIENT_EVIDENCE", "COMPLIANT")
    assert all(a["verdict"] in ("VIOLATION", "COMPLIANT", "INSUFFICIENT_EVIDENCE") for a in s["annotations"])
    assert client.post("/api/agent/review", json={"thread_id": r["thread_id"], "decisions": {}}).status_code == 404


def test_agent_analyze_requires_key_for_llm_and_valid_transcript(client, monkeypatch):
    from cac.config import get_settings
    monkeypatch.setattr(get_settings(), "groq_api_key", "")
    assert client.post("/api/agent/analyze", json={"transcript": "[00:00] Agent: hello there friend", "use_llm": True}).status_code == 400
    assert client.post("/api/agent/analyze", json={"transcript": "no timestamps at all here", "use_llm": False}).status_code == 400


def test_agent_eval_job_rules_mode(client):
    import time
    ds = ROOT / "transcripts" / "dataset_100.jsonl"
    if not ds.exists():
        pytest.skip("dataset not present")
    jid = client.post("/api/agent/eval", json={"split": "dev", "use_llm": False, "limit": 4}).json()["job_id"]
    for _ in range(60):
        j = client.get(f"/api/jobs/{jid}").json()
        if j["status"] != "running":
            break
        time.sleep(0.5)
    assert j["status"] == "done", j
    assert "ALL" in j["result"]["metrics"] and j["result"]["config"]["mode"] == "rules"


def _wait(client, jid, tries=120):
    import time
    for _ in range(tries):
        j = client.get(f"/api/jobs/{jid}").json()
        if j["status"] != "running":
            return j
        time.sleep(0.5)
    raise AssertionError("job did not finish")


def test_frontend_script_balanced():
    root = ROOT / "src" / "cac" / "web"
    js = (root / "app.js").read_text(encoding="utf-8")
    assert js.count("{") == js.count("}") and js.count("(") == js.count(")")
    html = (root / "index.html").read_text(encoding="utf-8")
    for needed in re.findall(r'\$\("([\w-]+)"\)', js):
        assert needed == "review-done" or f'id="{needed}"' in html, needed   # review-done is created at run time


def test_pipeline_transcript_flow_end_to_end(client):
    text = (ROOT / "data" / "transcripts" / "call_001.txt").read_text(encoding="utf-8")
    start = client.post("/api/pipeline/run", data={"source": "transcript", "transcript": text, "use_llm": "false"}).json()
    assert start["steps"] == ["Check compliance"]
    job = _wait(client, start["job_id"])
    assert job["status"] == "done", job
    res = job["result"]
    assert res["speech"] is None and res["analysis"]["status"] in ("awaiting_review", "complete")
    assert res["analysis"]["structured"]["overall_status"] in ("NON_COMPLIANT", "INSUFFICIENT_EVIDENCE", "COMPLIANT")


def test_pipeline_rejects_bad_input(client):
    assert client.post("/api/pipeline/run", data={"source": "transcript", "transcript": "x"}).status_code == 400
    assert client.post("/api/pipeline/run", data={"source": "audio_upload"}).status_code == 400
    bad = client.post("/api/pipeline/run", data={"source": "audio_upload"}, files={"file": ("notes.txt", b"hello", "text/plain")})
    assert bad.status_code == 400 and "Unsupported" in bad.json()["detail"]
    assert client.post("/api/pipeline/run", data={"source": "audio_sample", "sample_id": "NOPE"}).status_code == 400


# ------------------------------------------------------------------- roles
class _FakeRoleLlm:
    def __init__(self, answer=None, boom=False):
        self.answer, self.boom = answer, boom

    def chat_json(self, *a, **k):
        if self.boom:
            raise RuntimeError("down")
        return self.answer


TURNS = [{"label": "spk0", "text": "Hello, am I speaking with Mr Rao?"}, {"label": "spk1", "text": "Yes, who is this?"}]


def test_roles_llm_decision_overrides_first_speaker():
    from cac.speech.roles import assign_roles
    # spk1 opened this (hypothetical inbound) call, but the LLM says spk0 is the agent
    m, info = assign_roles(TURNS, _FakeRoleLlm({"agent": "spk1", "customer": "spk0", "confidence": 0.9, "reason": "r"}), "m")
    assert m == {"spk1": "agent", "spk0": "customer"} and info["method"] == "llm"


def test_roles_fall_back_when_llm_inconsistent_or_down():
    from cac.speech.roles import assign_roles
    for client in (_FakeRoleLlm({"agent": "spkX", "customer": "spk0"}), _FakeRoleLlm({"agent": "spk0", "customer": "spk0"}),
                   _FakeRoleLlm(boom=True), None):
        m, info = assign_roles(TURNS, client, "m")
        assert m == {"spk0": "agent", "spk1": "customer"} and info["method"] == "heuristic"


def test_true_agent_label_by_overlap():
    from cac.speech.metrics import true_agent_label
    ref = [(0, 5, "Agent"), (5, 10, "Customer")]
    assert true_agent_label(ref, [(0, 4.5, "x"), (5, 10, "y")]) == "x"
    assert true_agent_label(ref, [(0, 4.5, "y"), (5, 10, "x")]) == "y"


def test_diarizer_registry_and_status():
    from cac.speech.diarize import DiarizeError, diarizer_status, get_diarizer
    assert {"agglomerative", "ecapa"} <= set(diarizer_status())
    with pytest.raises(DiarizeError):
        get_diarizer("pyannote")  # intentionally removed


def test_speech_api_rejects_removed_pyannote_option(client):
    r = client.post("/api/speech/eval", json={"call_id": "CALL_00001", "diarizer": "pyannote"})
    assert r.status_code == 422
