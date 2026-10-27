# Quick Takes Go

Minimal record-only desktop recorder for voice-over quick takes. Based on the pre-Studio VO Quick Takes app, with playback stop/replay fixes, Focusrite/PipeWire routing, and per-row Play/Stop/Delete controls.

## Quick start

```bash
cd ~/Projects/Quick-Takes-Go
python3 -m venv .venv          # requires python3-venv package
source .venv/bin/activate
pip install -e .
python -m vo_takes
```

If you already use Quick Takes Studio, you can install into that venv instead:

```bash
cd ~/Projects/Quick-Takes-Go
source ~/Projects/vo-quick-takes/.venv/bin/activate
pip install -e .
python -m vo_takes
```

Or after install: `quick-takes-go`

## Settings

Stored in `~/.config/quick-takes-go/settings.json` (separate from Quick Takes Studio).

## System dependencies

```bash
sudo apt install python3.12-venv python3-pip libportaudio2 libxcb-cursor0
```

## Tests

```bash
source .venv/bin/activate
python -m unittest discover -s tests -q
QT_QPA_PLATFORM=offscreen python scripts/smoke_test.py
```

## Related project

**Quick Takes Studio** (`~/Projects/vo-quick-takes`) — script sessions, director panel, and Studio workflow.
