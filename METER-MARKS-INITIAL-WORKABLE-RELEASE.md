# Take-Pilot-Go Meter Marks added Initial workable release

- **Label:** Take-Pilot-Go Meter Marks added Initial workable release
- **Date:** 2026-10-24
- **Source:** `~/Projects/Quick-Takes-Go`
- **Builds on:** Take Pilot Go V1 (`Take-Pilot-Go.V1-20260914`)

## Contents

- Broadcast-style level meter (gradient bar, linear dB scale -36 to 0)
- Peak hold line + numeric Peak readout aligned to scale markings
- Playback, monitoring, and recording meter support
- Client folder browse/create in Settings; session UI updates
- Load Previous Session; open current client folder on exit
- GitHub remote: `take-pilot-go` (see working copy `.git` for latest push)

## Restore

```bash
cp -a ~/Projects/Take-Pilot-Go.Meter-Marks-initial-workable-release-20261024 ~/Projects/Quick-Takes-Go-restored
cd ~/Projects/Quick-Takes-Go-restored
source ~/Projects/vo-quick-takes/.venv/bin/activate
pip install -e .
python -m vo_takes
```
