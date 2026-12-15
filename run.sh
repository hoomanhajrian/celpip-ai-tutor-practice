#!/usr/bin/env bash
# Start CELPIP Claude Tutor Practice at http://127.0.0.1:8000 (Linux and macOS; port: CELPIP_PORT).
# It always listens on this computer only (127.0.0.1): the app has no login, so it must not be on a network.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo "First run: creating the virtual environment (Python 3.11 or newer is needed)…"
  python3 -m venv .venv
  .venv/bin/python -m pip install -q --upgrade pip
fi
# Install the dependencies on the first run, and again whenever requirements.txt changes (after an update).
if ! cmp -s requirements.txt .venv/.installed-requirements; then
  echo "Installing dependencies… (a few minutes the first time)"
  if .venv/bin/python -m pip install -q -r requirements.txt; then
    cp requirements.txt .venv/.installed-requirements
  else
    echo "Couldn't install the dependencies (are you offline?). Trying to start anyway."
  fi
fi

[ -f .env ] || cp .env.example .env
if ! command -v claude >/dev/null 2>&1 && ! command -v ant >/dev/null 2>&1 \
   && ! grep -qE '^ANTHROPIC_API_KEY=.+' .env && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "Claude isn't set up yet: connect your own Claude account (README → Connect Claude)."
fi
if [ ! -d data/models/whisper ] || [ ! -d data/models/kokoro ]; then
  echo "Tip: run '.venv/bin/python scripts/download_models.py' once for Speaking and Listening audio."
fi

PORT="${CELPIP_PORT:-8000}"
echo "CELPIP Claude Tutor Practice running at http://127.0.0.1:${PORT}  (only reachable from this computer; Ctrl+C to stop)"
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
