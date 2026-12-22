"""Local speech-to-text (faster-whisper on CPU) and fluency metrics computed from word timings."""

import re
import threading
from pathlib import Path

import numpy as np

from .. import config, db

FILLERS = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "ahh", "hmm", "hm", "mm", "mmm"}
# Priming text: Whisper normally deletes disfluencies; an initial prompt containing them keeps them in the transcript.
INITIAL_PROMPT = "Umm, let me think like, hmm... Okay, uh, so I'd say, um, well, you know."

PAUSE_MIN = 0.5      # seconds: shorter gaps are normal articulation
LONG_PAUSE = 1.5     # seconds
LOW_CONFIDENCE = 0.5

_model = None
_model_name = None
_lock = threading.Lock()


def whisper_dir() -> Path:
    return db.MODEL_DIR / "whisper"


def model_downloaded(name: str | None = None) -> bool:
    name = name or config.get("whisper_model")
    d = whisper_dir()
    return d.exists() and any(name.replace(".", "-") in p.name or name in p.name for p in d.iterdir())


def get_model(name: str | None = None):
    global _model, _model_name
    name = name or config.get("whisper_model")
    with _lock:
        if _model is None or _model_name != name:
            from faster_whisper import WhisperModel  # heavy import, keep lazy

            _model = WhisperModel(name, device="cpu", compute_type="int8", download_root=str(whisper_dir()))
            _model_name = name
        return _model


SAMPLE_RATE = 16000


def load_audio(path: Path) -> np.ndarray:
    """Decode any browser recording (webm/ogg/mp4/wav) to 16 kHz mono float32.

    Done here rather than inside faster-whisper, whose decoder passes an argument newer PyAV releases removed.
    """
    import av

    chunks = []
    with av.open(str(path)) as container:
        if not container.streams.audio:
            return np.zeros(0, dtype=np.float32)
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        for frame in container.decode(container.streams.audio[0]):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):  # flush
            chunks.append(out.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def transcribe(path: Path) -> dict:
    model = get_model()
    audio = load_audio(path)
    if audio.size < SAMPLE_RATE // 2:
        return {"text": "", "words": [], "duration": round(audio.size / SAMPLE_RATE, 2)}
    with _lock:  # one transcription at a time; CTranslate2 already uses all cores
        segments, info = model.transcribe(
            audio,
            language="en",
            word_timestamps=True,
            vad_filter=False,  # keep silences: pauses are part of what we measure
            initial_prompt=INITIAL_PROMPT,
            condition_on_previous_text=False,
            beam_size=5,
        )
        words, texts = [], []
        for seg in segments:
            texts.append(seg.text.strip())
            for w in seg.words or []:
                token = w.word.strip()
                if token:
                    words.append({"w": token, "start": round(float(w.start), 2), "end": round(float(w.end), 2), "p": round(float(w.probability), 3)})
    return {"text": " ".join(t for t in texts if t), "words": words, "duration": round(float(info.duration), 2)}


def _clean(token: str) -> str:
    return re.sub(r"[^a-z']", "", token.lower())


def fluency_metrics(words: list[dict], allowed_seconds: float, audio_seconds: float) -> dict:
    """All numbers are approximate: Whisper word timings are good to roughly ±0.2 s."""
    if not words:
        return {
            "word_count": 0, "filler_count": 0, "fillers_per_min": 0, "wpm": 0, "speaking_seconds": 0,
            "time_used_seconds": 0, "time_allowed_seconds": allowed_seconds, "time_used_pct": 0,
            "start_delay_seconds": round(audio_seconds, 1), "pauses": 0, "long_pauses": 0, "longest_pause": 0,
            "pause_list": [], "low_confidence_words": [], "mean_confidence": 0,
        }
    fillers = [w for w in words if _clean(w["w"]) in FILLERS]
    content = [w for w in words if _clean(w["w"]) not in FILLERS and _clean(w["w"])]
    first, last = words[0]["start"], words[-1]["end"]
    speaking = max(0.1, last - first)

    gaps = []
    for prev, nxt in zip(words, words[1:]):
        gap = nxt["start"] - prev["end"]
        if gap >= PAUSE_MIN:
            gaps.append({"after": prev["w"], "at": round(prev["end"], 1), "seconds": round(gap, 2)})

    low = []
    seen = set()
    for w in content:
        key = _clean(w["w"])
        if w["p"] < LOW_CONFIDENCE and key not in seen and len(key) > 2:
            seen.add(key)
            low.append({"word": w["w"], "at": w["start"], "confidence": w["p"]})

    minutes = speaking / 60
    return {
        "word_count": len(content),
        "filler_count": len(fillers),
        "fillers_per_min": round(len(fillers) / minutes, 1),
        "wpm": round(len(content) / minutes),
        "speaking_seconds": round(speaking, 1),
        "time_used_seconds": round(min(last, allowed_seconds), 1),
        "time_allowed_seconds": allowed_seconds,
        "time_used_pct": round(min(1.0, last / allowed_seconds) * 100) if allowed_seconds else 0,
        "start_delay_seconds": round(first, 1),
        "pauses": len(gaps),
        "long_pauses": sum(1 for g in gaps if g["seconds"] >= LONG_PAUSE),
        "longest_pause": max((g["seconds"] for g in gaps), default=0),
        "pause_list": sorted(gaps, key=lambda g: -g["seconds"])[:10],
        "low_confidence_words": low[:15],
        "mean_confidence": round(sum(w["p"] for w in content) / max(1, len(content)), 3),
    }
