"""
Chart data in: plain lists, dicts of series, numpy arrays and pandas objects (duck-typed, never imported).
"""

from __future__ import annotations

import datetime
import numbers
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from ..._internal._messages import count

__all__ = ["Table", "is_pandas", "plain", "series_table", "times_of", "values_of"]

HINT = "pass a list of numbers, a dict of series, a numpy array or a pandas Series or DataFrame"


@dataclass(frozen=True)
class Table:
    """Series of values over shared categories: ``values[series, category]``."""

    names: list[str]
    categories: list[str]
    values: np.ndarray


def is_pandas(value: object) -> bool:
    """Whether *value* looks like a pandas Series or DataFrame (an index and ``to_numpy``)."""
    return hasattr(value, "index") and hasattr(value, "to_numpy") and not isinstance(value, np.ndarray)


def _is_frame(value: object) -> bool:
    return is_pandas(value) and hasattr(value, "columns")


def plain(data: Any) -> tuple[Any, list[str] | None]:
    """*data* as lists and dicts a saved file keeps, with the category labels a pandas index carries."""
    if _is_frame(data):
        return ({str(name): _floats(data[name]) for name in data.columns},
                [str(label) for label in data.index])
    if is_pandas(data):
        name = getattr(data, "name", None)
        values = _floats(data)
        return ({str(name): values} if name is not None else values), [str(label) for label in data.index]
    if isinstance(data, Mapping):
        return {str(key): plain(value)[0] if is_pandas(value) else value for key, value in data.items()}, None
    return data, None


def _floats(values: Any) -> list[float]:
    return [float(value) for value in np.asarray(values.to_numpy() if is_pandas(values) else values, dtype=float)]


def values_of(data: Any, owner: str, what: str = "data") -> np.ndarray:
    """One column of numbers from a list, an array or a pandas Series."""
    if data is None:
        raise ValueError(f"{owner} has no {what} to draw: {HINT}")
    try:
        array = np.asarray(data.to_numpy() if is_pandas(data) else data, dtype=float).ravel()
    except (TypeError, ValueError):
        raise ValueError(f"{owner} {what} must be numbers, got {type(data).__name__}") from None
    if not array.size:
        raise ValueError(f"{owner} has no {what} to draw: {HINT}")
    return array


def times_of(data: Any) -> np.ndarray | None:
    """*data* as a numpy ``datetime64`` array when it holds datetimes (dates, numpy or pandas times), else None.

    Times with a time zone keep their wall clock there (08:00 in Paris stays 08:00), so the axis reads in
    the data's own local time.

    Examples
    --------
    >>> import datetime
    >>> times_of([datetime.date(2026, 1, 1), datetime.date(2026, 2, 1)]).dtype.kind
    'M'
    >>> times_of([1, 2]) is None
    True
    >>> times_of([datetime.datetime(2026, 1, 1, 8, tzinfo=datetime.timezone(datetime.timedelta(hours=-5)))])
    array(['2026-01-01T08:00:00.000000'], dtype='datetime64[us]')
    """
    holder = getattr(data, "dt", data)
    if getattr(holder, "tz", None) is not None:
        data = holder.tz_localize(None)
    if is_pandas(data) or hasattr(data, "tz_localize"):
        data = data.to_numpy()
    if isinstance(data, np.ndarray) and data.dtype == object:
        data = data.tolist()
    if isinstance(data, np.ndarray):
        return data.astype("datetime64[us]") if data.dtype.kind == "M" else None
    if isinstance(data, (datetime.date, np.datetime64)):
        data = [data]
    if isinstance(data, (list, tuple)) and data and all(
            isinstance(item, (datetime.date, np.datetime64)) or item is None for item in data):
        return np.array([np.datetime64("NaT") if item is None else _naive(item) for item in data],
                        dtype="datetime64[us]")
    return None


def _naive(item: Any) -> Any:
    """A datetime's wall clock without its time zone (numpy keeps no zones)."""
    if isinstance(item, datetime.datetime) and item.tzinfo is not None:
        return item.replace(tzinfo=None)
    return item


def _scalar(value: object) -> bool:
    return isinstance(value, numbers.Number) or (isinstance(value, np.ndarray) and value.ndim == 0)


def series_table(data: Any, labels: Sequence[Any] | None, owner: str) -> Table:
    """Read *data* as named series over categories.

    A list or 1-D array is one series; a dict of numbers maps categories to values; a dict of lists maps series
    names to values; a 2-D array or a list of lists is one series per row; a pandas DataFrame is one series per
    column over its index, and a pandas Series one series over its index.
    """
    data, index = plain(data)
    names: list[str]
    categories: list[str] | None = None
    if isinstance(data, Mapping):
        if not data:
            raise ValueError(f"{owner} has no data to draw: {HINT}")
        if all(_scalar(value) for value in data.values()):
            names, categories = [""], [str(key) for key in data]
            rows = [[float(value) for value in data.values()]]
        else:
            names = [str(key) for key in data]
            rows = [values_of(value, owner).tolist() for value in data.values()]
            if len({len(row) for row in rows}) > 1:
                sizes = ", ".join(f"{name}: {len(row)}" for name, row in zip(names, rows, strict=True))
                raise ValueError(f"{owner} series must have the same length, got {sizes}")
        values = np.asarray(rows, dtype=float)
    else:
        if data is None:
            raise ValueError(f"{owner} has no data to draw: {HINT}")
        try:
            values = np.asarray(data, dtype=float)
        except (TypeError, ValueError):
            raise ValueError(f"{owner} data must be numbers: {HINT}") from None
        if values.ndim == 1:
            values = values[None, :]
        if values.ndim != 2:
            raise ValueError(f"{owner} data must be one or two dimensional, got {values.ndim} dimensions")
        names = [""] if len(values) == 1 else [f"Series {index + 1}" for index in range(len(values))]
    if not values.size:
        raise ValueError(f"{owner} has no data to draw: {HINT}")
    if labels is not None:
        categories = [str(label) for label in labels]
    elif categories is None:
        categories = index if index is not None else [str(index + 1) for index in range(values.shape[1])]
    if len(categories) != values.shape[1]:
        raise ValueError(f"{owner} has {count(values.shape[1], 'value')} per series but {count(len(categories), 'label')}")
    return Table(names, categories, values)
