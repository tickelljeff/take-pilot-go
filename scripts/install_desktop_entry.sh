#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESKTOP_FILE="$DESKTOP_DIR/quicktakes-go.desktop"
ICON="$PROJECT_ROOT/src/vo_takes/assets/quicktakes-go.svg"

# Prefer this project's venv; fall back to Studio's shared venv or system python3.
PYTHON="$PROJECT_ROOT/.venv/bin/python"
if [[ ! -x "$PYTHON" ]] || ! "$PYTHON" -c "import vo_takes" >/dev/null 2>&1; then
  STUDIO_PYTHON="$HOME/Projects/vo-quick-takes/.venv/bin/python"
  if [[ -x "$STUDIO_PYTHON" ]] && "$STUDIO_PYTHON" -c "import vo_takes" >/dev/null 2>&1; then
    PYTHON="$STUDIO_PYTHON"
  else
    PYTHON="$(command -v python3)"
  fi
fi

mkdir -p "$DESKTOP_DIR"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=QuickTakes-Go
Comment=Minimal record-only VO quick takes recorder
Exec=$PYTHON -m vo_takes
Path=$PROJECT_ROOT
Icon=$ICON
Terminal=false
Categories=AudioVideo;Audio;
StartupWMClass=QuickTakes-Go
EOF

chmod +x "$DESKTOP_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi

echo "Installed $DESKTOP_FILE"
echo "Menu name: QuickTakes-Go"
echo "Python: $PYTHON"
