"""
Gaussian blur computed directly on pixel arrays, shared by the desktop float filters and the browser backend.
"""

from __future__ import annotations

import math

import numpy as np

from ._constants import BOX_BLUR_SIGMA, GAUSSIAN_REACH

__all__ = ["gaussian"]


def _span(pixels: np.ndarray, axis: int, start: int, stop: int) -> np.ndarray:
    """The slice ``start:stop`` of *pixels* along *axis*."""
    return pixels[(slice(None),) * axis + (slice(start, stop),)]


def _box(pixels: np.ndarray, axis: int, before: int, after: int) -> np.ndarray:
    """Sum of each pixel's window from *before* pixels back to *after* ahead along *axis*, zero outside."""
    size = before + after + 1
    pad = [(0, 0)] * pixels.ndim
    pad[axis] = (before + 1, after)
    sums = np.cumsum(np.pad(pixels, pad), axis=axis)
    length = pixels.shape[axis]
    return np.subtract(_span(sums, axis, size, size + length), _span(sums, axis, 0, length))


def gaussian(pixels: np.ndarray, axis: int, sigma: float) -> np.ndarray:
    """*pixels* blurred along *axis*: the exact kernel below ``BOX_BLUR_SIGMA``, three box passes above, as SVG allows."""
    if sigma <= 0:
        return pixels
    if sigma >= BOX_BLUR_SIGMA:
        d = math.floor(sigma * 3 * math.sqrt(2 * math.pi) / 4 + 0.5)
        half = d // 2
        windows = [(half, half)] * 3 if d % 2 else [(half, half - 1), (half - 1, half), (half, half)]
        margin = 3 * half
        pad = [(0, 0)] * pixels.ndim
        pad[axis] = (margin, margin)
        spread = np.pad(pixels, pad)
        for before, after in windows:
            spread = _box(spread, axis, before, after)
        return _span(spread, axis, margin, margin + pixels.shape[axis]) / math.prod(
            before + after + 1 for before, after in windows)
    reach = math.ceil(GAUSSIAN_REACH * sigma)
    offsets = np.arange(-reach, reach + 1)
    weights = np.exp(-offsets ** 2 / (2 * sigma * sigma))
    weights = (weights / weights.sum()).astype(pixels.dtype)
    pad = [(0, 0)] * pixels.ndim
    pad[axis] = (reach, reach)
    padded = np.pad(pixels, pad)
    length = pixels.shape[axis]
    result = np.zeros_like(pixels)
    for index, weight in enumerate(weights):
        result += weight * _span(padded, axis, index, index + length)
    return result
