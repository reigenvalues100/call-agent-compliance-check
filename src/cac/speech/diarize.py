"""Speaker diarization providers.

* `AgglomerativeDiarizer` (always available): energy VAD -> 1 s windows -> MFCC + pitch statistics ->
  scikit-learn AgglomerativeClustering (Ward) with a two-speaker prior -> merged segments. Unit of analysis is a
  window, so a Whisper segment that spans a speaker change is still split correctly.
* `EcapaDiarizer`: SpeechBrain ECAPA speaker embeddings + the same clustering (needs torch + speechbrain).
  (pyannote.audio was dropped: gated model + HF token, never exercised here.)
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from sklearn.cluster import AgglomerativeClustering
from sklearn.preprocessing import StandardScaler

from cac.speech.metrics import Segment

SR = 16000


class DiarizeError(RuntimeError):
    pass


def load_audio(path: str | Path, sr: int = SR) -> np.ndarray:
    x, fs = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if fs != sr:
        from math import gcd
        g = gcd(int(fs), sr)
        x = resample_poly(x, sr // g, int(fs) // g).astype("float32")
    return x


def _pitch(win: np.ndarray, sr: int) -> float:
    """Median F0 over 40 ms frames via autocorrelation (70-400 Hz); 0 if unvoiced."""
    n, hop = int(0.04 * sr), int(0.02 * sr)
    lo, hi = sr // 400, sr // 70
    f0s = []
    for i in range(0, len(win) - n, hop):
        f = win[i:i + n] - win[i:i + n].mean()
        if np.sqrt((f ** 2).mean()) < 0.01:
            continue
        ac = np.correlate(f, f, mode="full")[n - 1:]
        if ac[0] <= 0:
            continue
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.3:
            f0s.append(sr / k)
    return float(np.median(f0s)) if f0s else 0.0


def _features(win: np.ndarray, sr: int) -> np.ndarray:
    """13 MFCC means + median pitch repeated 3x (up-weights pitch, which separates the two voices best)."""
    from python_speech_features import mfcc
    m = mfcc(win, samplerate=sr, numcep=13, nfilt=26, nfft=512)
    p = _pitch(win, sr)
    return np.concatenate([m.mean(axis=0), [p, p, p]])


class AgglomerativeDiarizer:
    """Config chosen on 4 calls (CALL_00001/03/05/08; mean DER 0.04 clean / 0.14 telephony). Report on the rest."""
    name = "agglomerative-mfcc"

    def __init__(self, n_speakers: int = 2, win_s: float = 0.75, hop_s: float = 0.25,
                 smooth: int = 7, min_rms: float = 0.01):
        self.n_speakers, self.win_s, self.hop_s, self.smooth, self.min_rms = n_speakers, win_s, hop_s, smooth, min_rms

    def diarize(self, path: str | Path) -> list[Segment]:
        from scipy.ndimage import median_filter
        x = load_audio(path)
        w, h = int(self.win_s * SR), int(self.hop_s * SR)
        feats, spans = [], []
        for i in range(0, max(len(x) - w // 2, 1), h):
            win = x[i:i + w]
            if len(win) < w // 2 or np.sqrt((win ** 2).mean()) < self.min_rms:
                continue
            feats.append(_features(win, SR))
            spans.append((i / SR, min(i + w, len(x)) / SR))
        if not feats:
            return []
        if len(feats) < self.n_speakers + 1:
            labels = np.zeros(len(feats), dtype=int)
        else:
            Z = StandardScaler().fit_transform(np.array(feats))
            labels = AgglomerativeClustering(n_clusters=self.n_speakers, linkage="ward").fit_predict(Z)
            if self.smooth > 1:
                labels = median_filter(labels, size=self.smooth, mode="nearest")
        segs: list[Segment] = []
        for (s, e), lab in zip(spans, labels):
            spk = f"spk{lab}"
            if segs and segs[-1][2] == spk and s - segs[-1][1] < 0.3:
                segs[-1] = (segs[-1][0], e, spk)
            else:
                segs.append((s, e, spk))
        return segs


class EcapaDiarizer:
    """Speaker-embedding diarizer: SpeechBrain ECAPA-TDNN (192-d, ungated, CPU) per sliding window ->
    scikit-learn AgglomerativeClustering (two-speaker prior) -> median smoothing -> merged segments.
    Roles (agent/customer) are decided afterwards from the text, see speech/roles.py."""
    name = "ecapa-agglomerative"
    _model = None

    def __init__(self, n_speakers: int = 2, win_s: float = 1.0, hop_s: float = 0.25, linkage: str = "ward",
                 smooth: int = 5, min_rms: float = 0.01):
        self.n_speakers, self.win_s, self.hop_s = n_speakers, win_s, hop_s
        self.linkage, self.smooth, self.min_rms = linkage, smooth, min_rms

    @classmethod
    def _encoder(cls):
        if cls._model is None:
            try:
                from speechbrain.inference.speaker import EncoderClassifier
                from speechbrain.utils.fetching import LocalStrategy
            except ImportError as exc:
                raise DiarizeError("speechbrain/torch not installed (pip install torch torchaudio speechbrain)") from exc
            from cac.config import ROOT
            cls._model = EncoderClassifier.from_hparams(
                source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(ROOT / ".cache" / "ecapa"),
                run_opts={"device": "cpu"}, local_strategy=LocalStrategy.COPY)
        return cls._model

    def embed_windows(self, x: np.ndarray) -> tuple[np.ndarray, list[tuple[float, float]]]:
        import torch
        w, h = int(self.win_s * SR), int(self.hop_s * SR)
        wins, spans = [], []
        for i in range(0, max(len(x) - w // 2, 1), h):
            seg = x[i:i + w]
            if len(seg) < w // 2 or np.sqrt((seg ** 2).mean()) < self.min_rms:
                continue
            if len(seg) < w:
                seg = np.pad(seg, (0, w - len(seg)))
            wins.append(seg)
            spans.append((i / SR, min(i + w, len(x)) / SR))
        if not wins:
            return np.zeros((0, 192)), []
        enc, out = self._encoder(), []
        with torch.no_grad():
            for b in range(0, len(wins), 64):
                out.append(enc.encode_batch(torch.from_numpy(np.stack(wins[b:b + 64]))).squeeze(1).numpy())
        return np.concatenate(out), spans

    def diarize(self, path: str | Path) -> list[Segment]:
        from scipy.ndimage import median_filter
        from sklearn.preprocessing import normalize
        E, spans = self.embed_windows(load_audio(path))
        if len(E) == 0:
            return []
        if len(E) < self.n_speakers + 1:
            labels = np.zeros(len(E), dtype=int)
        else:
            labels = AgglomerativeClustering(
                n_clusters=self.n_speakers, linkage=self.linkage,
                metric="euclidean" if self.linkage == "ward" else "cosine").fit_predict(normalize(E))
            if self.smooth > 1:
                labels = median_filter(labels, size=self.smooth, mode="nearest")
        segs: list[Segment] = []
        for (s, e), lab in zip(spans, labels):
            spk = f"spk{lab}"
            if segs and segs[-1][2] == spk and s - segs[-1][1] < 0.3:
                segs[-1] = (segs[-1][0], e, spk)
            else:
                segs.append((s, e, spk))
        return segs


def get_diarizer(name: str):
    if name == "ecapa":
        return EcapaDiarizer()
    if name == "agglomerative":
        return AgglomerativeDiarizer()
    raise DiarizeError(f"unknown diarizer '{name}'")


def diarizer_status() -> dict:
    status = {"agglomerative": {"available": True, "note": "MFCC+pitch windows, sklearn Ward clustering (no deep model)"}}
    try:
        import speechbrain  # noqa: F401
        import torch  # noqa: F401
        status["ecapa"] = {"available": True, "note": "SpeechBrain ECAPA-TDNN embeddings + agglomerative clustering"}
    except ImportError:
        status["ecapa"] = {"available": False, "note": "pip install torch torchaudio speechbrain"}
    return status
