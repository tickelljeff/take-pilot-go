# QT-Go, V.1

- **Label:** QT-Go, V.1
- **Date:** 2026-08-10
- **Source:** `~/Projects/Quick-Takes-Go`
- **Contents:** Record-only Quick Takes Go — playback stop/replay fix, Focusrite/PipeWire routing, per-row Play/Stop/Delete

## Restore

```bash
cp -a ~/Projects/Quick-Takes-Go.QT-Go-V.1-20260810 ~/Projects/Quick-Takes-Go-restored
cd ~/Projects/Quick-Takes-Go-restored
python3 -m venv .venv && source .venv/bin/activate && pip install -e .
python -m vo_takes
```
