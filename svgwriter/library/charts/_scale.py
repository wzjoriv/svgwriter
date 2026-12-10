"""
Scales from data to drawing: linear and log value scales with nice ticks, and category bands.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any, Literal

import numpy as np

from ._constants import NICE_STEPS, TICKS

__all__ = ["BandScale", "LinearScale", "LogScale", "Scale", "ScaleName", "format_tick", "make_scale", "nice_ticks"]

ScaleName = Literal["linear", "log", "category"]


def nice_step(span: float, count: int) -> float:
    """The smallest step of 1, 2, 2.5 or 5 times a power of ten that cuts *span* into at most about *count* parts."""
    raw = span / max(count, 1)
    magnitude = 10.0 ** math.floor(math.log10(raw))
    for mantissa in NICE_STEPS:
        if mantissa * magnitude >= raw * (1 - 1e-9):
            return mantissa * magnitude
    return 10 * magnitude


def nice_ticks(low: float, high: float, count: int = TICKS, *, extend: bool = True) -> list[float]:
    """Ticks on a nice step covering *low* .. *high*; with *extend* the first and last tick enclose the range.

    Examples
    --------
    >>> nice_ticks(0, 87)
    [0.0, 20.0, 40.0, 60.0, 80.0, 100.0]
    >>> nice_ticks(-3, 12, 4)
    [-5.0, 0.0, 5.0, 10.0, 15.0]
    """
    if not (math.isfinite(low) and math.isfinite(high)):
        raise ValueError(f"axis range must be finite numbers, got {low} .. {high}")
    if high < low:
        low, high = high, low
    if high == low:
        pad = abs(low) * 0.1 or 1.0
        low, high = low - pad, high + pad
    step = nice_step(high - low, count)
    if extend:
        first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    else:
        first, last = math.ceil(low / step - 1e-9), math.floor(high / step + 1e-9)
    return [_clean(index * step) for index in range(first, last + 1)]


def _clean(value: float) -> float:
    return float(f"{value:.12g}") + 0.0


def format_tick(value: float, step: float, format: str | None = None) -> str:  # noqa: A002
    """A tick label: *format* (a format spec like ``",.1f"`` or a ``str.format`` template) or a short number.

    Without a format, numbers of ten thousand and up are written with a ``k``, ``M`` or ``B`` suffix, and
    decimals follow the step.

    Examples
    --------
    >>> format_tick(25000, 5000), format_tick(0.25, 0.05), format_tick(3, 1, "{:.0%}")
    ('25k', '0.25', '300%')
    """
    if format is not None:
        return format.format(value) if "{" in format else builtin_format(value, format)
    if value == 0:
        return "0"
    big = max(abs(value), abs(step))
    for limit, unit, suffix in ((1e9, 1e9, "B"), (1e6, 1e6, "M"), (1e4, 1e3, "k")):
        if big >= limit:
            return _decimal(value / unit, step / unit) + suffix
    return _decimal(value, step)


builtin_format = format


def _decimal(value: float, step: float) -> str:
    digits = 0
    if step > 0:
        while digits < 10 and abs(round(step * 10**digits) - step * 10**digits) > 1e-6 * 10**digits:
            digits += 1
    text = f"{value:,.{digits}f}"
    return "0" if text.strip("-0.,") == "" else text


class Scale:
    """Maps data to drawing positions along one axis, with the ticks to label."""

    ticks: list[float]
    labels: list[str]

    def map(self, values: Any) -> np.ndarray:
        """Drawing positions of *values* (an array)."""
        raise NotImplementedError


class LinearScale(Scale):
    """A linear value scale over nice ticks."""

    def __init__(self, low: float, high: float, start: float, end: float, *, count: int = TICKS,
                 nice: bool = True, format: str | None = None) -> None:  # noqa: A002
        self.ticks = nice_ticks(low, high, count, extend=nice)
        if nice:
            low, high = self.ticks[0], self.ticks[-1]
        elif high == low:
            low, high = low - 1, high + 1
        self.low, self.high, self.start, self.end = low, high, start, end
        step = self.ticks[1] - self.ticks[0] if len(self.ticks) > 1 else abs(high - low)
        self.labels = [format_tick(tick, step, format) for tick in self.ticks]

    def map(self, values: Any) -> np.ndarray:
        values = np.asarray(values, dtype=float)
        return self.start + (values - self.low) / (self.high - self.low) * (self.end - self.start)


class LogScale(Scale):
    """A log-10 value scale with ticks at powers of ten (and 2 and 5 times them over short ranges)."""

    def __init__(self, low: float, high: float, start: float, end: float, *, count: int = TICKS,
                 nice: bool = True, format: str | None = None) -> None:  # noqa: A002
        if low <= 0 or high <= 0:
            raise ValueError(f"a log axis needs values above zero, got {min(low, high):g}")
        low, high = min(low, high), max(low, high)
        first, last = math.floor(math.log10(low) + 1e-9), math.ceil(math.log10(high) - 1e-9)
        if last == first:
            last += 1
        if nice:
            low, high = 10.0**first, 10.0**last
        multiples = (1, 2, 5) if last - first <= count // 2 else (1,)
        ticks = [_clean(m * 10.0**p) for p in range(first, last + 1) for m in multiples]
        self.ticks = [tick for tick in ticks if low * (1 - 1e-9) <= tick <= high * (1 + 1e-9)]
        self.low, self.high, self.start, self.end = low, high, start, end
        self.labels = [format_tick(tick, tick, format) for tick in self.ticks]

    def map(self, values: Any) -> np.ndarray:
        values = np.log10(np.clip(np.asarray(values, dtype=float), self.low * 1e-12, None))
        span = math.log10(self.high) - math.log10(self.low)
        return self.start + (values - math.log10(self.low)) / span * (self.end - self.start)


class BandScale(Scale):
    """Equal bands, one per category; ``map`` gives band centres for category indexes."""

    def __init__(self, categories: Sequence[str], start: float, end: float, *, gap: float = 0.0) -> None:
        self.categories = list(categories)
        count = max(len(self.categories), 1)
        self.start, self.end = start, end
        self.step = (end - start) / count
        self.band = abs(self.step) * (1 - gap)
        self.ticks = [float(index) for index in range(len(self.categories))]
        self.labels = list(self.categories)

    def map(self, values: Any) -> np.ndarray:
        return self.start + (np.asarray(values, dtype=float) + 0.5) * self.step


def make_scale(name: ScaleName, domain: Any, start: float, end: float, *, count: int = TICKS, nice: bool = True,
               format: str | None = None, gap: float = 0.0) -> Scale:  # noqa: A002
    """The scale called *name* over *domain* (``(low, high)``, or category labels for ``"category"``)."""
    if name == "category":
        return BandScale([str(label) for label in domain], start, end, gap=gap)
    low, high = (float(value) for value in domain)
    if name == "log":
        return LogScale(low, high, start, end, count=count, nice=nice, format=format)
    if name == "linear":
        return LinearScale(low, high, start, end, count=count, nice=nice, format=format)
    raise ValueError(f"unknown axis scale {name!r}: use 'linear', 'log' or 'category'")
