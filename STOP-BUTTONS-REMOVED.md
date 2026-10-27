# Stop buttons removed

- **Label:** Stop buttons removed
- **Date:** 2026-08-14
- **Source:** `~/Projects/Quick-Takes-Go`
- **Builds on:** Logo added (`Quick-Takes-Go.Logo-added-20260813`)

## Contents

- Take rows: Play + Delete only; Play toggles to Stop while that take is playing
- Enter key toggles play/stop on selected take
- Load Previous Takes button (folder picker, reload session into main window)
- VU meter stays visible during playback (idle, no header layout shift)
- Startup window maximized (not fullscreen)

## Restore

```bash
cp -a ~/Projects/Quick-Takes-Go.Stop-buttons-removed-20260814 ~/Projects/Quick-Takes-Go-restored
cd ~/Projects/Quick-Takes-Go-restored
source ~/Projects/vo-quick-takes/.venv/bin/activate
pip install -e .
python -m vo_takes
```
