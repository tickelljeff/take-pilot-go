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
