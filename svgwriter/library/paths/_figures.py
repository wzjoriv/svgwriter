"""
Figure presets: cloud and seal around a center; ribbon and the flowchart boxes page (document), cylinder, decision and
parallelogram in a box (loaded on the first lookup).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, overload

from ..._internal._pathbuilder import PathBuilder
from ...model.elements.shapes import Path, Polygon
from ..registry import shape
from ._constants import (
    BOX_SAMPLE,
    CLOUD_BUMPS,
    CLOUD_HEIGHT,
    CYLINDER_CAP,
    PAGE_WAVE,
    PARALLELOGRAM_SLANT,
    RIBBON_NOTCH,
    SEAL_BUMPS,
    SEAL_DEPTH,
)

if TYPE_CHECKING:
    from ...types import NumbersLike, PointLike

__all__ = ["cloud", "cylinder", "decision", "page", "parallelogram", "ribbon", "seal"]


def _point(x: float, y: float) -> tuple[float, float]:
    return round(x, 6) + 0.0, round(y, 6) + 0.0


@overload
def cloud(cx: float, cy: float, size: float, *, bumps: int = ..., **kwargs: Any) -> Path: ...
@overload
def cloud(center: PointLike, size: float, *, bumps: int = ..., **kwargs: Any) -> Path: ...
@overload
def cloud(size: float, *, bumps: int = ..., **kwargs: Any) -> Path: ...
@overload
def cloud(cx: NumbersLike, cy: NumbersLike, size: NumbersLike, *, bumps: NumbersLike = ..., **kwargs: Any) -> Path: ...
@overload
def cloud(size: NumbersLike, *, bumps: NumbersLike = ..., **kwargs: Any) -> Path: ...
@shape(centered=("size",))
def cloud(cx: float, cy: float, size: float, *, bumps: int = CLOUD_BUMPS, **kwargs: Any) -> Path:
    """Build a cartoon cloud: round puffs along the top over a gently curved base.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center of the bounding box; leave it out for the origin.
    size : float
        Width of the cloud; it is about 60% as tall.
    bumps : int, optional
        Puffs along the top, at least 2. Defaults to 5.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Path`.

    Returns
    -------
    Path
        The closed cloud.

    Raises
    ------
    ValueError
        If *bumps* is below 2.

    See Also
    --------
    callout : A box with a tail, ``shape="thought"`` for a thought cloud.

    Examples
    --------
    >>> import svgwriter as svg
    >>> cloud = svg.paths.cloud(50, 50, 80)
    >>> box = cloud.bbox
    >>> round(box.width), round(box.height)
    (80, 48)
    """
    if bumps < 2:
        raise ValueError(f"a cloud has at least 2 bumps, got {bumps}")
    count = int(bumps)
    rx, ry = size / 2, size * CLOUD_HEIGHT / 2
    base = cy + ry
    corners = [(cx - rx + ry * 0.7, base)]
    for index in range(1, count):
        angle = math.pi + math.pi * index / count
        corners.append((cx + (rx - ry * 0.35) * math.cos(angle), cy + ry * 0.2 + ry * 0.55 * math.sin(angle)))
    corners.append((cx + rx - ry * 0.7, base))
    builder = PathBuilder().move_to(*_point(*corners[0]))
    left = corners[0]
    for right in corners[1:]:
        chord = math.dist(left, right)
        builder.arc_to(chord * 0.55, chord * 0.55, 0, True, True, *_point(*right))
        left = right
    chord = math.dist(corners[-1], corners[0])
    builder.arc_to(chord * 1.6, chord * 1.6, 0, False, True, *_point(*corners[0]))
    builder.close()
    path = Path(builder, **kwargs)
    return _fitted(path, cx, cy, size, size * CLOUD_HEIGHT)


def _fitted(path: Path, cx: float, cy: float, width: float, height: float) -> Path:
    """*path* moved and scaled so its box is *width* by *height* around ``(cx, cy)``."""
    from ...model.transform.matrix import Matrix

    data = path.d
    box = None if data is None else data.bbox
    if data is None or box is None or box.empty or box.width <= 0 or box.height <= 0:
        return path
    matrix = (Matrix.translate(cx, cy) @ Matrix.scale(width / box.width, height / box.height)
              @ Matrix.translate(-box.x - box.width / 2, -box.y - box.height / 2))
    path.d = data.transformed(matrix)
    return path


@overload
def seal(cx: float, cy: float, size: float, *, bumps: int = ..., **kwargs: Any) -> Path: ...
@overload
def seal(center: PointLike, size: float, *, bumps: int = ..., **kwargs: Any) -> Path: ...
@overload
def seal(size: float, *, bumps: int = ..., **kwargs: Any) -> Path: ...
@overload
def seal(cx: NumbersLike, cy: NumbersLike, size: NumbersLike, *, bumps: NumbersLike = ..., **kwargs: Any) -> Path: ...
@overload
def seal(size: NumbersLike, *, bumps: NumbersLike = ..., **kwargs: Any) -> Path: ...
@shape(centered=("size",))
def seal(cx: float, cy: float, size: float, *, bumps: int = SEAL_BUMPS, **kwargs: Any) -> Path:
    """Build a rosette seal: a disc with a scalloped rim, for badges, awards and stamps.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center; leave it out for the origin.
    size : float
        Diameter across the scallops.
    bumps : int, optional
        Scallops around the rim, at least 3. Defaults to 16.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Path`.

    Returns
    -------
    Path
        The closed seal.

    Raises
    ------
    ValueError
        If *bumps* is below 3.

    See Also
    --------
    star : Pointed rays instead of scallops.

    Examples
    --------
    >>> import svgwriter as svg
    >>> seal = svg.paths.seal(40)
    >>> box = seal.bbox
    >>> round(box.width, 1), round(box.center.x, 6)
    (40.0, 0.0)
    """
    if bumps < 3:
        raise ValueError(f"a seal has at least 3 bumps, got {bumps}")
    count = int(bumps)
    ring = size / 2 * (1 - SEAL_DEPTH)
    corners = [(cx + ring * math.cos(math.tau * k / count - math.pi / 2),
                cy + ring * math.sin(math.tau * k / count - math.pi / 2)) for k in range(count)]
    radius = math.dist(corners[0], corners[1]) / 2
    builder = PathBuilder().move_to(*_point(*corners[0]))
    for k in range(1, count + 1):
        builder.arc_to(radius, radius, 0, False, True, *_point(*corners[k % count]))
    builder.close()
    return _fitted(Path(builder, **kwargs), cx, cy, size, size)


@shape(role="box", sample=BOX_SAMPLE)
def ribbon(x: float, y: float, width: float, height: float, *, notch: float | None = None,
           **kwargs: Any) -> Polygon:
    """Build a banner ribbon: a band whose ends are cut with a V-shaped notch.

    Parameters
    ----------
    x, y : float
        Top-left corner.
    width, height : float
        Size.
    notch : float, optional
        How deep the notches cut into the ends. Defaults to None, 40% of the height.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Polygon`.

    Returns
    -------
    Polygon
        The ribbon.

    Examples
    --------
    >>> import svgwriter as svg
    >>> ribbon = svg.paths.ribbon(0, 0, 100, 20)
    >>> ribbon.points[:3].tolist()
    [[0.0, 0.0], [100.0, 0.0], [92.0, 10.0]]
    """
    cut = height * RIBBON_NOTCH if notch is None else notch
    middle, right, bottom = y + height / 2, x + width, y + height
    return Polygon([_point(x, y), _point(right, y), _point(right - cut, middle), _point(right, bottom), _point(x, bottom),
                    _point(x + cut, middle)], **kwargs)


@shape(role="box", sample=BOX_SAMPLE)
def page(x: float, y: float, width: float, height: float, *, wave: float | None = None, **kwargs: Any) -> Path:
    """Build the flowchart page (the document symbol): a box whose bottom edge is a wave, like a torn-off page.

    Parameters
    ----------
    x, y : float
        Top-left corner.
    width, height : float
        Size, the wave included.
    wave : float, optional
        Height of the wave's swing. Defaults to None, 10% of the height.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Path`.

    Returns
    -------
    Path
        The closed page shape.

    Examples
    --------
    >>> import svgwriter as svg
    >>> page = svg.paths.page(0, 0, 80, 50)
    >>> box = page.bbox
    >>> round(box.width), round(box.height)
    (80, 50)
    """
    swing = height * PAGE_WAVE if wave is None else wave
    right, edge = x + width, y + height - swing
    builder = (PathBuilder().move_to(x, y).line_to(right, y).line_to(right, edge)
               .curve_to(right - width / 4, edge - 2 * swing, x + width / 4, edge + 2 * swing, x, edge).close())
    return _fitted(Path(builder, **kwargs), x + width / 2, y + height / 2, width, height)


@shape(role="box", sample=BOX_SAMPLE)
def cylinder(x: float, y: float, width: float, height: float, *, cap: float | None = None, **kwargs: Any) -> Path:
    """Build the flowchart database: an upright cylinder with its top rim drawn.

    Parameters
    ----------
    x, y : float
        Top-left corner of the box around it.
    width, height : float
        Size, both ends included.
    cap : float, optional
        Height of the elliptical ends. Defaults to None, 30% of the height (at most half the width).
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Path`.

    Returns
    -------
    Path
        The body as a closed outline and the front of the top rim as an open curve, so a stroke shows the lid.

    Examples
    --------
    >>> import svgwriter as svg
    >>> cylinder = svg.paths.cylinder(0, 0, 60, 80)
    >>> cylinder.bbox
    BBox(x=0.0, y=0.0, width=60.0, height=80.0)
    """
    depth = min(height * CYLINDER_CAP, width / 2) if cap is None else cap
    rx, ry = width / 2, depth / 2
    right, top, bottom = x + width, y + ry, y + height - ry
    builder = (PathBuilder().move_to(x, top).arc_to(rx, ry, 0, False, True, right, top).line_to(right, bottom)
               .arc_to(rx, ry, 0, False, True, x, bottom).close()
               .move_to(right, top).arc_to(rx, ry, 0, False, True, x, top))
    return Path(builder, **kwargs)


@shape(role="box", sample=BOX_SAMPLE)
def decision(x: float, y: float, width: float, height: float, **kwargs: Any) -> Polygon:
    """Build the flowchart decision: a diamond touching the middle of each side of its box.

    Parameters
    ----------
    x, y : float
        Top-left corner of the box around it.
    width, height : float
        Size.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Polygon`.

    Returns
    -------
    Polygon
        The diamond.

    Examples
    --------
    >>> import svgwriter as svg
    >>> decision = svg.paths.decision(0, 0, 80, 40)
    >>> decision.points.tolist()
    [[40.0, 0.0], [80.0, 20.0], [40.0, 40.0], [0.0, 20.0]]
    """
    cx, cy = x + width / 2, y + height / 2
    return Polygon([_point(cx, y), _point(x + width, cy), _point(cx, y + height), _point(x, cy)], **kwargs)


@shape(role="box", sample=BOX_SAMPLE)
def parallelogram(x: float, y: float, width: float, height: float, *, slant: float | None = None,
                  **kwargs: Any) -> Polygon:
    """Build the flowchart input or output: a box leaning right, its top shifted by *slant*.

    Parameters
    ----------
    x, y : float
        Top-left corner of the box around it.
    width, height : float
        Size.
    slant : float, optional
        How far the top edge sits right of the bottom one; negative leans left. Defaults to None, 40% of the
        height.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Polygon`.

    Returns
    -------
    Polygon
        The parallelogram, inside its box.

    Examples
    --------
    >>> import svgwriter as svg
    >>> parallelogram = svg.paths.parallelogram(0, 0, 100, 20)
    >>> parallelogram.points.tolist()
    [[8.0, 0.0], [100.0, 0.0], [92.0, 20.0], [0.0, 20.0]]
    """
    lean = height * PARALLELOGRAM_SLANT if slant is None else slant
    shift = abs(lean)
    top_left, bottom_left = (x + shift, x) if lean >= 0 else (x, x + shift)
    return Polygon([_point(top_left, y), _point(top_left + width - shift, y),
                    _point(bottom_left + width - shift, y + height), _point(bottom_left, y + height)], **kwargs)
