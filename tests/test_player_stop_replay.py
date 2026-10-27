"""Tests for playback stop/replay race."""

from __future__ import annotations

import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from PySide6.QtWidgets import QApplication

from vo_takes.audio.player import Player


app = QApplication.instance() or QApplication(sys.argv)


class PlayerStopReplayTests(unittest.TestCase):
    def test_stop_then_replay_does_not_crash(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            wav_path = Path(tmp.name)

        try:
            sf.write(
                wav_path,
                np.zeros((48000 * 2, 1), dtype=np.float32),
                48000,
            )

            player = Player()
            finished = [0]
            player.finished.connect(lambda: finished.__setitem__(0, finished[0] + 1))

            player.play_async(wav_path)
            time.sleep(0.15)
            t0 = time.time()
            player.stop()
            elapsed = time.time() - t0
            self.assertLess(elapsed, 1.0, "stop() blocked too long (possible deadlock)")
            app.processEvents()
            time.sleep(0.1)

            player.play_async(wav_path)
            time.sleep(0.15)
            player.stop()
            app.processEvents()

            player.play_async(wav_path)
            deadline = time.time() + 5
            while time.time() < deadline:
                app.processEvents()
                if not player.is_playing:
                    break
                time.sleep(0.05)
            player.stop()
            app.processEvents()
        finally:
            wav_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
