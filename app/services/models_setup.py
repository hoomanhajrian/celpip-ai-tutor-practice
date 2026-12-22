"""Download the local speech models: Whisper (speech-to-text) and Kokoro (Listening voices).

Used by scripts/download_models.py and by the app's "Download speech models" button. About 580 MB, once:
the models are shared by every profile (data/models/).
"""

import threading
import urllib.request
from pathlib import Path

from .. import config
from . import speech, tts


def download(url: str, dest: Path, report=None) -> None:
    """Fetch a file once (a partial download is resumed from scratch). report(done_bytes, total_bytes)."""
    if dest.exists() and dest.stat().st_size > 0:
        return
    tmp = dest.with_suffix(dest.suffix + ".part")

    def hook(blocks, block_size, total):
        if report and total > 0:
            report(min(total, blocks * block_size), total)

    urllib.request.urlretrieve(url, tmp, hook)
    tmp.rename(dest)


def whisper_name(name: str | None = None) -> str:
    if name:
        return name
    try:
        return config.get("whisper_model")  # the profile's choice in Settings
    except Exception:  # noqa: BLE001 - no profile yet (first install): the default
        return config.DEFAULTS["whisper_model"]


_lock = threading.Lock()  # one download at a time (another click waits, then finds the files)


def download_all(say=print, whisper: str | None = None, skip_whisper=False, skip_kokoro=False) -> None:
    """say(message, fraction or None) reports progress."""
    with _lock:
        _download(say, whisper, skip_whisper, skip_kokoro)


def _download(say, whisper, skip_whisper, skip_kokoro) -> None:
    if not skip_whisper:
        name = whisper_name(whisper)
        say(f"Downloading the Whisper speech-to-text model ({name}, about 460 MB)…", 0.05)
        speech.get_model(name)  # downloads into data/models/whisper the first time
        say("Whisper is ready.", 0.75)
    if not skip_kokoro:
        tts.kokoro_dir().mkdir(parents=True, exist_ok=True)
        for i, filename in enumerate((tts.MODEL_FILE, tts.VOICES_FILE)):
            def report(done, total, i=i):
                say(f"Downloading the Kokoro voices: {done / 1e6:.0f} of {total / 1e6:.0f} MB…", 0.75 + 0.12 * i + 0.12 * done / total)
            download(tts.DOWNLOAD_BASE + filename, tts.kokoro_dir() / filename, report)
        say("Kokoro voices are ready.", 1.0)


def run_job(job) -> dict:
    download_all(lambda msg, frac=None: job.progress(frac if frac is not None else 0.5, msg))
    return {"whisper_ready": speech.model_downloaded(whisper_name()), "kokoro_ready": tts.available()}
