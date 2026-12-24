"""Pixel-art helpers: sprites drawn from rows of characters and stepped skylines snapped to the pixel grid."""

from collections.abc import Sequence

import numpy as np

import svgwriter as svg

CLEAR = "."   # a see-through pixel in a sprite


def sprite(rows: Sequence[str], palette: dict[str, str], *, cell: float) -> svg.batch.Batch:
    """One rectangle per run of same-colored pixels in *rows*, each pixel *cell* units square.

    Each character of a row names a color of *palette*; ``"."`` leaves the pixel clear.
    """
    xs, ys, widths, fills = [], [], [], []
    for row, line in enumerate(rows):
        start = 0
        for column in range(1, len(line) + 1):
            if column == len(line) or line[column] != line[start]:
                if line[start] != CLEAR:
                    xs.append(start)
                    ys.append(row)
                    widths.append(column - start)
                    fills.append(palette[line[start]])
                start = column
    cells = np.array([xs, ys, widths], dtype=float) * cell
    return svg.batch.rects(cells[0], cells[1], cells[2], cell, fill=fills, shape_rendering="crispEdges")


def skyline(heights: Sequence[float] | np.ndarray, *, left: float, step: float, base: float) -> list[tuple[float, float]]:
    """A stepped outline: one flat top per entry of *heights*, each *step* wide, closed along *base*."""
    points = [(left, base)]
    for index, height in enumerate(heights):
        top = base - round(height / step) * step
        points += [(left + index * step, top), (left + (index + 1) * step, top)]
    return [*points, (left + len(heights) * step, base)]


def ridge(count: int, *, seed: int, low: float, high: float, waves: Sequence[float]) -> np.ndarray:
    """*count* heights between *low* and *high* from a few sine waves, periodic over *count* entries."""
    rng = np.random.default_rng(seed)
    phase = np.arange(count) / count * 2 * np.pi
    wave = sum((np.sin(phase * frequency + rng.uniform(0, 2 * np.pi)) / frequency for frequency in waves), np.zeros(count))
    wave = (wave - wave.min()) / np.ptp(wave)
    return low + wave * (high - low)


def pixelate(layers: Sequence[tuple[str, svg.types.Drawable]], *, area: svg.BBox, cell: float) -> list[str]:
    """Rows of characters for :func:`sprite`, one per *cell*-sized pixel of *area*.

    Each pixel takes the character of the last of *layers* (character, shape) whose shape holds its center, so
    shapes built with boolean operations come out as pixel art; a pixel no shape holds stays ``"."``.
    """
    columns, rows = round(area.width / cell), round(area.height / cell)
    xs, ys = np.meshgrid(area.x + (np.arange(columns) + 0.5) * cell, area.y + (np.arange(rows) + 0.5) * cell)
    centers = np.column_stack([xs.ravel(), ys.ravel()])
    grid = np.full(rows * columns, CLEAR)
    for character, shape in layers:
        grid[shape.contains(centers)] = character
    return ["".join(row) for row in grid.reshape(rows, columns)]


def snap(value: float, step: float) -> float:
    """*value* rounded to the nearest multiple of *step*, so shapes keep to the pixel grid."""
    return round(value / step) * step
