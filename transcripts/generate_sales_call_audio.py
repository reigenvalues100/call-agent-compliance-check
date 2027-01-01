"""Convert synthetic RBI sales-call transcripts into realistic, noisy telephony audio.

Free stack:
  - edge-tts (Microsoft Neural Indian English + Hindi/Hinglish voices, no API key)
  - numpy / scipy (bandpass filtering, call-center/fan/traffic noise, overlaps)
  - imageio-ffmpeg (portable ffmpeg binary for G.711 A-law/u-law, MP3, Opus/OGG)

Outputs (under C:\\Users\\droxr\\OneDrive\\Desktop\\transcripts\\audio\\):
  - telephony/<CALL_ID>_<format>.<ext>  (noisy PSTN/archive/VoIP audio)
  - clean_16k/<CALL_ID>.wav               (clean 16 kHz mono reference for WER delta)
  - rttm/<CALL_ID>.rttm                   (exact ground-truth speaker timestamps for DER)
  - stereo_dual/<CALL_ID>_stereo.wav      (optional L=Agent, R=Customer)
  - audio_manifest.jsonl                  (metadata per call: format, SNR, noise, voices, duration)

Usage:
  python generate_sales_call_audio.py --limit 3
  python generate_sales_call_audio.py --ids CALL_00001 CALL_00002 CALL_00003
  python generate_sales_call_audio.py                # all 101 calls (resumable!)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parent
CALLS_DIR = ROOT / "calls"
JSONL_PATH = ROOT / "dataset_100.jsonl"
AUDIO_DIR = ROOT / "audio"
TELEPHONY_DIR = AUDIO_DIR / "telephony"
CLEAN_DIR = AUDIO_DIR / "clean_16k"
RTTM_DIR = AUDIO_DIR / "rttm"
STEREO_DIR = AUDIO_DIR / "stereo_dual"
MANIFEST_PATH = AUDIO_DIR / "audio_manifest.jsonl"

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 16000
TURN_RE = re.compile(r"^\[(\d{1,2}:\d{2})\]\s*(Agent|Customer):\s*(.+)$")

ENGLISH_VOICES = {
    "male": ["en-IN-PrabhatNeural"],
    "female": ["en-IN-NeerjaNeural"],
}
HINGLISH_VOICES = {
    "male": ["hi-IN-MadhurNeural"],
    "female": ["hi-IN-SwaraNeural"],
}

# Rotate real-world sales-call recording formats across the dataset
FORMAT_PROFILES = [
    {"name": "pstn_8k_alaw", "suffix": "_8k_alaw.wav", "args": ["-ar", "8000", "-ac", "1", "-c:a", "pcm_alaw"]},
    {"name": "pstn_8k_mulaw", "suffix": "_8k_mulaw.wav", "args": ["-ar", "8000", "-ac", "1", "-c:a", "pcm_mulaw"]},
    {"name": "archive_mp3_32k", "suffix": "_8k_32k.mp3", "args": ["-ar", "8000", "-ac", "1", "-b:a", "32k"]},
    {"name": "archive_mp3_48k", "suffix": "_16k_48k.mp3", "args": ["-ar", "16000", "-ac", "1", "-b:a", "48k"]},
    {"name": "voip_opus_20k", "suffix": "_16k_20k.ogg", "args": ["-ar", "16000", "-ac", "1", "-c:a", "libopus", "-b:a", "20k"]},
]

NOISE_PROFILES = [
    ("call_center_babble", (11.0, 17.0)),
    ("traffic_street", (9.0, 15.0)),
    ("home_fan_tv", (13.0, 20.0)),
    ("quiet_office", (20.0, 25.0)),
]


def load_metadata() -> dict[str, dict]:
    meta: dict[str, dict] = {
        "CALL_00001": {"language": "English", "product": "Personal Loan", "overall_status": "NON_COMPLIANT"}
    }
    if JSONL_PATH.exists():
        for line in JSONL_PATH.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            meta[row["call_id"]] = {
                "language": row.get("language", "English"),
                "product": row.get("product", "Unknown"),
                "overall_status": row.get("overall_status", "UNKNOWN"),
            }
    return meta


def list_transcript_files() -> list[tuple[str, Path]]:
    items: list[tuple[str, Path]] = []
    sample = ROOT / "CALL_00001_non_compliant_personal_loan.txt"
    if sample.exists():
        items.append(("CALL_00001", sample))
    if CALLS_DIR.exists():
        for p in sorted(CALLS_DIR.glob("CALL_*.txt")):
            items.append((p.stem, p))
    return items


def parse_turns(txt_path: Path) -> list[tuple[str, str]]:
    turns: list[tuple[str, str]] = []
    for raw in txt_path.read_text(encoding="utf-8").splitlines():
        m = TURN_RE.match(raw.strip())
        if m:
            turns.append((m.group(2), m.group(3).strip()))
    return turns


def normalize_for_tts(text: str) -> str:
    """Lightly clean currency symbols / shorthand so TTS reads Indian figures cleanly."""
    text = text.replace("₹", "rupees ")
    text = text.replace("—", ", ")
    text = text.replace("–", " to ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def bandpass(x: np.ndarray, sr: int = SR, low: float = 300.0, high: float = 3400.0) -> np.ndarray:
    sos = butter(4, [low, high], btype="bandpass", fs=sr, output="sos")
    return sosfilt(sos, x)


def pink_like_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    white = rng.standard_normal(n)
    # 1-pole low-pass shapes white -> warm pink/brownish ambience
    sos = butter(2, 900.0, btype="low", fs=SR, output="sos")
    return sosfilt(sos, white)


def make_noise(profile: str, n: int, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(n) / SR
    if profile == "call_center_babble":
        base = pink_like_noise(n, rng)
        # Slow syllabic amplitude modulation like distant background agents talking
        mod = 0.55 + 0.45 * np.sin(2 * np.pi * 2.3 * t) * np.sin(2 * np.pi * 0.41 * t)
        babble = bandpass(base * mod, SR, 250.0, 2800.0)
        hvac = 0.12 * np.sin(2 * np.pi * 100.0 * t)
        # Occasional faint keyboard tap
        clicks = np.zeros(n)
        for _ in range(max(1, n // (SR * 3))):
            pos = int(rng.integers(0, max(1, n - 400)))
            clicks[pos : pos + 200] += 0.18 * rng.standard_normal(200) * np.hanning(200)
        return babble + hvac + clicks
    if profile == "traffic_street":
        rumble = sosfilt(butter(2, 260.0, btype="low", fs=SR, output="sos"), rng.standard_normal(n))
        air = 0.35 * pink_like_noise(n, rng)
        noise = 1.4 * rumble + air
        # Optional brief distant horn
        if n > SR * 5 and rng.random() < 0.7:
            pos = int(rng.integers(SR, n - SR * 2))
            dur = int(rng.uniform(0.25, 0.55) * SR)
            ht = np.arange(dur) / SR
            horn = 0.16 * (np.sin(2 * np.pi * 420.0 * ht) + 0.6 * np.sin(2 * np.pi * 525.0 * ht))
            noise[pos : pos + dur] += horn * np.hanning(dur)
        return noise
    if profile == "home_fan_tv":
        fan = 0.28 * np.sin(2 * np.pi * 100.0 * t) + 0.12 * np.sin(2 * np.pi * 200.0 * t)
        room = 0.45 * pink_like_noise(n, rng)
        tv = 0.25 * bandpass(pink_like_noise(n, rng), SR, 400.0, 2400.0) * (0.6 + 0.4 * np.sin(2 * np.pi * 1.4 * t))
        return fan + room + tv
    # quiet_office
    return 0.35 * pink_like_noise(n, rng) + 0.06 * np.sin(2 * np.pi * 100.0 * t)


def mix_snr(signal: np.ndarray, noise: np.ndarray, snr_db: float) -> np.ndarray:
    sig_pow = float(np.mean(signal**2)) + 1e-9
    noise_pow = float(np.mean(noise**2)) + 1e-9
    scale = np.sqrt(sig_pow / (noise_pow * (10.0 ** (snr_db / 10.0))))
    mixed = signal + noise * scale
    # Subtle soft-limiter to emulate telephony AGC/clipping without harsh distortion
    return np.tanh(mixed * 1.05) * 0.92


def run_ffmpeg(args: list[str]) -> None:
    proc = subprocess.run(
        [FFMPEG, "-y", *args],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {proc.stderr[-400:]}")


async def synth_turn_wav(text: str, voice: str, rate: str, tmp_dir: Path, idx: int, retries: int = 3) -> np.ndarray:
    mp3_path = tmp_dir / f"turn_{idx}.mp3"
    wav_path = tmp_dir / f"turn_{idx}.wav"
    spoken = normalize_for_tts(text)

    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            await edge_tts.Communicate(spoken, voice, rate=rate).save(str(mp3_path))
            run_ffmpeg(["-i", str(mp3_path), "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(wav_path)])
            audio, _ = sf.read(wav_path, dtype="float32")
            # Trim excess TTS trailing/leading silence (>20ms threshold)
            if audio.ndim > 1:
                audio = audio[:, 0]
            peak = float(np.max(np.abs(audio))) + 1e-9
            nz = np.where(np.abs(audio) > peak * 0.015)[0]
            if len(nz) > 0:
                pad = int(0.04 * SR)
                start = max(0, int(nz[0]) - pad)
                end = min(len(audio), int(nz[-1]) + pad)
                audio = audio[start:end]
            # Normalize per-turn loudness gently
            rms = float(np.sqrt(np.mean(audio**2))) + 1e-9
            audio = np.clip(audio * (0.12 / rms), -0.95, 0.95)
            return audio
        except Exception as exc:  # pragma: no cover - network retry path
            last_err = exc
            if attempt < retries:
                await asyncio.sleep(1.2 * attempt)
    raise RuntimeError(f"TTS failed after {retries} retries for voice={voice}: {last_err}")


def pick_voices(language: str, rng: random.Random) -> tuple[str, str]:
    pool = HINGLISH_VOICES if language.lower() == "hinglish" else ENGLISH_VOICES
    agent_gender = rng.choice(["male", "female"])
    customer_gender = "female" if agent_gender == "male" else "male"
    return rng.choice(pool[agent_gender]), rng.choice(pool[customer_gender])


def call_index(call_id: str) -> int:
    m = re.search(r"(\d+)$", call_id)
    return int(m.group(1)) if m else 0


async def process_call(
    call_id: str,
    txt_path: Path,
    meta: dict,
    save_clean: bool,
    save_stereo: bool,
    overwrite: bool,
    turn_delay: float,
) -> dict | None:
    idx = call_index(call_id)
    fmt = FORMAT_PROFILES[idx % len(FORMAT_PROFILES)]
    noise_agent_profile, snr_range_a = NOISE_PROFILES[0 if idx % 3 != 2 else 3]
    noise_cust_profile, snr_range_c = NOISE_PROFILES[1 + (idx % 3)]

    tel_path = TELEPHONY_DIR / f"{call_id}{fmt['suffix']}"
    clean_path = CLEAN_DIR / f"{call_id}.wav"
    rttm_path = RTTM_DIR / f"{call_id}.rttm"
    stereo_path = STEREO_DIR / f"{call_id}_stereo.wav"

    if (
        not overwrite
        and tel_path.exists()
        and rttm_path.exists()
        and (not save_clean or clean_path.exists())
        and (not save_stereo or stereo_path.exists())
    ):
        return None  # already built

    py_rng = random.Random(1000 + idx)
    np_rng = np.random.default_rng(1000 + idx)

    turns = parse_turns(txt_path)
    if not turns:
        raise ValueError(f"No valid speaker turns in {txt_path}")

    agent_voice, cust_voice = pick_voices(meta["language"], py_rng)
    agent_rate = py_rng.choice(["+0%", "+4%", "+8%"])
    cust_rate = py_rng.choice(["-4%", "+0%", "+5%"])
    snr_agent = round(py_rng.uniform(*snr_range_a), 1)
    snr_cust = round(py_rng.uniform(*snr_range_c), 1)

    rendered_turns: list[tuple[str, np.ndarray, int]] = []  # (speaker, wav, start_sample)
    rttm_lines: list[str] = []
    cursor_samples = int(py_rng.uniform(0.15, 0.4) * SR)
    overlap_count = 0

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for ti, (speaker, text) in enumerate(turns):
            voice = agent_voice if speaker == "Agent" else cust_voice
            rate = agent_rate if speaker == "Agent" else cust_rate
            wav = await synth_turn_wav(text, voice, rate, tmp_dir, ti)
            if turn_delay > 0:
                await asyncio.sleep(turn_delay)

            # Realistic occasional slight speaker interruption / cross-talk
            if ti > 0 and py_rng.random() < 0.25 and len(wav) > int(0.8 * SR):
                gap = -int(py_rng.uniform(0.08, 0.24) * SR)
                overlap_count += 1
            else:
                gap = int(py_rng.uniform(0.22, 0.55) * SR)

            start_sample = max(0, cursor_samples + (gap if ti > 0 else 0))
            rendered_turns.append((speaker, wav, start_sample))
            dur = len(wav) / SR
            rttm_lines.append(
                f"SPEAKER {call_id} 1 {start_sample / SR:.3f} {dur:.3f} <NA> <NA> {speaker} <NA> <NA>"
            )
            cursor_samples = start_sample + len(wav)

    total_samples = max(s + len(w) for _, w, s in rendered_turns) + int(0.3 * SR)
    ch_agent = np.zeros(total_samples, dtype=np.float32)
    ch_cust = np.zeros(total_samples, dtype=np.float32)

    for speaker, wav, start in rendered_turns:
        if speaker == "Agent":
            ch_agent[start : start + len(wav)] += wav
        else:
            ch_cust[start : start + len(wav)] += wav

    clean_mono = np.clip(ch_agent + ch_cust, -0.98, 0.98)

    # Apply realistic separate channel noises + phone bandpass
    noisy_agent = mix_snr(bandpass(ch_agent), make_noise(noise_agent_profile, total_samples, np_rng), snr_agent)
    noisy_cust = mix_snr(bandpass(ch_cust), make_noise(noise_cust_profile, total_samples, np_rng), snr_cust)
    noisy_mono = np.clip(0.52 * noisy_agent + 0.52 * noisy_cust, -0.98, 0.98)

    rttm_path.write_text("\n".join(rttm_lines) + "\n", encoding="utf-8")

    if save_clean:
        sf.write(clean_path, clean_mono, SR, subtype="PCM_16")

    if save_stereo:
        stereo = np.stack([noisy_agent, noisy_cust], axis=1)
        sf.write(stereo_path, np.clip(stereo, -0.98, 0.98), SR, subtype="PCM_16")

    with tempfile.TemporaryDirectory() as tmp2:
        tmp_wav = Path(tmp2) / f"{call_id}_noisy.wav"
        sf.write(tmp_wav, noisy_mono, SR, subtype="PCM_16")
        run_ffmpeg(["-i", str(tmp_wav), *fmt["args"], str(tel_path)])

    return {
        "call_id": call_id,
        "language": meta["language"],
        "product": meta["product"],
        "overall_status": meta["overall_status"],
        "duration_seconds": round(total_samples / SR, 2),
        "turn_count": len(rendered_turns),
        "overlap_count": overlap_count,
        "agent_voice": agent_voice,
        "customer_voice": cust_voice,
        "noise_agent": noise_agent_profile,
        "noise_customer": noise_cust_profile,
        "snr_agent_db": snr_agent,
        "snr_customer_db": snr_cust,
        "format": fmt["name"],
        "telephony_file": str(tel_path.relative_to(ROOT)).replace("\\", "/"),
        "clean_file": str(clean_path.relative_to(ROOT)).replace("\\", "/") if save_clean else None,
        "stereo_file": str(stereo_path.relative_to(ROOT)).replace("\\", "/") if save_stereo else None,
        "rttm_file": str(rttm_path.relative_to(ROOT)).replace("\\", "/"),
    }


def append_manifest(entry: dict) -> None:
    existing: dict[str, dict] = {}
    if MANIFEST_PATH.exists():
        for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                existing[row["call_id"]] = row
    existing[entry["call_id"]] = entry
    ordered = [existing[k] for k in sorted(existing)]
    MANIFEST_PATH.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in ordered) + "\n", encoding="utf-8")


async def main_async(args: argparse.Namespace) -> None:
    TELEPHONY_DIR.mkdir(parents=True, exist_ok=True)
    if not args.no_clean:
        CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    RTTM_DIR.mkdir(parents=True, exist_ok=True)
    if args.stereo:
        STEREO_DIR.mkdir(parents=True, exist_ok=True)

    meta_map = load_metadata()
    items = list_transcript_files()
    if args.ids:
        wanted = set(args.ids)
        items = [(cid, p) for cid, p in items if cid in wanted]
    if args.limit:
        items = items[: args.limit]

    print(f"Using ffmpeg: {FFMPEG}")
    print(f"Processing {len(items)} call(s) (save_clean={not args.no_clean}, stereo={args.stereo}, overwrite={args.overwrite})")

    built = 0
    skipped = 0
    failed = 0
    sem = asyncio.Semaphore(args.concurrency)

    async def worker(cid: str, path: Path) -> None:
        nonlocal built, skipped, failed
        async with sem:
            try:
                res = await process_call(
                    cid,
                    path,
                    meta_map.get(cid, {"language": "English", "product": "Unknown", "overall_status": "UNKNOWN"}),
                    save_clean=not args.no_clean,
                    save_stereo=args.stereo,
                    overwrite=args.overwrite,
                    turn_delay=args.delay,
                )
                if res is None:
                    skipped += 1
                else:
                    append_manifest(res)
                    built += 1
                    print(
                        f"[{built + skipped + failed}/{len(items)}] OK {cid} "
                        f"({res['language']}, {res['format']}, {res['duration_seconds']}s, overlaps={res['overlap_count']})",
                        flush=True,
                    )
            except Exception as exc:
                failed += 1
                print(f"[{built + skipped + failed}/{len(items)}] FAIL {cid}: {exc}", flush=True)

    await asyncio.gather(*(worker(cid, p) for cid, p in items))
    print(f"DONE: built={built}, skipped={skipped}, failed={failed}")
    if failed > 0:
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate noisy Indian telephony sales-call audio + RTTM.")
    parser.add_argument("--ids", nargs="+", help="Specific call IDs to convert (e.g., CALL_00001 CALL_00002)")
    parser.add_argument("--limit", type=int, help="Maximum number of calls to process")
    parser.add_argument("--concurrency", type=int, default=2, help="Parallel calls to synthesize (keep gentle: 1-3)")
    parser.add_argument("--delay", type=float, default=0.1, help="Delay in seconds between TTS turns")
    parser.add_argument("--no-clean", action="store_true", help="Skip saving clean 16kHz reference WAV")
    parser.add_argument("--stereo", action="store_true", help="Also save dual-channel stereo WAV (L=Agent, R=Customer)")
    parser.add_argument("--overwrite", action="store_true", help="Regenerate files even if they already exist")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
