"""
Scales from data to drawing: linear and log value scales with nice ticks, time scales and category bands.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any, Literal

import numpy as np

from ._constants import NICE_STEPS, TICKS, TIME_FORMATS, TIME_PATTERN, TIME_STEPS, TIME_UNITS, WEEK_START

__all__ = ["BandScale", "LinearScale", "LogScale", "Scale", "ScaleName", "TimeScale", "check_format", "format_tick",
           "make_scale", "nice_ticks", "seconds"]

ScaleName = Literal["linear", "log", "category", "time"]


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


def check_format(owner: str, name: str, format: object) -> None:  # noqa: A002
    """Raise a ValueError naming *owner*'s *name* argument when *format* cannot write a number.

    A time pattern (``"%b %Y"``) is left to the time axis that reads it.

    Parameters
    ----------
    owner : str
        The chart or part taking the format (``"Bar"``).
    name : str
        The argument (``"format"``, ``"y_format"``).
    format : object
        The given format; None passes.

    Examples
    --------
    >>> check_format("Bar", "format", ",.1f")
    >>> try:
    ...     check_format("Bar", "format", "{:.0q}")
    ... except ValueError as error:
    ...     print(error)
    Bar format='{:.0q}' cannot write a number (Unknown format code 'q' for object of type 'float'); use a format \
spec like ',.1f' or a template like '{:.0%}'
    """
    if format is None:
        return
    if not isinstance(format, str):
        raise TypeError(f"{owner} {name} is a format string like ',.1f' or '{{:.0%}}', got {type(format).__name__}")
    if TIME_PATTERN.search(format):
        return
    try:
        format.format(1.5) if "{" in format else builtin_format(1.5, format)
    except (ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
        raise ValueError(f"{owner} {name}={format!r} cannot write a number ({error}); use a format spec like ',.1f' "
                         "or a template like '{:.0%}'") from None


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
    """Equal bands, one per category; ``map`` gives band centers for category indexes."""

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


def seconds(values: Any) -> np.ndarray:
    """Datetimes (numpy ``datetime64``) as float seconds since 1970 (NaT as NaN); numbers pass through.

    Examples
    --------
    >>> seconds(np.array(["1970-01-02"], dtype="datetime64[D]")).tolist()
    [86400.0]
    """
    array = np.asarray(values)
    if array.dtype.kind != "M":
        return np.asarray(array, dtype=float)
    stamps = array.astype("datetime64[us]")
    found = stamps.astype(np.int64).astype(float) / 1e6
    return np.where(np.isnat(stamps), np.nan, found)


def _stamp(value: float) -> datetime:
    return datetime.fromtimestamp(value, tz=timezone.utc)


def _time_ticks(low: float, high: float, count: int) -> tuple[list[float], str]:
    """Ticks on calendar boundaries between *low* and *high* (wall-clock seconds), and the step unit.

    Times count from 1970 on the data's own wall clock, so hours, days (at midnight), weeks (Mondays),
    months (the 1st) and years (January 1st) fall on round local times. The step is the largest one that
    keeps within *count* ticks and still gives at least two.

    Examples
    --------
    >>> hours = _time_ticks(8 * 3600, 17 * 3600, 5)
    >>> [_stamp(tick).strftime("%H") for tick in hours[0]], hours[1]
    (['08', '10', '12', '14', '16'], 'hour')
    """
    span = max(high - low, 1.0)
    fit = next((index for index, (unit, step) in enumerate(TIME_STEPS) if TIME_UNITS[unit] * step * count >= span),
               len(TIME_STEPS))
    if fit == len(TIME_STEPS):
        years = max(1, round(nice_step(span / TIME_UNITS["year"], count)))
        return _calendar_ticks(low, high, "year", years), "year"
    for unit, step in reversed(TIME_STEPS[:fit + 1]):
        ticks = _calendar_ticks(low, high, unit, step)
        if len(ticks) >= 2:
            return ticks, unit
    return ticks, unit


def _calendar_ticks(low: float, high: float, unit: str, step: int) -> list[float]:
    """Ticks every *step* *unit*s on calendar boundaries within ``[low, high]``."""
    if unit == "year":
        first, last = _stamp(low).year, _stamp(high).year + 1
        moments = [datetime(year, 1, 1, tzinfo=timezone.utc) for year in range(first - first % step, last + 1, step)]
    elif unit == "month":
        start = _stamp(low)
        index = start.year * 12 + (start.month - 1) // step * step
        moments = []
        while True:
            moment = datetime(index // 12, index % 12 + 1, 1, tzinfo=timezone.utc)
            if moment.timestamp() > high:
                break
            moments.append(moment)
            index += step
    else:
        size = TIME_UNITS[unit] * step
        origin = WEEK_START * TIME_UNITS["day"] if (unit, step) == ("day", 7) else 0.0
        first = math.ceil((low - origin) / size - 1e-9) * size + origin
        return np.arange(first, high + 1e-6, size).tolist()
    return [moment.timestamp() for moment in moments if low - 1e-6 <= moment.timestamp() <= high + 1e-6]


class TimeScale(Scale):
    """A time scale over datetimes, with ticks on whole seconds, minutes, hours, days, months or years."""

    def __init__(self, low: float, high: float, start: float, end: float, *, count: int = TICKS,
                 format: str | None = None) -> None:  # noqa: A002
        if high == low:
            low, high = low - TIME_UNITS["day"] / 2, high + TIME_UNITS["day"] / 2
        self.low, self.high, self.start, self.end = min(low, high), max(low, high), start, end
        self.ticks, unit = _time_ticks(self.low, self.high, count)
        pattern = format or TIME_FORMATS[unit]
        self.labels = [_stamp(tick).strftime(pattern) for tick in self.ticks]

    def map(self, values: Any) -> np.ndarray:
        return self.start + (seconds(values) - self.low) / (self.high - self.low) * (self.end - self.start)


def make_scale(name: ScaleName, domain: Any, start: float, end: float, *, count: int = TICKS, nice: bool = True,
               format: str | None = None, gap: float = 0.0) -> Scale:  # noqa: A002
    """The scale called *name* over *domain* (``(low, high)``, or category labels for ``"category"``)."""
    if name == "category":
        return BandScale([str(label) for label in domain], start, end, gap=gap)
    low, high = (float(value) for value in seconds(np.asarray(domain)))
    if name == "time":
        return TimeScale(low, high, start, end, count=count, format=format)
    if name == "log":
        return LogScale(low, high, start, end, count=count, nice=nice, format=format)
    if name == "linear":
        return LinearScale(low, high, start, end, count=count, nice=nice, format=format)
    raise ValueError(f"unknown axis scale {name!r}: use 'linear', 'log', 'time' or 'category'")
