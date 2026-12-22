#!/usr/bin/env bash
# Guided setup for CELPIP AI Tutor Practice on Linux and macOS.
# Checks what the app needs, offers to install what's missing (asking first), and can start the app.
# Safe to run again: it only does what isn't done yet.
#
#   ./install.sh          ask before each step
#   ./install.sh --yes    accept the recommended answer to every question
set -uo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

YES=0
START=ask
for arg in "$@"; do
  case "$arg" in
    -y|--yes) YES=1 ;;
    --start) START=yes ;;
    --no-start) START=no ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
  esac
done

if [ -t 1 ]; then B=$'\e[1m'; G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; D=$'\e[2m'; N=$'\e[0m'; else B= G= Y= R= D= N=; fi
step() { printf '\n%s== %s ==%s\n' "$B" "$1" "$N"; }
ok()   { printf '  %s✓%s %s\n' "$G" "$N" "$1"; }
warn() { printf '  %s!%s %s\n' "$Y" "$N" "$1"; }
fail() { printf '  %s✗%s %s\n' "$R" "$N" "$1"; }
note() { printf '  %s%s%s\n' "$D" "$1" "$N"; }

# ask "Question" Y|N  -> returns 0 for yes. Reads the keyboard even when run through a pipe.
ask() {
  local q="$1" def="${2:-Y}" hint answer
  [ "$def" = Y ] && hint="[Y/n]" || hint="[y/N]"
  if [ "$YES" = 1 ] || ! [ -r /dev/tty ]; then
    [ "$def" = Y ]; return
  fi
  printf '  %s %s ' "$q" "$hint"
  read -r answer < /dev/tty || answer=""
  answer="${answer:-$def}"
  case "$answer" in [Yy]*) return 0 ;; *) return 1 ;; esac
}

# choose "1|2|3|4" default -> prints the choice
choose() {
  local def="$1" answer
  if [ "$YES" = 1 ] || ! [ -r /dev/tty ]; then echo "$def"; return; fi
  printf '  Your choice [%s]: ' "$def" > /dev/tty
  read -r answer < /dev/tty || answer=""
  echo "${answer:-$def}"
}

OS="$(uname -s)"
DISTRO=""
[ -r /etc/os-release ] && DISTRO="$(. /etc/os-release; echo "${ID:-} ${ID_LIKE:-}")"
has() { command -v "$1" >/dev/null 2>&1; }

printf '%sCELPIP AI Tutor Practice: setup%s\n' "$B" "$N"
note "Everything runs on this computer except the AI, which uses your own Claude or Google account."

# ---------------------------------------------------------------- Python
step "1. Python 3.11 or newer"
PY=""
for cand in python3.14 python3.13 python3.12 python3.11 python3; do
  if has "$cand" && "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PY="$(command -v "$cand")"; break
  fi
done
if [ -z "$PY" ] && [ -x .venv/bin/python ]; then PY="$ROOT/.venv/bin/python"; fi
if [ -z "$PY" ]; then
  warn "Python 3.11 or newer isn't installed."
  if [ "$OS" = Darwin ]; then
    if has brew && ask "Install it with Homebrew (brew install python@3.13)?" Y; then brew install python@3.13; fi
  elif has apt-get && ask "Install it with apt (needs your password: sudo apt-get install python3 python3-venv)?" Y; then
    sudo apt-get update && sudo apt-get install -y python3 python3-venv python3-pip
  elif has dnf && ask "Install it with dnf (sudo dnf install python3)?" Y; then
    sudo dnf install -y python3
  elif has pacman && ask "Install it with pacman (sudo pacman -S python)?" Y; then
    sudo pacman -S --needed --noconfirm python
  fi
  for cand in python3.14 python3.13 python3.12 python3.11 python3; do
    if has "$cand" && "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      PY="$(command -v "$cand")"; break
    fi
  done
fi
if [ -z "$PY" ]; then
  fail "Python 3.11 or newer is still missing. Install it (https://www.python.org/downloads/ or your package manager), then run ./install.sh again."
  exit 1
fi
ok "$("$PY" --version) ($PY)"

