"""Prepare captured or recorded audio for playback devices."""

from __future__ import annotations

import numpy as np


def prepare_playback_buffer(data: np.ndarray, output_channels: int) -> np.ndarray:
    if data.ndim == 1:
        data = data.reshape(-1, 1)

    if output_channels <= 1:
        return data[:, :1]

    if data.shape[1] == 1 and output_channels >= 2:
        return np.repeat(data, output_channels, axis=1)

    if data.shape[1] > output_channels:
        return data[:, :output_channels]

    if data.shape[1] < output_channels:
        padded = np.zeros((data.shape[0], output_channels), dtype=data.dtype)
        padded[:, : data.shape[1]] = data
        return padded

    return data
