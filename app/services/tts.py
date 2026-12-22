"""Local text-to-speech for Listening (Kokoro, ONNX on CPU). Each speaker gets a distinct North American voice."""

import random
import threading

import numpy as np

from .. import config, db

MODEL_FILE = "kokoro-v1.0.int8.onnx"
VOICES_FILE = "voices-v1.0.bin"
DOWNLOAD_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"

FEMALE_VOICES = ["af_heart", "af_bella", "af_nicole", "af_sarah", "af_aoede", "af_kore"]
MALE_VOICES = ["am_michael", "am_adam", "am_eric", "am_liam", "am_onyx", "am_puck"]

LINE_GAP = 0.35     # seconds of silence between lines by the same speaker
TURN_GAP = 0.6      # between different speakers

_kokoro = None
_lock = threading.Lock()


def kokoro_dir():
    return db.MODEL_DIR / "kokoro"


def available() -> bool:
    d = kokoro_dir()
    return (d / MODEL_FILE).exists() and (d / VOICES_FILE).exists()


def engine():
    global _kokoro
    with _lock:
        if _kokoro is None:
            from kokoro_onnx import Kokoro  # heavy import, keep lazy

            _kokoro = Kokoro(str(kokoro_dir() / MODEL_FILE), str(kokoro_dir() / VOICES_FILE))
        return _kokoro


def assign_voices(speakers) -> dict[str, str]:
    female, male = FEMALE_VOICES[:], MALE_VOICES[:]
    random.shuffle(female)
    random.shuffle(male)
    out = {}
    for sp in speakers:
        pool = female if sp.gender == "female" else male
        out[sp.id] = pool.pop(0) if pool else (FEMALE_VOICES if sp.gender == "female" else MALE_VOICES)[0]
    return out


def synthesize_lines(lines: list[tuple[str, str]], speed: float) -> tuple[np.ndarray, int]:
    """lines = [(voice, text)]. Returns mono float32 audio and its sample rate."""
    k = engine()
    chunks, sr, prev_voice = [], 24000, None
    for voice, text in lines:
        with _lock:
            audio, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
        if prev_voice is not None:
            gap = TURN_GAP if voice != prev_voice else LINE_GAP
            chunks.append(np.zeros(int(sr * gap), dtype=np.float32))
        chunks.append(audio.astype(np.float32))
        prev_voice = voice
    chunks.append(np.zeros(int(sr * 0.5), dtype=np.float32))
    return np.concatenate(chunks), sr


def synthesize_listening(task_id: int, s, job=None) -> tuple[dict, dict]:
    import soundfile as sf

    voices = assign_voices(s.speakers)
    out_dir = db.audio_dir() / "listening" / f"task_{task_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    speed = float(config.get("tts_speed"))
    files = {}
    for i, seg in enumerate(s.segments):
        if job:
            job.progress(0.75 + 0.2 * i / max(1, len(s.segments)), f"Recording audio: {seg.label}…")
        audio, sr = synthesize_lines([(voices[ln.speaker], ln.text) for ln in seg.lines], speed)
        path = out_dir / f"{seg.id}.wav"
        sf.write(str(path), audio, sr)
        files[seg.id] = str(path.relative_to(db.audio_dir()))
    return files, voices