# ---------------------------------------------------------------- virtual environment and packages
step "2. The app's Python packages"
if [ ! -x .venv/bin/python ]; then
  if ! "$PY" -m venv .venv 2>/tmp/celpip-venv-error.txt; then
    rm -rf .venv
    if has apt-get && grep -q -i "ensurepip\|venv" /tmp/celpip-venv-error.txt; then
      VER="$("$PY" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
      warn "Python's venv module is missing (Debian and Ubuntu ship it separately)."
      if ask "Install it (needs your password: sudo apt-get install python3-venv python${VER}-venv)?" Y; then
        sudo apt-get install -y python3-venv "python${VER}-venv" 2>/dev/null || sudo apt-get install -y python3-venv
      fi
      "$PY" -m venv .venv || { fail "Couldn't create the virtual environment."; exit 1; }
    else
      cat /tmp/celpip-venv-error.txt; fail "Couldn't create the virtual environment."; exit 1
    fi
  fi
  rm -f /tmp/celpip-venv-error.txt
  .venv/bin/python -m pip install -q --upgrade pip
  ok "Virtual environment created (.venv)"
fi
if cmp -s requirements.txt .venv/.installed-requirements; then
  ok "Packages already installed"
else
  echo "  Installing packages (about 600 MB the first time, a few minutes)…"
  if .venv/bin/python -m pip install -r requirements.txt; then
    cp requirements.txt .venv/.installed-requirements
    ok "Packages installed"
  else
    fail "Couldn't install the packages. Check your internet connection and run ./install.sh again."
    exit 1
  fi
fi
[ -f .env ] || { cp .env.example .env; ok "Created .env (your settings file; keep it private)"; }

# ---------------------------------------------------------------- speech models
step "3. Speech models (for Speaking and Listening)"
if ls -d data/models/whisper/models--* >/dev/null 2>&1 && [ -f data/models/kokoro/kokoro-v1.0.int8.onnx ] && [ -f data/models/kokoro/voices-v1.0.bin ]; then
  ok "Already downloaded"
else
  note "Whisper turns your spoken answers into text and Kokoro reads Listening aloud, both on this computer."
  if ask "Download them now (about 580 MB, one time)?" Y; then
    .venv/bin/python scripts/download_models.py && ok "Speech models ready" || warn "The download didn't finish. The app can retry: Settings or the Speaking page."
  else
    warn "Skipped. You can download them later from the app (Speaking and Listening pages show a button)."
  fi
fi

# ---------------------------------------------------------------- AI account
step "4. Your AI account (grades your answers and writes new tasks)"
CLAUDE_BIN="$(command -v claude || { [ -x "$HOME/.local/bin/claude" ] && echo "$HOME/.local/bin/claude"; } || true)"
AGY_BIN="$(command -v agy || { [ -x "$HOME/.local/bin/agy" ] && echo "$HOME/.local/bin/agy"; } || true)"
claude_signed_in() { [ -n "$CLAUDE_BIN" ] && "$CLAUDE_BIN" auth status 2>/dev/null | grep -q '"loggedIn": *true'; }
agy_signed_in() { [ -n "$AGY_BIN" ] && "$AGY_BIN" login --status >/dev/null 2>&1 </dev/null; }

READY=()
claude_signed_in && { ok "Claude Code is installed and signed in"; READY+=(claude_code); }
agy_signed_in && { ok "Google Antigravity (agy) is installed and signed in"; READY+=(antigravity); }
[ -n "$CLAUDE_BIN" ] && ! claude_signed_in && note "Claude Code is installed but not signed in."
[ -n "$AGY_BIN" ] && ! agy_signed_in && note "Google Antigravity (agy) is installed but not signed in."

set_default_backend() {
  if grep -q '^CELPIP_DEFAULT_BACKEND=' .env 2>/dev/null; then
    sed -i.bak "s/^CELPIP_DEFAULT_BACKEND=.*/CELPIP_DEFAULT_BACKEND=$1/" .env && rm -f .env.bak
  else
    printf '\n# The AI a new profile starts with (claude_code, antigravity or api). Change it per profile in Settings.\nCELPIP_DEFAULT_BACKEND=%s\n' "$1" >> .env
  fi
  ok "New profiles will start with: $2 (each profile can change it in Settings)"
}

