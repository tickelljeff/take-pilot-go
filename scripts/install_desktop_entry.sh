#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESKTOP_FILE="$DESKTOP_DIR/quick-takes-go.desktop"
PYTHON="$PROJECT_ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3)"
fi

mkdir -p "$DESKTOP_DIR"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Quick Takes Go
Comment=Minimal record-only VO quick takes recorder
Exec=$PYTHON -m vo_takes
Path=$PROJECT_ROOT
Icon=audio-input-microphone
Terminal=false
Categories=AudioVideo;Audio;
EOF

chmod +x "$DESKTOP_FILE"
echo "Installed $DESKTOP_FILE"
