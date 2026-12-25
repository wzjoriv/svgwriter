"""
Path effects baked into plain path data, so every format draws them: roughened outlines, dashes as geometry, a
shape stamped along a path and tapered strokes.

The same functions are element methods (``el.roughen()``) and registered presets (``el.path_effect("roughen")``),
with the same parameters. Lengths may be numbers (user units) or lengths such as ``svg.mm(1)``, resolved against
the document holding the element; the defaults are CSS pixels, so they keep their size on a millimeter page.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from .._internal._backend import lazy_backend
from .._internal._page import effect_length
from .._internal._presets import PATH_EFFECTS
from ..model.pathdata.data import PathData
from ._constants import (
    DASH_INTERVALS,
    ROUGHEN_DEVIATION,
    ROUGHEN_FIT,
    ROUGHEN_SEGMENT,
    STAMP_SAMPLE,
    STAMP_SPACING,
    STAMP_STYLES,
    TAPER_SAMPLES,
    TAPER_WIDTHS,
)
from ._skia import filled_path, from_skia, geometry_data

if TYPE_CHECKING:
    import skia as sk

    from ..types import Geometry, LengthLike, StampOrient
else:
    sk = lazy_backend(globals(), "path effects")

__all__ = ["dash", "roughen", "stamp", "taper"]


def _apply(item: Geometry, effect: Any) -> PathData:
    data, evenodd = geometry_data(item)
    result = sk.Path()
    if effect is None or not effect.filterPath(result, filled_path(data, evenodd),
                                               sk.StrokeRec(sk.StrokeRec.kHairline_InitStyle), None):
        raise ValueError("the path effect produced nothing for this outline")
    return from_skia(result)


def roughen(item: Geometry, segment: LengthLike | None = None, deviation: LengthLike | None = None, *,
            seed: int = 0) -> PathData:
    """The outline of *item* broken into *segment*-long pieces, each end moved up to *deviation* at random.

    Both shrink on small outlines, to at most 1/8 and 1/24 of the outline's smaller side (its longer side for a
    line), so an icon keeps its shape where a card wobbles.

    Parameters
    ----------
    item : Element or PathData
        The outline.
    segment : float, str or Length, optional
        Length of the pieces. Defaults to None, 4 CSS pixels.
    deviation : float, str or Length, optional
        Largest move of a piece's end. Defaults to None, 1.5 CSS pixels.
    seed : int, optional
        Random seed; the same seed gives the same wobble. Defaults to 0.

    Returns
    -------
    PathData
        The roughened outline.

    Raises
    ------
    ValueError
        If *segment* is not positive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> data = svg.ops.roughen(svg.rect(0, 0, 40, 20), 4, 1, seed=3)
    >>> len(data) > 10
    True
    """
    pieces = effect_length(segment, item, ROUGHEN_SEGMENT)
    if pieces <= 0:
        raise ValueError(f"segment must be positive, got {pieces:g}")
    wobble = effect_length(deviation, item, ROUGHEN_DEVIATION)
    data, evenodd = geometry_data(item)
    bounds = filled_path(data, evenodd).computeTightBounds()
    size = min(bounds.width(), bounds.height()) or max(bounds.width(), bounds.height())
    if size > 0:
        pieces, wobble = min(pieces, size / ROUGHEN_FIT[0]), min(wobble, size / ROUGHEN_FIT[1])
    return _apply(item, sk.DiscretePathEffect.Make(pieces, wobble, int(seed)))


def dash(item: Geometry, *intervals: LengthLike, offset: LengthLike = 0.0) -> PathData:
    """The outline of *item* cut into dashes: the on pieces as open paths, ready to stroke.

    Parameters
    ----------
    item : Element or PathData
        The outline.
    *intervals : float, str or Length
        Dash and gap lengths, alternating, as in ``stroke-dasharray`` (an odd count is repeated). None given
        means 6 and 4 CSS pixels.
    offset : float, str or Length, optional
        Distance into the pattern where the outline starts. Defaults to 0.

    Returns
    -------
    PathData
        The dashes.

    Raises
    ------
    ValueError
        If no interval is positive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dashes = svg.ops.dash(svg.line(0, 0, 30, 0), 10, 5)
    >>> [type(c).__name__ for c in dashes][:4]
    ['MoveTo', 'LineTo', 'MoveTo', 'LineTo']
    """
    if intervals:
        lengths = [effect_length(value, item) for value in intervals]
    else:
        lengths = [effect_length(None, item, value) for value in DASH_INTERVALS]
    if len(lengths) % 2:
        lengths *= 2
    if max(lengths) <= 0:
        raise ValueError("dashes need at least one positive length")
    return _apply(item, sk.DashPathEffect.Make(lengths, effect_length(offset, item)))


def stamp(item: Geometry, shape: Geometry, spacing: LengthLike | None = None, *, offset: LengthLike = 0.0,
          orient: StampOrient = "rotate") -> PathData:
    """Copies of *shape* placed every *spacing* along the outline of *item*.

    Parameters
    ----------
    item : Element or PathData
        The path to follow.
    shape : Element or PathData
        What to stamp, drawn around its own origin (the origin lands on the path).
    spacing : float, str or Length, optional
        Distance between copies. Defaults to None, 10 CSS pixels.
    offset : float, str or Length, optional
        Distance along the path of the first copy. Defaults to 0.
    orient : {"rotate", "translate", "morph"}, optional
        Turn each copy with the path, keep it upright, or bend it along the path. Defaults to "rotate".

    Returns
    -------
    PathData
        The copies, as one path to fill.

    Raises
    ------
    ValueError
        If *spacing* is not positive or *orient* is unknown.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dots = svg.ops.stamp(svg.line(0, 0, 100, 0), svg.circle(0, 0, 2), 10)
    >>> sum(type(c).__name__ == "MoveTo" for c in dots)
    10
    """
    step = effect_length(spacing, item, STAMP_SPACING)
    if step <= 0:
        raise ValueError(f"spacing must be positive, got {step:g}")
    if orient not in STAMP_STYLES:
        raise ValueError(f"orient must be one of {', '.join(STAMP_STYLES)}, got {orient!r}")
    data, evenodd = geometry_data(shape)
    style = getattr(sk.Path1DPathEffect, STAMP_STYLES[orient])
    return _apply(item, sk.Path1DPathEffect.Make(filled_path(data, evenodd), step, effect_length(offset, item),
                                                   style))


def _width_at(widths: Callable[[float], float] | Sequence[float], t: float) -> float:
    if callable(widths):
        return float(widths(t))
    if len(widths) == 1:
        return widths[0]
    position = t * (len(widths) - 1)
    index = min(int(position), len(widths) - 2)
    return widths[index] + (widths[index + 1] - widths[index]) * (position - index)


def taper(item: Geometry, *widths: LengthLike | Callable[[float], float],
          samples: int = TAPER_SAMPLES) -> PathData:
    """The outline of a stroke along *item* whose width changes from start to end, as a shape to fill.

    Parameters
    ----------
    item : Element or PathData
        The center line.
    *widths : float, str, Length or callable
        Widths spread evenly along the line: ``1, 8, 1`` swells in the middle, ``6, 0`` thins to a point, one
        width gives an even stroke. A single function of the position ``0..1`` along the line gives the width
        in user units. None given means 1, 6 and 1 CSS pixels.
    samples : int, optional
        Points taken along each part of the line. Defaults to 64.

    Returns
    -------
    PathData
        The closed outline, one shape per part of the line.

    Raises
    ------
    ValueError
        If *samples* is below 2.

    Examples
    --------
    >>> import svgwriter as svg
    >>> brush = svg.ops.taper(svg.line(0, 0, 100, 0), 0, 10, 0)
    >>> box = brush.bbox
    >>> round(box.width), round(box.height)
    (100, 10)
    """
    if samples < 2:
        raise ValueError(f"samples must be at least 2, got {samples}")
    profile: Callable[[float], float] | list[float]
    if len(widths) == 1 and callable(widths[0]):
        profile = widths[0]
    elif widths:
        profile = [effect_length(value, item) for value in widths]  # type: ignore[arg-type]
    else:
        profile = [effect_length(None, item, value) for value in TAPER_WIDTHS]
    data, evenodd = geometry_data(item)
    measure = sk.PathMeasure(filled_path(data, evenodd), False)
    outline = sk.Path()
    while True:
        length = measure.getLength()
        if length > 0:
            left, right = [], []
            for step in range(samples):
                t = step / (samples - 1)
                found = measure.getPosTan(t * length)
                if not found:
                    continue
                position, tangent = found
                x, y, tx, ty = position.x(), position.y(), tangent.x(), tangent.y()
                half = _width_at(profile, t) / 2
                left.append((x - ty * half, y + tx * half))
                right.append((x + ty * half, y - tx * half))
            ring = left + right[::-1]
            if len(ring) >= 3:
                outline.moveTo(*ring[0])
                for point in ring[1:]:
                    outline.lineTo(*point)
                outline.close()
        if not measure.nextContour():
            break
    return from_skia(outline)


PATH_EFFECTS(roughen)
PATH_EFFECTS(dash)
PATH_EFFECTS(stamp, fills=True, sample=STAMP_SAMPLE)
PATH_EFFECTS(taper, fills=True)


from .._internal._namespace import public_dir as _public_dir  # noqa: E402
from . import smooth as _smooth  # noqa: E402,F401

__dir__ = _public_dir(globals())