setup_claude_code() {
  if [ -z "$CLAUDE_BIN" ]; then
    note "Claude Code is Anthropic's official program; the app runs it with your Claude Pro or Max plan."
    if ask "Install Claude Code now (curl -fsSL https://claude.ai/install.sh | bash)?" Y; then
      curl -fsSL https://claude.ai/install.sh | bash
      CLAUDE_BIN="$(command -v claude || { [ -x "$HOME/.local/bin/claude" ] && echo "$HOME/.local/bin/claude"; } || true)"
    fi
  fi
  [ -z "$CLAUDE_BIN" ] && { warn "Claude Code isn't installed; see https://code.claude.com/docs/en/setup"; return; }
  if ! claude_signed_in && ask "Sign in to Claude now? Your browser opens; sign in with your own Claude account." Y; then
    "$CLAUDE_BIN" auth login --claudeai < /dev/tty || true
  fi
  claude_signed_in && ok "Claude Code is signed in" || warn "Not signed in yet: the app has a Sign in with Claude button (Settings)."
  set_default_backend claude_code "Claude Code"
}

setup_antigravity() {
  note "Google's Antigravity terms let Google use what you send (your answers and transcripts) to improve its"
  note "models, and people at Google may review it, unless you turn off Enable Telemetry in Antigravity's settings."
  if [ -z "$AGY_BIN" ]; then
    if ask "Install Google's Antigravity CLI now (curl -fsSL https://antigravity.google/cli/install.sh | bash)?" Y; then
      curl -fsSL https://antigravity.google/cli/install.sh | bash
      AGY_BIN="$(command -v agy || { [ -x "$HOME/.local/bin/agy" ] && echo "$HOME/.local/bin/agy"; } || true)"
    fi
  fi
  [ -z "$AGY_BIN" ] && { warn "Antigravity CLI isn't installed; see https://antigravity.google/docs/install/"; return; }
  if ! agy_signed_in && ask "Sign in to Google now? Your browser opens; sign in with your own Google account." Y; then
    "$AGY_BIN" login < /dev/tty || true
  fi
  agy_signed_in && ok "Antigravity is signed in" || warn "Not signed in yet: the app has a Sign in with Google button (Settings)."
  set_default_backend antigravity "Gemini through Antigravity"
}

if [ ${#READY[@]} -gt 0 ]; then
  if ! grep -q '^CELPIP_DEFAULT_BACKEND=' .env 2>/dev/null; then
    case "${READY[0]}" in
      claude_code) set_default_backend claude_code "Claude Code" ;;
      antigravity) set_default_backend antigravity "Gemini through Antigravity" ;;
    esac
  fi
else
  echo "  Which should the app use? You can change it any time in Settings."
  echo "    1) Claude Code with a Claude Pro or Max plan (recommended)"
  echo "    2) Gemini through Google Antigravity with a Google account (free plan available)"
  echo "    3) Claude API with Claude Console credits (pay per use)"
  echo "    4) Not now"
  case "$(choose 1)" in
    1) setup_claude_code ;;
    2) setup_antigravity ;;
    3) note "Install the ant CLI (https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart),"
       note "then run: ant auth login   (or put ANTHROPIC_API_KEY=... in .env)."
       set_default_backend api "the Claude API" ;;
    *) note "Skipped. The app shows Sign in buttons in Settings when you're ready." ;;
  esac
fi

# ---------------------------------------------------------------- shortcut
step "5. A shortcut to start the app"
if [ "$OS" = Linux ] && { [ -n "${XDG_CURRENT_DESKTOP:-}" ] || [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; }; then
  if [ -f "$HOME/.local/share/applications/celpip-ai-tutor-practice.desktop" ]; then
    ok "Desktop icon already installed"
  elif ask "Add a desktop icon and an app-grid entry?" Y; then
    bash scripts/install_launcher.sh && ok "Double-click CELPIP AI Tutor Practice to start the app"
  fi
elif [ "$OS" = Darwin ]; then
  SHORTCUT="$HOME/Desktop/CELPIP AI Tutor Practice.command"
  if [ -f "$SHORTCUT" ]; then
    ok "Desktop shortcut already there"
  elif ask "Add a shortcut to your Desktop (double-click it to start the app)?" Y; then
    printf '#!/bin/bash\nexec "%s/launch.sh"\n' "$ROOT" > "$SHORTCUT" && chmod +x "$SHORTCUT" "$ROOT/launch.sh"
    ok "Desktop shortcut: $SHORTCUT"
  fi
else
  note "Start the app with ./run.sh"
fi

chmod +x run.sh launch.sh install.sh 2>/dev/null || true
step "Done"
ok "Setup is complete. Start the app any time with ./run.sh (or the shortcut)."
note "The first page asks who's practising: create your profile there."
if [ "$START" = yes ] || { [ "$START" = ask ] && ask "Start the app now? Your browser opens by itself." Y; }; then
  exec ./launch.sh
fi
