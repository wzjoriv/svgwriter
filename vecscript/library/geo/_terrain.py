"""
Elevation grids: contour levels and lines, hill shading, and sampling a grid at map points.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Literal

import numpy as np

from ._constants import NICE_STEPS

__all__ = ["Grid", "contour_levels", "contour_lines", "shade"]

Origin = Literal["upper", "lower"]


class Grid:
    """An elevation grid: values in rows and columns, the box they span in their CRS and which row is north."""

    def __init__(self, values: object, bounds: Sequence[float], origin: Origin) -> None:
        array = np.asarray(values, dtype=float)
        if array.ndim != 2 or min(array.shape) < 2:
            raise ValueError(f"an elevation grid is a 2D array of at least 2 by 2 values, not shape {array.shape}")
        if origin not in ("upper", "lower"):
            raise ValueError(f"origin must be 'upper' (row 0 is north) or 'lower' (row 0 is south), not {origin!r}")
        minx, miny, maxx, maxy = map(float, bounds)
        if not (maxx > minx and maxy > miny):
            raise ValueError(f"an elevation grid's bounds are (minx, miny, maxx, maxy) with an area, not {bounds!r}")
        self.values = array if origin == "upper" else array[::-1]
        self.bounds = (minx, miny, maxx, maxy)

    def to_coordinates(self, columns: np.ndarray, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Fractional column and row indexes (row 0 north) to coordinates in the grid's CRS."""
        rows_count, columns_count = self.values.shape
        minx, miny, maxx, maxy = self.bounds
        return (minx + columns / (columns_count - 1) * (maxx - minx),
                maxy - rows / (rows_count - 1) * (maxy - miny))

    def sample(self, x: np.ndarray, y: np.ndarray, values: np.ndarray | None = None) -> np.ndarray:
        """*values* (the elevations by default) at coordinates, bilinear; NaN outside the grid."""
        grid = self.values if values is None else values
        rows_count, columns_count = grid.shape
        minx, miny, maxx, maxy = self.bounds
        column = (np.asarray(x, float) - minx) / (maxx - minx) * (columns_count - 1)
        row = (maxy - np.asarray(y, float)) / (maxy - miny) * (rows_count - 1)
        outside = (column < 0) | (column > columns_count - 1) | (row < 0) | (row > rows_count - 1)
        c0 = np.clip(np.floor(column), 0, columns_count - 2).astype(int)
        r0 = np.clip(np.floor(row), 0, rows_count - 2).astype(int)
        fc, fr = np.clip(column - c0, 0, 1), np.clip(row - r0, 0, 1)
        top = grid[r0, c0] * (1 - fc) + grid[r0, c0 + 1] * fc
        bottom = grid[r0 + 1, c0] * (1 - fc) + grid[r0 + 1, c0 + 1] * fc
        found = top * (1 - fr) + bottom * fr
        return np.where(outside, np.nan, found)


def contour_levels(values: np.ndarray, levels: int | Sequence[float]) -> tuple[np.ndarray, float | None]:
    """The contour levels: those given, or about *levels* of them at a round interval strictly between the lowest
    and highest heights; and that interval.

    Raises
    ------
    ValueError
        If the grid has no finite values or *levels* is below 1.
    """
    if not isinstance(levels, (int, np.integer)):
        return np.asarray(sorted(float(level) for level in levels)), None
    if levels < 1:
        raise ValueError(f"levels must be at least 1, not {levels}")
    finite = values[np.isfinite(values)]
    if not finite.size:
        raise ValueError("the elevation grid has no finite values")
    low, high = float(finite.min()), float(finite.max())
    if high <= low:
        return np.array([low]), None
    raw = (high - low) / levels
    power = 10.0 ** math.floor(math.log10(raw))
    step = min((lead * power for lead in (*NICE_STEPS, 10.0) if lead * power >= raw * (1 - 1e-9)),
               default=10.0 * power)
    start = math.floor(low / step + 1) * step
    return np.arange(start, high - step * 1e-9, step), step


def contour_lines(grid: Grid, level: float) -> list[np.ndarray]:
    """The contour lines of *grid* at *level*, as ``(N, 2)`` arrays in the grid's CRS.

    Raises
    ------
    ImportError
        If contourpy is not installed.
    """
    try:
        import contourpy
    except ImportError as error:
        from ..._internal._platform import missing

        raise missing("contourpy", "contour lines") from error
    generator = contourpy.contour_generator(z=np.ma.masked_invalid(grid.values))
    lines = []
    for line in generator.lines(level):
        array = np.asarray(line, dtype=float)
        if len(array) >= 2:
            x, y = grid.to_coordinates(array[:, 0], array[:, 1])
            lines.append(np.column_stack([x, y]))
    return lines


def shade(values: np.ndarray, cell: tuple[float, float], azimuth: float, altitude: float,
          exaggeration: float) -> np.ndarray:
    """Hill shading of an elevation grid (row 0 north): how much each cell faces the light, 0 to 1.

    *cell* is the cell's width and height in the elevation's unit; the light comes from *azimuth* degrees
    clockwise from north, *altitude* degrees above the horizon. Flat ground is ``sin(altitude)``.
    """
    filled = np.where(np.isfinite(values), values, np.nanmean(values) if np.isfinite(values).any() else 0.0)
    dy, dx = np.gradient(filled * exaggeration, -cell[1], cell[0])
    normal = np.stack([-dx, -dy, np.ones_like(dx)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    az, alt = math.radians(90.0 - azimuth), math.radians(altitude)
    light = np.array([math.cos(az) * math.cos(alt), math.sin(az) * math.cos(alt), math.sin(alt)])
    return np.clip(normal @ light, 0.0, 1.0)
