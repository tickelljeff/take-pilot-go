"""Input gain processing."""

from __future__ import annotations

import numpy as np


def gain_linear(gain_db: float) -> float:
    return 10 ** (gain_db / 20.0)


def apply_input_gain(samples: np.ndarray, gain_db: float) -> np.ndarray:
    if gain_db == 0:
        return samples.astype(np.float32, copy=False)
    return np.clip(samples * gain_linear(gain_db), -1.0, 1.0).astype(np.float32)


def apply_input_gain_peak(peak: float, gain_db: float) -> float:
    if gain_db == 0:
        return peak
    return min(1.0, peak * gain_linear(gain_db))


def block_peak_levels(indata: np.ndarray, gain_db: float) -> list[float]:
    """Peak level per channel after input gain (matches recorded sample levels)."""
    if indata.size == 0:
        channels = indata.shape[1] if indata.ndim == 2 else 1
        return [0.0] * channels
    if indata.ndim == 1:
        indata = indata.reshape(-1, 1)
    block = apply_input_gain(indata, gain_db)
    return [float(value) for value in np.max(np.abs(block), axis=0)]
