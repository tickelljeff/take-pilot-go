"""Non-blocking audio capture."""

from __future__ import annotations

import threading
from typing import Callable

import numpy as np
import sounddevice as sd

from vo_takes.audio.gain import apply_input_gain
from vo_takes.config import BLOCK_SIZE


class Recorder:
    def __init__(self) -> None:
        self._stream: sd.InputStream | None = None
        self._blocks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._recording = False
        self._channels = 1
        self._peak = 0.0

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start(
        self,
        device_index: int,
        sample_rate: int,
        channels: int = 1,
        gain_db: float = 0,
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        with self._lock:
            if self._recording:
                raise RuntimeError("Already recording.")

            self._blocks = []
            self._channels = channels
            self._peak = 0.0

            def callback(indata: np.ndarray, _frames: int, _time, status) -> None:
                if status:
                    pass
                block = apply_input_gain(indata, gain_db)
                peak = float(np.max(np.abs(block)))
                self._blocks.append(block)
                with self._lock:
                    self._peak = max(self._peak, peak)

            try:
                self._stream = sd.InputStream(
                    device=device_index,
                    channels=channels,
                    samplerate=sample_rate,
                    blocksize=BLOCK_SIZE,
                    dtype="float32",
                    callback=callback,
                )
                self._stream.start()
                self._recording = True
            except Exception as exc:
                self._stream = None
                self._recording = False
                if on_error:
                    on_error(exc)
                raise

    def read_peak(self) -> float:
        with self._lock:
            value = self._peak
            self._peak = 0.0
            return value

    def stop(self) -> np.ndarray:
        with self._lock:
            if not self._recording or self._stream is None:
                raise RuntimeError("Not recording.")
            stream = self._stream
            self._stream = None
            self._recording = False
            blocks = self._blocks
            channels = self._channels

        stream.stop()
        stream.close()

        if not blocks:
            return np.zeros((0, channels), dtype="float32")

        return np.concatenate(blocks, axis=0)
