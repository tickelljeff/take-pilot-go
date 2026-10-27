# Take Pilot Go V1

- **Label:** Take Pilot Go V1
- **Date:** 2026-09-14
- **Source:** `~/Projects/Quick-Takes-Go`
- **Builds on:** Takes buttons updated (`Quick-Takes-Go.Takes-buttons-updated-20260824`)

## Contents

- **Rebrand:** Take-Pilot-Go (window title, menu/desktop entry, docs)
- **Splash:** Take-Pilot-Go startup logo (`src/vo_takes/assets/startup-logo.png`)
- Recordings layout: `Root / Client / Project / YYYY-MM-DD /`
- Session info, project-based filenames, editable take names
- Take rows: Play/Stop toggle, ✓/✗ marks, Delete; Delete Selected for ✗ marked
- Load Previous Takes, VU meter during playback, +9 dB default input gain
- Settings persistence on exit; config still at `~/.config/quick-takes-go/`

## Restore

```bash
cp -a ~/Projects/Take-Pilot-Go.V1-20260914 ~/Projects/Quick-Takes-Go-restored
cd ~/Projects/Quick-Takes-Go-restored
source ~/Projects/vo-quick-takes/.venv/bin/activate
pip install -e .
python -m vo_takes
```
