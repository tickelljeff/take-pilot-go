# Save file changes

- **Label:** Save file changes
- **Date:** 2026-08-14
- **Source:** `~/Projects/Quick-Takes-Go`
- **Builds on:** Stop buttons removed (`Quick-Takes-Go.Stop-buttons-removed-20260814`)

## Contents

- Recordings library layout: `Root / Client / Project / YYYY-MM-DD /`
- Session info: Client, Project, automatic session date (pinned when loading previous takes)
- Filenames from project name with auto-increment (`Winter_Campaign_001.wav`)
- Settings: Recordings Root Folder, Client, Project, Session (read-only)
- Main window: Client / Project / Session / Next file labels; Open Root Folder button
- Take rows: Play/Stop toggle + Delete

## Restore

```bash
cp -a ~/Projects/Quick-Takes-Go.Save-file-changes-20260814 ~/Projects/Quick-Takes-Go-restored
cd ~/Projects/Quick-Takes-Go-restored
source ~/Projects/vo-quick-takes/.venv/bin/activate
pip install -e .
python -m vo_takes
```
