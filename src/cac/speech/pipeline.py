"""Audio -> transcript with speakers -> WER/CER/DER against the dataset's reference files."""
from __future__ import annotations

import bisect
import re
import time
from pathlib import Path

from cac.config import ROOT
from cac.speech.metrics import Segment, cer, der, parse_rttm, true_agent_label, wer
from cac.speech.roles import assign_roles

DATA = ROOT / "transcripts"
VARIANTS = {"telephony": "audio/telephony", "clean": "audio/clean_16k"}
_PREFIX = re.compile(r"^\s*\[[\d:]+\]\s*(?:Agent|Customer|Unknown)\s*:\s*", re.I | re.M)


def list_audio_calls() -> list[dict]:
    """Calls that have audio + RTTM + a reference transcript."""
    out = []
    rttm_dir = DATA / "audio" / "rttm"
    if not rttm_dir.exists():
        return out
    import json
    manifest = {}
    mf = DATA / "audio" / "audio_manifest.jsonl"
    if mf.exists():
        for line in mf.read_text(encoding="utf-8").splitlines():
            m = json.loads(line)
            manifest[m["call_id"]] = m
    for r in sorted(rttm_dir.glob("CALL_*.rttm")):
        cid = r.stem
        m = manifest.get(cid, {})
        out.append({
            "call_id": cid, "language": m.get("language"), "duration_s": m.get("duration_seconds"),
            "telephony_format": m.get("format"), "snr_agent_db": m.get("snr_agent_db"),
            "has_telephony": audio_path(cid, "telephony") is not None, "has_clean": audio_path(cid, "clean") is not None,
        })
    return out


def audio_path(call_id: str, variant: str) -> Path | None:
    d = DATA / VARIANTS[variant]
    hits = sorted(d.glob(f"{call_id}.*")) if variant == "clean" else sorted(d.glob(f"{call_id}_*"))
    return hits[0] if hits else None


def reference_text(call_id: str) -> str:
    f = DATA / "calls" / f"{call_id}.txt"
    if not f.exists():
        hits = sorted(DATA.glob(f"{call_id}_*.txt"))
        if not hits:
            raise FileNotFoundError(f"reference transcript for {call_id}")
        f = hits[0]
    return _PREFIX.sub("", f.read_text(encoding="utf-8")).replace("\n", " ")


def reference_rttm(call_id: str) -> list[Segment]:
    return parse_rttm((DATA / "audio" / "rttm" / f"{call_id}.rttm").read_text(encoding="utf-8"))


def _label_at(t: float, segs: list[Segment], starts: list[float]) -> str:
    i = bisect.bisect_right(starts, t) - 1
    for k in (i, i + 1):
        if 0 <= k < len(segs) and segs[k][0] - 0.5 <= t <= segs[k][1] + 0.5:
            return segs[k][2]
    return segs[max(i, 0)][2] if segs else "spk0"


def label_turns(words: list[dict], segs: list[Segment]) -> list[dict]:
    """Assign each ASR word to the diarization label at its midpoint and merge consecutive words per label."""
    if not words:
        return []
    segs = sorted(segs, key=lambda s: s[0])
    starts = [s[0] for s in segs]
    turns: list[dict] = []
    for w in words:
        lab = _label_at((w["start"] + w["end"]) / 2, segs, starts) if segs else "spk0"
        if turns and turns[-1]["label"] == lab:
            turns[-1]["text"] += " " + w["word"].strip()
            turns[-1]["end"] = w["end"]
        else:
            turns.append({"label": lab, "start": w["start"], "end": w["end"], "text": w["word"].strip()})
    return turns


def apply_roles(turns: list[dict], role_map: dict[str, str]) -> list[dict]:
    return [{**t, "speaker": role_map.get(t["label"], "customer")} for t in turns]


def turns_to_transcript(turns: list[dict]) -> str:
    return "\n".join(
        f"[{int(t['start']) // 60:02d}:{int(t['start']) % 60:02d}] {t['speaker'].capitalize()}: {t['text']}" for t in turns
    )


def transcribe_with_speakers(path: Path, asr, diarizer=None, language: str | None = "en",
                             role_llm=None, role_model: str | None = None, on_stage=None) -> dict:
    """Audio file -> speaker-labelled transcript. Needs no reference files, so it works for any upload.

    Steps: ASR (words + timestamps) -> diarization (who spoke when) -> merge words into turns -> LLM role assignment.
    Without a diarizer the result is a single block of text with no speaker information.
    `on_stage("asr" | "speakers")` is called as each stage starts (used by the UI progress display).
    """
    stage = on_stage or (lambda name: None)
    stage("asr")
    t0 = time.perf_counter()
    res = asr.transcribe(path, language=language)
    out: dict = {
        "audio_file": Path(path).name, "duration_s": res["duration"], "text": res["text"],
        "asr": {"provider": res["provider"], "model": res["model"], "cached": res.get("cached", False),
                "seconds": round(time.perf_counter() - t0, 2)},
        "diarizer": None, "roles": None, "turns": [], "transcript": "", "hyp_segments": [],
    }
    if diarizer is None:
        return out
    stage("speakers")
    t1 = time.perf_counter()
    hyp = diarizer.diarize(path)
    out["diarizer"] = {"name": diarizer.name, "seconds": round(time.perf_counter() - t1, 2), "segments": len(hyp)}
    out["hyp_segments"] = [(round(s, 2), round(e, 2), k) for s, e, k in hyp]
    raw = label_turns(res["words"], hyp)
    role_map, role_info = assign_roles(raw, role_llm, role_model)
    out["turns"] = apply_roles(raw, role_map)
    out["transcript"] = turns_to_transcript(out["turns"])
    out["roles"] = {**role_info, "agent_label": next((l for l, r in role_map.items() if r == "agent"), None)}
    return out


def evaluate_call(call_id: str, variant: str, asr, diarizer=None, language: str | None = "en",
                  role_llm=None, role_model: str | None = None, on_stage=None) -> dict:
    """Transcribe a bundled sample call and score it against its reference transcript and RTTM (WER / CER / DER)."""
    path = audio_path(call_id, variant)
    if path is None:
        raise FileNotFoundError(f"no {variant} audio for {call_id}")
    got = transcribe_with_speakers(path, asr, diarizer, language, role_llm, role_model, on_stage)
    ref_text = reference_text(call_id)
    ref_segs = reference_rttm(call_id)
    out: dict = {
        "call_id": call_id, "variant": variant, "audio_file": got["audio_file"], "asr": got["asr"],
        "duration_s": got["duration_s"], "reference_text": ref_text, "hypothesis_text": got["text"],
        **wer(ref_text, got["text"]), **cer(ref_text, got["text"]),
        "ref_segments": [(round(s, 2), round(e, 2), k) for s, e, k in ref_segs],
    }
    if diarizer is not None:
        hyp = [(a, b, k) for a, b, k in got["hyp_segments"]]
        out.update(der(ref_segs, hyp))
        truth = true_agent_label(ref_segs, hyp)
        assigned = got["roles"]["agent_label"]
        out.update(diarizer=got["diarizer"], hyp_segments=got["hyp_segments"], turns=got["turns"],
                   hyp_transcript=got["transcript"],
                   roles={**got["roles"], "true_agent_label": truth, "correct": (assigned == truth) if truth else None})
    return out
