"""Local speech round trip: Kokoro speaks a sentence, Whisper transcribes it, metrics are computed.
Skipped unless the local models have been downloaded (python scripts/download_models.py)."""

import pytest

from app.services import speech, tts

pytestmark = pytest.mark.skipif(not (tts.available() and speech.model_downloaded()), reason="local models not downloaded")


def test_kokoro_to_whisper_round_trip(tmp_path):
    import soundfile as sf

    text = "I would recommend the community centre because it offers swimming lessons for children."
    audio, sr = tts.synthesize_lines([("af_heart", text)], speed=1.0)
    wav = tmp_path / "sample.wav"
    sf.write(str(wav), audio, sr)

    result = speech.transcribe(wav)
    heard = result["text"].lower()
    for word in ("recommend", "community", "swimming", "children"):
        assert word in heard, heard
    m = speech.fluency_metrics(result["words"], allowed_seconds=60, audio_seconds=result["duration"])
    assert 8 <= m["word_count"] <= 16
    assert 100 <= m["wpm"] <= 260
    assert m["mean_confidence"] > 0.7
