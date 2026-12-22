"""
Raster sizes from a ``pixels=`` value: two ints are the exact size, one int is the longer side.
"""

from __future__ import annotations

__all__ = ["raster_size"]


def raster_size(pixels: tuple[int, int] | int, width: float, height: float) -> tuple[int, int]:
    """The ``(columns, rows)`` of *pixels* for a *width* x *height* drawing.

    Parameters
    ----------
    pixels : (int, int) or int
        An exact size, or the length of the longer side, the other side following the drawing's aspect.
    width, height : float
        The drawing's size in any unit.

    Returns
    -------
    (int, int)
        Columns and rows, each at least 1; a square for a drawing without a size.

    Examples
    --------
    >>> from svgwriter._internal._raster_size import raster_size
    >>> raster_size(400, 200, 100), raster_size(400, 100, 200), raster_size((64, 48), 200, 100)
    ((400, 200), (200, 400), (64, 48))
    """
    if not isinstance(pixels, int):
        return int(pixels[0]), int(pixels[1])
    if width <= 0 or height <= 0:
        return pixels, pixels
    if width >= height:
        return pixels, max(1, round(pixels * height / width))
    return max(1, round(pixels * width / height)), pixels
