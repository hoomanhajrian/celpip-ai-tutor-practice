#!/usr/bin/env bash
# Create the "CELPIP AI Tutor Practice" launcher: an icon on the Desktop and an entry in the app grid.
# Run it again if you move the project folder. run.sh runs it by itself when the app's icon changes.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
chmod +x "$ROOT/launch.sh" "$ROOT/run.sh"

APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
FILE=celpip-ai-tutor-practice.desktop
mkdir -p "$APPS_DIR" "$ICONS_DIR"

# GNOME (the dock, the app grid and the desktop icons) keeps showing the picture it loaded for an icon's
# path, so the icon is copied under a name that changes whenever the icon does.
HASH="$(sha256sum "$ROOT/static/icon.svg" | cut -c1-10)"
ICON="$ICONS_DIR/celpip-ai-tutor-practice-$HASH.svg"
if [ ! -f "$ICON" ]; then
  rm -f "$ICONS_DIR"/celpip-ai-tutor-practice-*.svg
  cp "$ROOT/static/icon.svg" "$ICON"
fi

entry() {
  cat <<EOF
[Desktop Entry]
Type=Application
Name=CELPIP AI Tutor Practice
Comment=Start the CELPIP practice app and open it in your browser
Exec="$ROOT/launch.sh"
Path=$ROOT
Icon=$ICON
Terminal=true
Categories=Education;
StartupNotify=false
EOF
}

# Remove the launchers from before the app was renamed.
for old in celpip-tutor.desktop celpip-claude-tutor-practice.desktop; do
  rm -f "$APPS_DIR/$old" "$DESKTOP_DIR/$old"
done

entry > "$APPS_DIR/$FILE"
chmod +x "$APPS_DIR/$FILE"
echo "App grid entry: $APPS_DIR/$FILE"

if [ -d "$DESKTOP_DIR" ]; then
  entry > "$DESKTOP_DIR/$FILE"
  chmod +x "$DESKTOP_DIR/$FILE"
  # Lets GNOME's desktop icons run it without the "Allow Launching" step.
  gio set "$DESKTOP_DIR/$FILE" metadata::trusted true 2>/dev/null || true
  echo "Desktop icon:   $DESKTOP_DIR/$FILE"
fi
update-desktop-database "$APPS_DIR" 2>/dev/null || true
