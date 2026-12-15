"""One-time download of the local models: Whisper (speech-to-text) and Kokoro (Listening voices).

Usage:  python scripts/download_models.py [--whisper small.en] [--skip-whisper] [--skip-kokoro]
"""

import argparse
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db  # noqa: E402
from app.services import speech, tts  # noqa: E402


def download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  ✓ {dest.name} already present")
        return
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"  ↓ {dest.name}")

    def hook(blocks, block_size, total):
        if total > 0:
            done = min(total, blocks * block_size)
            print(f"\r    {done / 1e6:6.1f} / {total / 1e6:.1f} MB", end="", flush=True)

    urllib.request.urlretrieve(url, tmp, hook)
    print()
    tmp.rename(dest)


def main() -> None:
    db.init_db()
    parser = argparse.ArgumentParser()
    parser.add_argument("--whisper", default=None, help="Whisper model name (default: the one in Settings)")
    parser.add_argument("--skip-whisper", action="store_true")
    parser.add_argument("--skip-kokoro", action="store_true")
    args = parser.parse_args()

    if not args.skip_whisper:
        name = args.whisper or config.get("whisper_model")
        if args.whisper:
            config.update({"whisper_model": name})
        print(f"Whisper '{name}' (speech-to-text):")
        speech.get_model()  # downloads into data/models/whisper on first use
        print("  ✓ ready")

    if not args.skip_kokoro:
        print("Kokoro voices (Listening audio):")
        tts.kokoro_dir().mkdir(parents=True, exist_ok=True)
        download(tts.DOWNLOAD_BASE + tts.MODEL_FILE, tts.kokoro_dir() / tts.MODEL_FILE)
        download(tts.DOWNLOAD_BASE + tts.VOICES_FILE, tts.kokoro_dir() / tts.VOICES_FILE)
        voices = set(tts.engine().get_voices())
        missing = [v for v in tts.FEMALE_VOICES + tts.MALE_VOICES if v not in voices]
        if missing:
            print(f"  ! voices not in this voice pack: {missing}")
        print("  ✓ ready")
    print("All local models are ready.")


if __name__ == "__main__":
    main()
