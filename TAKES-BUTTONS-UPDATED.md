# Takes buttons updated

- **Label:** Takes buttons updated
- **Date:** 2026-08-24
- **Source:** `~/Projects/Quick-Takes-Go`
- **Builds on:** Save file changes (`Quick-Takes-Go.Save-file-changes-20260814`)

## Contents

- Take rows: editable name, Play/Stop toggle, ✓/✗ mark buttons, Delete
- Mark selections preserved when deleting other takes
- Delete Selected button (✗ marked takes), right-aligned above takes list
- Default input gain +9 dB on first install; saved on exit when changed
- Input gain and settings persistence fixes on exit

## Restore

```bash
cp -a ~/Projects/Quick-Takes-Go.Takes-buttons-updated-20260824 ~/Projects/Quick-Takes-Go-restored
cd ~/Projects/Quick-Takes-Go-restored
source ~/Projects/vo-quick-takes/.venv/bin/activate
pip install -e .
python -m vo_takes
```
