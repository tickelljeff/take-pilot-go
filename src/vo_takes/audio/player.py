"""Non-blocking audio playback."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf
from PySide6.QtCore import QObject, Signal

from vo_takes.audio.devices import (
    output_channels_for_device,
    playback_device_candidates,
)
from vo_takes.audio.routing import prepare_playback_buffer
from vo_takes.audio.peaks import PeakTracker
from vo_takes.platform import get_platform

_POLL_INTERVAL_SECONDS = 0.02


class Player(QObject):
    started = Signal()
    finished = Signal()
    error = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._playing = False
        self._generation = 0
        self._thread: threading.Thread | None = None
        self._playback_tracker = PeakTracker()
        self._playback_channels = 1

    @property
    def is_playing(self) -> bool:
        with self._lock:
            return self._playing

    def read_peaks(self, channels: int | None = None) -> list[float]:
        with self._lock:
            count = channels or self._playback_channels
            return self._playback_tracker.read(count)

    def read_peak(self) -> float:
        values = self.read_peaks()
        return max(values) if values else 0.0

    def play_async(self, path: Path, device_index: int | None = None) -> None:
        self._cancel_playback(emit_finished=False)
        with self._lock:
            generation = self._generation

        thread = threading.Thread(
            target=self._play_worker,
            args=(path, device_index, generation),
            daemon=True,
            name="quick-takes-go-playback",
        )
        with self._lock:
            self._thread = thread
        thread.start()

    def stop(self) -> None:
        self._cancel_playback(emit_finished=True)

    def _cancel_playback(self, *, emit_finished: bool) -> None:
        with self._lock:
            was_playing = self._playing
            self._generation += 1
            self._playing = False

        # sd.stop() must run on the playback thread; the worker polls generation
        # and stops PortAudio itself when playback is cancelled.
        self._join_worker_thread()

        if emit_finished and was_playing:
            self.finished.emit()

    def _join_worker_thread(self) -> None:
        thread = self._thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=3.0)

    def _is_active(self, generation: int) -> bool:
        with self._lock:
            return generation == self._generation

    def _mark_playing(self, generation: int) -> bool:
        with self._lock:
            if generation != self._generation:
                return False
            self._playing = True
            return True

    def _mark_stopped(self, generation: int) -> bool:
        with self._lock:
            if generation != self._generation:
                return False
            self._playing = False
            return True

    def _stop_portaudio(self) -> None:
        sd.stop()

    def _wait_for_playback(self, generation: int) -> bool:
        while self._is_active(generation):
            stream = sd.get_stream()
            if stream is None or not stream.active:
                return True
            time.sleep(_POLL_INTERVAL_SECONDS)

        self._stop_portaudio()
        return False

    def _play_buffer_with_stream(
        self,
        buffer: np.ndarray,
        sample_rate: int,
        device_index: int,
        generation: int,
    ) -> bool:
        position = 0
        total_frames = len(buffer)

        playback_channels = max(1, buffer.shape[1])
        with self._lock:
            self._playback_channels = playback_channels
            self._playback_tracker.reset(playback_channels)

        def callback(outdata, frames, _time, status) -> None:
            nonlocal position
            if status:
                pass
            if not self._is_active(generation):
                outdata.fill(0)
                raise sd.CallbackStop()

            end = min(position + frames, total_frames)
            if position >= total_frames:
                outdata.fill(0)
                raise sd.CallbackStop()

            chunk = buffer[position:end]
            if chunk.shape[0] < frames:
                outdata[: chunk.shape[0]] = chunk
                outdata[chunk.shape[0] :].fill(0)
            else:
                outdata[:] = chunk

            if chunk.size:
                if chunk.ndim == 1:
                    levels = [float(np.max(np.abs(chunk)))]
                else:
                    levels = [float(value) for value in np.max(np.abs(chunk), axis=0)]
                with self._lock:
                    self._playback_tracker.observe(levels)

            position = end
            if position >= total_frames:
                raise sd.CallbackStop()

        stream = sd.OutputStream(
            samplerate=sample_rate,
            device=device_index,
            channels=buffer.shape[1],
            callback=callback,
            finished_callback=lambda: None,
        )
        try:
            stream.start()
            while self._is_active(generation) and stream.active:
                time.sleep(_POLL_INTERVAL_SECONDS)
            if not self._is_active(generation):
                self._stop_portaudio()
                stream.stop()
                return False
            return position >= total_frames
        finally:
            if stream.active:
                stream.stop()
            stream.close()

    def _play_worker(self, path: Path, device_index: int | None, generation: int) -> None:
        if not self._mark_playing(generation):
            return

        self.started.emit()

        try:
            data, sample_rate = sf.read(path, always_2d=True)
            if not self._is_active(generation):
                return

            last_error: Exception | None = None
            for candidate in playback_device_candidates(device_index):
                if not self._is_active(generation):
                    return
                try:
                    output_channels = output_channels_for_device(candidate, data.shape[1])
                    buffer = prepare_playback_buffer(data, output_channels)
                    if not self._is_active(generation):
                        return
                    get_platform().prepare_playback_output(candidate)
                    if self._play_buffer_with_stream(buffer, sample_rate, candidate, generation):
                        last_error = None
                        break
                except Exception as exc:
                    last_error = exc
                    self._stop_portaudio()

            if not self._is_active(generation):
                return

            if last_error is not None:
                raise last_error
        except Exception as exc:
            self._stop_portaudio()
            if self._mark_stopped(generation):
                self.error.emit(str(exc))
                self.finished.emit()
            return

        self._stop_portaudio()
        if self._mark_stopped(generation):
            self.finished.emit()
