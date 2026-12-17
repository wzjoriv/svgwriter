"""
Path data through a projective (perspective) map: lines stay exact, curves are split until close enough.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ._constants import EYE_MARGIN, PROJECTION_TOLERANCE

if TYPE_CHECKING:
    from ..model.pathdata.data import PathData

__all__ = ["needed_splits", "project_data"]

_CHECKS = np.array([0.25, 0.5, 0.75])
_MAX_SPLITS = 256


def _curve(p: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Points and derivatives of the cubic with control points *p* ``(4, 2)`` at parameters *t*."""
    u = 1.0 - t
    point = (u**3)[:, None] * p[0] + (3 * u * u * t)[:, None] * p[1] + (3 * u * t * t)[:, None] * p[2] \
        + (t**3)[:, None] * p[3]
    slope = (3 * u * u)[:, None] * (p[1] - p[0]) + (6 * u * t)[:, None] * (p[2] - p[1]) \
        + (3 * t * t)[:, None] * (p[3] - p[2])
    return point, slope


def _projected(h: np.ndarray, point: np.ndarray, slope: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Projected points and their derivatives (quotient rule) under the homography *h*."""
    x = point @ h[:2, :2].T + h[:2, 2]
    w = np.maximum(point @ h[2, :2] + h[2, 2], EYE_MARGIN)
    dx = slope @ h[:2, :2].T
    dw = slope @ h[2, :2]
    return x / w[:, None], (dx * w[:, None] - x * dw[:, None]) / (w * w)[:, None]


def _pieces(h: np.ndarray, p: np.ndarray, n: int) -> np.ndarray:
    """The projected curve as *n* cubics ``(n, 4, 2)`` matching ends and end tangents (Hermite)."""
    t = np.linspace(0.0, 1.0, n + 1)
    point, slope = _projected(h, *_curve(p, t))
    step = 1.0 / n
    out = np.empty((n, 4, 2))
    out[:, 0] = point[:-1]
    out[:, 1] = point[:-1] + slope[:-1] * step / 3
    out[:, 2] = point[1:] - slope[1:] * step / 3
    out[:, 3] = point[1:]
    return out


def _error(h: np.ndarray, p: np.ndarray, n: int) -> float:
    """Largest gap between the projected curve and its *n*-piece stand-in, at three points per piece."""
    pieces = _pieces(h, p, n)
    t = (np.arange(n)[:, None] + _CHECKS[None, :]).ravel() / n
    truth, _ = _projected(h, *_curve(p, t))
    s = np.tile(_CHECKS, n)
    u = 1.0 - s
    blocks = np.repeat(pieces, len(_CHECKS), axis=0)
    guess = (u**3)[:, None] * blocks[:, 0] + (3 * u * u * s)[:, None] * blocks[:, 1] \
        + (3 * u * s * s)[:, None] * blocks[:, 2] + (s**3)[:, None] * blocks[:, 3]
    return float(np.max(np.hypot(*(truth - guess).T)))


def _curves(data: PathData) -> list[tuple[str, tuple[float, ...]]]:
    from ._flat._flatten import to_cubic

    return to_cubic(data)


def needed_splits(data: PathData, h: np.ndarray, tolerance: float = PROJECTION_TOLERANCE) -> list[int]:
    """How many pieces each curve of *data* needs under *h* to stay within *tolerance*.

    Parameters
    ----------
    data : PathData
        The outline before the map.
    h : numpy.ndarray
        The ``(3, 3)`` projective map.
    tolerance : float, optional
        Largest allowed gap in output units. Defaults to ``PROJECTION_TOLERANCE``.

    Returns
    -------
    list of int
        One count per cubic, in order.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter._internal._projection import needed_splits
    >>> set(needed_splits(svg.circle(0, 0, 10).local_outline(), np.eye(3)))
    {1}
    """
    counts = []
    current = np.zeros(2)
    for letter, values in _curves(data):
        if letter == "C":
            p = np.array([current, values[0:2], values[2:4], values[4:6]], dtype=float)
            n = 1
            while n < _MAX_SPLITS and _error(h, p, n) > tolerance:
                n *= 2
            counts.append(n)
        if values:
            current = np.array(values[-2:], dtype=float)
    return counts


def project_data(data: PathData, h: np.ndarray, splits: list[int] | None = None,
                 tolerance: float = PROJECTION_TOLERANCE) -> PathData:
    """*data* through the projective map *h*: line ends map exactly, each curve becomes enough cubics.

    Parameters
    ----------
    data : PathData
        The outline before the map.
    h : numpy.ndarray
        The ``(3, 3)`` projective map (rows of ``x, y, w``).
    splits : list of int, optional
        Pieces per curve (see :func:`needed_splits`); fixed counts keep the command structure
        the same across animation frames. Defaults to None, chosen per curve for *tolerance*.
    tolerance : float, optional
        Largest gap in output units when *splits* is None. Defaults to ``PROJECTION_TOLERANCE``.

    Returns
    -------
    PathData
        The projected outline (``M``, ``L``, ``C`` and ``Z`` only).

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter._internal._projection import project_data
    >>> str(project_data(svg.PathData("M0 0 L10 0"), np.array([[2.0, 0, 0], [0, 2, 0], [0, 0, 1]])))
    'M0 0 L20 0'
    """
    from ..model.pathdata.data import PathData

    if splits is None:
        splits = needed_splits(data, h, tolerance)
    counts = iter(splits)
    parts: list[str] = []
    current = np.zeros(2)

    def mapped(x: float, y: float) -> str:
        w = max(h[2, 0] * x + h[2, 1] * y + h[2, 2], EYE_MARGIN)
        return f"{_short((h[0, 0] * x + h[0, 1] * y + h[0, 2]) / w)} {_short((h[1, 0] * x + h[1, 1] * y + h[1, 2]) / w)}"

    for letter, values in _curves(data):
        if letter in "ML":
            parts.append(f"{letter}{mapped(*values)}")
        elif letter == "C":
            p = np.array([current, values[0:2], values[2:4], values[4:6]], dtype=float)
            for piece in _pieces(h, p, next(counts)):
                parts.append("C" + " ".join(f"{_short(x)} {_short(y)}" for x, y in piece[1:]))
        else:
            parts.append("Z")
        if values:
            current = np.array(values[-2:], dtype=float)
    return PathData(" ".join(parts))


def _short(value: float) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
