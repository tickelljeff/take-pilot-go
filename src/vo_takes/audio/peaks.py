"""Shared peak-level tracking for monitor, record, and playback."""

from __future__ import annotations

import threading


class PeakTracker:
    def __init__(self, channels: int = 2) -> None:
        self._lock = threading.Lock()
        self._channels = max(1, channels)
        self._peaks = [0.0] * self._channels

    def reset(self, channels: int | None = None) -> None:
        with self._lock:
            if channels is not None:
                self._channels = max(1, channels)
            self._peaks = [0.0] * self._channels

    def observe(self, levels: list[float]) -> None:
        with self._lock:
            for index, level in enumerate(levels):
                if index >= len(self._peaks):
                    break
                if level > self._peaks[index]:
                    self._peaks[index] = level

    def read(self, channels: int) -> list[float]:
        count = max(1, channels)
        with self._lock:
            values = [self._peaks[index] if index < len(self._peaks) else 0.0 for index in range(count)]
            for index in range(min(count, len(self._peaks))):
                self._peaks[index] = 0.0
            return values

    def read_peak(self) -> float:
        return max(self.read(1))
