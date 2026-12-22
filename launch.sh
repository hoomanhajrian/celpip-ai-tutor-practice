#!/usr/bin/env bash
# Double-click launcher (used by the "CELPIP AI Tutor Practice" desktop icon).
# Starts the app if it isn't running yet, then opens it in your browser.
# The app runs in this terminal window: close the window to stop it.
cd "$(dirname "$(readlink -f "$0")")"
if [ -z "${CELPIP_PORT:-}" ] && [ -f .env ]; then  # the port, as run.sh picks it
  CELPIP_PORT="$(sed -n 's/^CELPIP_PORT=\([0-9][0-9]*\)[[:space:]]*$/\1/p' .env | tail -n 1)"
fi
PORT="${CELPIP_PORT:-8000}"
URL="http://127.0.0.1:${PORT}"

# Open a web page: xdg-open on Linux, open on macOS.
open_url() {
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "$1" >/dev/null 2>&1
  elif command -v open >/dev/null 2>&1; then open "$1"
  else echo "Open $1 in your browser."
  fi
}

if curl -fs -o /dev/null --max-time 2 "$URL/api/ping"; then
  echo "CELPIP AI Tutor Practice is already running. Opening $URL"
  open_url "$URL"
  sleep 1
  exit 0
fi

# Open the browser as soon as the server answers.
(
  for _ in $(seq 1 240); do
    if curl -fs -o /dev/null --max-time 2 "$URL/api/ping"; then
      open_url "$URL"
      exit 0
    fi
    sleep 0.5
  done
) &

echo "Starting CELPIP AI Tutor Practice… your browser will open by itself."
echo "Keep this window open while you practise. Close it to stop the app."
echo
./run.sh
status=$?
if [ "$status" -ne 0 ]; then
  echo
  echo "The app stopped with an error (exit code $status). Press Enter to close this window."
  read -r _
fi
