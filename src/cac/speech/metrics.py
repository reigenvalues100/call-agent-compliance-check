"""WER / CER / DER implemented from scratch (no jiwer / pyannote.metrics dependency), unit-tested.

DER follows the standard definition: (missed + false alarm + speaker confusion) / total reference speech,
with an optimal one-to-one speaker mapping and a scoring collar around reference boundaries. Frame based
(10 ms), overlapping reference speech is supported.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
from scipy.optimize import linear_sum_assignment

Segment = tuple[float, float, str]  # start, end, speaker


# ---------------------------------------------------------------------------- text
def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("₹", " rs ").replace("%", " percent ")
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)           # 10,000 -> 10000
    text = re.sub(r"[^\w\s]|_", " ", text, flags=re.UNICODE)  # punctuation (keeps Devanagari letters)
    return re.sub(r"\s+", " ", text).strip()


def _edit_ops(ref: list[str], hyp: list[str]) -> tuple[int, int, int, int]:
    """Levenshtein with S/D/I breakdown. Returns (substitutions, deletions, insertions, ref_len)."""
    n, m = len(ref), len(hyp)
    if n == 0:
        return 0, 0, m, 0
    d = np.zeros((n + 1, m + 1), dtype=np.int32)
    d[:, 0] = np.arange(n + 1)
    d[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        ri = ref[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ri == hyp[j - 1] else 1
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + cost)
    i, j, s, dele, ins = n, m, 0, 0, 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and d[i, j] == d[i - 1, j - 1] + (0 if ref[i - 1] == hyp[j - 1] else 1):
            s += ref[i - 1] != hyp[j - 1]
            i, j = i - 1, j - 1
        elif i > 0 and d[i, j] == d[i - 1, j] + 1:
            dele += 1
            i -= 1
        else:
            ins += 1
            j -= 1
    return int(s), int(dele), int(ins), n


def wer(reference: str, hypothesis: str) -> dict:
    r, h = normalise(reference).split(), normalise(hypothesis).split()
    s, d, i, n = _edit_ops(r, h)
    return {"wer": round((s + d + i) / n, 4) if n else None, "subs": s, "dels": d, "ins": i, "ref_words": n}


def cer(reference: str, hypothesis: str) -> dict:
    r, h = list(normalise(reference).replace(" ", "")), list(normalise(hypothesis).replace(" ", ""))
    s, d, i, n = _edit_ops(r, h)
    return {"cer": round((s + d + i) / n, 4) if n else None, "ref_chars": n}


# --------------------------------------------------------------------------- RTTM
def parse_rttm(text: str) -> list[Segment]:
    segs: list[Segment] = []
    for line in text.splitlines():
        p = line.split()
        if len(p) >= 8 and p[0] == "SPEAKER":
            start, dur = float(p[3]), float(p[4])
            segs.append((start, start + dur, p[7]))
    return segs


# ---------------------------------------------------------------------------- DER
def der(ref: list[Segment], hyp: list[Segment], collar: float = 0.25, step: float = 0.01) -> dict:
    if not ref:
        raise ValueError("empty reference")
    horizon = max(max(e for _, e, _ in ref), max((e for _, e, _ in hyp), default=0.0)) + 1.0
    n = int(horizon / step) + 1

    def label_arrays(segs: list[Segment]) -> dict[str, np.ndarray]:
        out: dict[str, np.ndarray] = {}
        for s, e, spk in segs:
            a = out.setdefault(spk, np.zeros(n, dtype=bool))
            a[int(round(s / step)): int(round(e / step))] = True
        return out

    R, H = label_arrays(ref), label_arrays(hyp)
    score = np.ones(n, dtype=bool)
    c = int(round(collar / step))
    for s, e, _ in ref:  # no-score zones around every reference boundary
        for b in (int(round(s / step)), int(round(e / step))):
            score[max(0, b - c): b + c] = False

    rk, hk = list(R), list(H)
    nref = np.sum([R[k] for k in rk], axis=0).astype(np.int32) if rk else np.zeros(n, np.int32)
    nhyp = np.sum([H[k] for k in hk], axis=0).astype(np.int32) if hk else np.zeros(n, np.int32)
    correct = 0
    if rk and hk:
        M = np.array([[np.sum(R[r] & H[h] & score) for h in hk] for r in rk], dtype=np.int64)
        ri, hi = linear_sum_assignment(-M)
        correct = int(M[ri, hi].sum())
    total = int(nref[score].sum())
    miss = int(np.maximum(nref - nhyp, 0)[score].sum())
    fa = int(np.maximum(nhyp - nref, 0)[score].sum())
    conf = int(np.minimum(nref, nhyp)[score].sum()) - correct
    f = step
    return {
        "der": round((miss + fa + conf) / total, 4) if total else None,
        "missed": round(miss * f / max(total * f, 1e-9), 4), "false_alarm": round(fa * f / max(total * f, 1e-9), 4),
        "confusion": round(conf * f / max(total * f, 1e-9), 4), "ref_speech_s": round(total * f, 2),
        "collar_s": collar,
    }


def true_agent_label(ref: list[Segment], hyp: list[Segment], agent_name: str = "Agent") -> str | None:
    """Hypothesis label that overlaps the reference agent the most (used to score role assignment)."""
    best, best_ov = None, 0.0
    for lab in {h[2] for h in hyp}:
        ov = sum(max(0.0, min(e1, e2) - max(s1, s2)) for s1, e1, k in ref if k == agent_name
                 for s2, e2, l in hyp if l == lab)
        if ov > best_ov:
            best, best_ov = lab, ov
    return best
