"""Input level monitoring."""

from __future__ import annotations

import numpy as np
import sounddevice as sd

from vo_takes.audio.gain import block_peak_levels
from vo_takes.audio.peaks import PeakTracker
from vo_takes.config import BLOCK_SIZE


class LevelMonitor:
    def __init__(self) -> None:
        self._stream: sd.InputStream | None = None
        self._tracker = PeakTracker()
        self._channels = 1
        self._active = False

    @property
    def is_active(self) -> bool:
        return self._active

    def start(
        self,
        device_index: int,
        sample_rate: int,
        channels: int = 1,
        gain_db: float = 0,
    ) -> None:
        self.stop()
        self._channels = max(1, channels)
        self._tracker.reset(self._channels)

        def callback(indata: np.ndarray, _frames: int, _time, _status) -> None:
            self._tracker.observe(block_peak_levels(indata, gain_db))

        self._stream = sd.InputStream(
            device=device_index,
            channels=channels,
            samplerate=sample_rate,
            blocksize=BLOCK_SIZE,
            dtype="float32",
            callback=callback,
        )
        self._stream.start()
        self._active = True

    def stop(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        self._active = False
        self._tracker.reset(self._channels)

    def read_peaks(self, channels: int | None = None) -> list[float]:
        return self._tracker.read(channels or self._channels)

    def read_peak(self) -> float:
        return max(self.read_peaks()) if self._channels else 0.0
