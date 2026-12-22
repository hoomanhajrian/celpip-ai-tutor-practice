#!/usr/bin/env bash
# Start CELPIP AI Tutor Practice at http://127.0.0.1:8000 (Linux and macOS; another port: CELPIP_PORT in .env).
# It always listens on this computer only (127.0.0.1): the app has no login, so it must not be on a network.
set -euo pipefail
cd "$(dirname "$0")"

# First run: the guided setup (it checks what's needed and asks before installing anything).
if [ ! -f .venv/.installed-requirements ] && [ -t 0 ] && [ -z "${CELPIP_SKIP_SETUP:-}" ]; then
  bash ./install.sh --no-start || exit 1
fi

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
if ! command -v claude >/dev/null 2>&1 && ! command -v agy >/dev/null 2>&1 && ! command -v ant >/dev/null 2>&1 \
   && [ ! -x "$HOME/.local/bin/claude" ] && [ ! -x "$HOME/.local/bin/agy" ] \
   && ! grep -qE '^ANTHROPIC_API_KEY=.+' .env && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "No AI is set up yet: run ./install.sh, or connect one in the app (Settings)."
fi
# The desktop launcher shows a copy of the icon named after its contents: refresh it when the icon changes.
LAUNCHER="${XDG_DATA_HOME:-$HOME/.local/share}/applications/celpip-ai-tutor-practice.desktop"
if [ -f "$LAUNCHER" ] && command -v sha256sum >/dev/null 2>&1 \
   && ! grep -q "celpip-ai-tutor-practice-$(sha256sum static/icon.svg | cut -c1-10).svg" "$LAUNCHER"; then
  bash scripts/install_launcher.sh >/dev/null 2>&1 || true
fi
if [ ! -d data/models/whisper ] || [ ! -d data/models/kokoro ]; then
  echo "The speech models aren't downloaded yet: the app shows a Download button (or run ./install.sh)."
fi

# The port: CELPIP_PORT from the environment, else from .env, else 8000.
if [ -z "${CELPIP_PORT:-}" ] && [ -f .env ]; then
  CELPIP_PORT="$(sed -n 's/^CELPIP_PORT=\([0-9][0-9]*\)[[:space:]]*$/\1/p' .env | tail -n 1)"
fi
PORT="${CELPIP_PORT:-8000}"
echo "CELPIP AI Tutor Practice running at http://127.0.0.1:${PORT}  (only reachable from this computer; Ctrl+C to stop)"
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
