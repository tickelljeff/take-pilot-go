"""Input level monitoring."""

from __future__ import annotations

import threading

import numpy as np
import sounddevice as sd

from vo_takes.audio.gain import apply_input_gain_peak
from vo_takes.config import BLOCK_SIZE


class LevelMonitor:
    def __init__(self) -> None:
        self._stream: sd.InputStream | None = None
        self._lock = threading.Lock()
        self._peak = 0.0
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

        def callback(indata: np.ndarray, _frames: int, _time, _status) -> None:
            peak = apply_input_gain_peak(float(np.max(np.abs(indata))), gain_db)
            with self._lock:
                self._peak = peak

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
        with self._lock:
            self._peak = 0.0

    def read_peak(self) -> float:
        with self._lock:
            value = self._peak
            self._peak = 0.0
            return value
