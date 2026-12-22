"""One-time download of the local models: Whisper (speech-to-text) and Kokoro (Listening voices).

Usage:  python scripts/download_models.py [--whisper small.en] [--skip-whisper] [--skip-kokoro]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import models_setup  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--whisper", default=None, help="Whisper model name (default: the one in Settings)")
    parser.add_argument("--skip-whisper", action="store_true")
    parser.add_argument("--skip-kokoro", action="store_true")
    args = parser.parse_args()

    last = [""]

    def say(message, _fraction=None):
        # Progress lines for the same file overwrite each other.
        same = message.split(":")[0] == last[0].split(":")[0] and "MB" in message
        print(("\r  " if same else "\n  ") + message, end="", flush=True)
        last[0] = message

    models_setup.download_all(say, whisper=args.whisper, skip_whisper=args.skip_whisper, skip_kokoro=args.skip_kokoro)
    print("\nAll local models are ready.")


if __name__ == "__main__":
    main()
