# Logo added

- **Label:** Logo added
- **Date:** 2026-08-13
- **Source:** `~/Projects/Quick-Takes-Go`
- **Builds on:** QT-Go, V.1 (`Quick-Takes-Go.QT-Go-V.1-20260810`)

## Contents

- Startup splash logo (5 seconds, Settings → Show logo on startup)
- Microphone panel/menu icon (QuickTakes-Go)
- Save folder fixes (session path validation, separate `quick-takes-go` config)
- Settings dialog opens at full content height
- Main window: Space bar record/stop via window shortcuts
- Main window: Save folder + Next file labels only

## Restore

```bash
cp -a ~/Projects/Quick-Takes-Go.Logo-added-20260813 ~/Projects/Quick-Takes-Go-restored
cd ~/Projects/Quick-Takes-Go-restored
source ~/Projects/vo-quick-takes/.venv/bin/activate
pip install -e .
python -m vo_takes
```
