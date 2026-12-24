"""
The visual box: the geometric box grown by the stroke, markers and filter effects that paint outside it.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ._boxes import measured_box
from ._constants import MARKABLE

if TYPE_CHECKING:
    from ..model.elements.core import Element
    from ..model.pathdata.data import BBox

__all__ = ["CONTAINER_TAGS", "clipped_box", "filter_box", "painted_box"]

CONTAINER_TAGS = frozenset({"g", "a", "switch"})
"""Tags whose painted area is the union of their children's visual boxes."""

Reach = tuple[float, float, float, float]
"""How far a filter result reaches past the source box: left, top, right, bottom."""

NONE: Reach = (0.0, 0.0, 0.0, 0.0)
ALL: Reach = (math.inf, math.inf, math.inf, math.inf)
REGION_DEFAULTS = {"x": -0.1, "y": -0.1, "width": 1.2, "height": 1.2}
"""``<filter>`` region defaults in bounding-box fractions."""
BLUR_REACH = 2.0
"""Standard deviations past which a Gaussian blur is too faint to see (about 2% of its strength)."""
UNBOUNDED_INPUTS = frozenset({"BackgroundImage", "BackgroundAlpha", "FillPaint", "StrokePaint"})
UNBOUNDED_TAGS = frozenset({"feFlood", "feTurbulence", "feImage", "feTile", "feDiffuseLighting",
                            "feSpecularLighting"})
DEFAULT_STROKE_WIDTH = 1.0
"""``stroke-width`` when none is set."""
MARKER_PROPERTIES = ("marker-start", "marker-mid", "marker-end")
DEFAULT_MARKER_SIZE = 3.0


def _text(value: Any) -> str:
    return str(value.svg_value() if hasattr(value, "svg_value") else value).strip()


def _length(value: Any, default: float) -> float:

    from ..model.units.lengths import Length

    if value is None:
        return default
    try:
        return Length.from_string(_text(value)).to_user_units()
    except (TypeError, ValueError):
        return default


def _numbers(value: Any, default: float) -> tuple[float, float]:
    """One or two numbers (``stdDeviation``, ``radius``) as an x, y pair."""
    if value is None:
        return default, default
    if isinstance(value, (int, float)):
        return float(value), float(value)
    if isinstance(value, (tuple, list)):
        parts = [float(part) for part in value]
    else:
        try:
            parts = [float(part) for part in _text(value).replace(",", " ").split()]
        except ValueError:
            return default, default
    if not parts:
        return default, default
    return parts[0], parts[1] if len(parts) > 1 else parts[0]


def _grow(box: BBox, left: float, top: float, right: float, bottom: float) -> BBox:
    return type(box)(box.x - left, box.y - top, max(box.width + left + right, 0.0), max(box.height + top + bottom, 0.0))


def _stroke(element: Element) -> float:
    """Half the stroke width in local units, 0 without a stroke."""
    stroke = element.computed("stroke")
    if stroke is None or _text(stroke) == "none":
        return 0.0
    return abs(_length(element.computed("stroke-width", DEFAULT_STROKE_WIDTH), DEFAULT_STROKE_WIDTH)) / 2


def _markers(element: Element) -> float:
    """The largest marker size around a vertex in local units, 0 without markers."""
    from ._tree import resolve

    reach = 0.0
    if element.tag not in MARKABLE:
        return reach
    for name in MARKER_PROPERTIES:
        marker = resolve(element, element.computed(name))
        if marker is None or marker.tag != "marker":
            continue
        size = max(_length(marker.get("markerWidth"), DEFAULT_MARKER_SIZE),
                   _length(marker.get("markerHeight"), DEFAULT_MARKER_SIZE))
        if _text(marker.get("markerUnits", "strokeWidth")) != "userSpaceOnUse":
            size *= abs(_length(element.computed("stroke-width", DEFAULT_STROKE_WIDTH), DEFAULT_STROKE_WIDTH))
        reach = max(reach, size)
    return reach


def painted_box(element: Element, box: BBox) -> BBox:
    """*box*, the local geometric box of a shape, grown by half its stroke and its markers.

    Parameters
    ----------
    element : Element
        The shape, whose computed ``stroke``, ``stroke-width`` and markers count.
    box : BBox
        Its geometric box in local coordinates.

    Returns
    -------
    BBox
        The box the stroke and markers paint, in local coordinates.

    Notes
    -----
    Markers count by their full size on every side of the box, which is a safe upper bound. A ``<line>`` with
    butt caps (the default) paints its stroke across the line only, so its ends do not grow.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._visual import painted_box
    >>> r = svg.rect(0, 0, 10, 10, stroke="black", stroke_width=2)
    >>> painted_box(r, r.local_bbox)
    BBox(x=-1.0, y=-1.0, width=12.0, height=12.0)
    >>> rule = svg.line(0, 0, 100, 0, stroke="black", stroke_width=2)
    >>> painted_box(rule, rule.local_bbox)
    BBox(x=0.0, y=-1.0, width=100.0, height=2.0)
    """
    half, markers = _stroke(element), _markers(element)
    if element.tag == "line" and half > markers and _text(element.computed("stroke-linecap") or "butt") == "butt":
        length = math.hypot(box.width, box.height)
        if length:
            across, down = half * box.height / length, half * box.width / length
            grown = _grow(box, across, down, across, down)
            return _grow(grown, *(max(markers - side, 0.0) for side in (across, down, across, down)))
    reach = max(half, markers)
    return _grow(box, reach, reach, reach, reach) if reach else box


def _combine(first: Reach, second: Reach, pick: Any) -> Reach:
    return tuple(pick(a, b) for a, b in zip(first, second, strict=True))  # type: ignore[return-value]


def _shift(reach: Reach, dx: float, dy: float) -> Reach:
    return (reach[0] - dx, reach[1] - dy, reach[2] + dx, reach[3] + dy)


def _spread(reach: Reach, ax: float, ay: float) -> Reach:
    return (reach[0] + ax, reach[1] + ay, reach[2] + ax, reach[3] + ay)


def _primitive_reach(primitive: Element, source: Reach, inputs: list[Reach], units: tuple[float, float]) -> Reach:
    """The reach of one primitive's result from the reach of its inputs."""
    tag = primitive.tag
    first = inputs[0] if inputs else source
    second = inputs[1] if len(inputs) > 1 else source
    sx, sy = units
    if tag in UNBOUNDED_TAGS:
        return ALL
    if tag == "feOffset":
        return _shift(first, _length(primitive.get("dx"), 0.0) * sx, _length(primitive.get("dy"), 0.0) * sy)
    if tag == "feGaussianBlur":
        dx, dy = _numbers(primitive.get("stdDeviation"), 0.0)
        return _spread(first, BLUR_REACH * abs(dx) * sx, BLUR_REACH * abs(dy) * sy)
    if tag == "feDropShadow":
        dx, dy = _numbers(primitive.get("stdDeviation"), 2.0)
        shadow = _shift(_spread(first, BLUR_REACH * abs(dx) * sx, BLUR_REACH * abs(dy) * sy),
                        _length(primitive.get("dx"), 2.0) * sx, _length(primitive.get("dy"), 2.0) * sy)
        return _combine(first, shadow, max)
    if tag == "feMorphology":
        if _text(primitive.get("operator", "erode")) != "dilate":
            return first
        rx, ry = _numbers(primitive.get("radius"), 0.0)
        return _spread(first, abs(rx) * sx, abs(ry) * sy)
    if tag == "feDisplacementMap":
        half = abs(_length(primitive.get("scale"), 0.0)) / 2
        return _spread(first, half * sx, half * sy)
    if tag == "feConvolveMatrix":
        ox, oy = _numbers(primitive.get("order"), 3.0)
        return _spread(first, ox, oy)
    if tag == "feComposite":
        operator = _text(primitive.get("operator", "over"))
        if operator == "in":
            return _combine(first, second, min)
        if operator == "out":
            return first
        if operator == "atop":
            return second
        if operator == "arithmetic" and _length(primitive.get("k4"), 0.0):
            return ALL
        return _combine(first, second, max)
    if tag in ("feBlend", "feMerge"):
        result = inputs[0] if inputs else source
        for reach in inputs[1:] if tag == "feMerge" else [second]:
            result = _combine(result, reach, max)
        return result
    return first


def _filter_reach(filter_: Element, units: tuple[float, float]) -> Reach:
    """How far the filter's result reaches past the box of what it filters."""
    results: dict[str, Reach] = {}
    previous = NONE

    def look_up(name: Any) -> Reach:
        if name is None:
            return previous
        text = _text(name)
        if text in ("SourceGraphic", "SourceAlpha"):
            return NONE
        if text in UNBOUNDED_INPUTS:
            return ALL
        return results.get(text, previous)

    primitives = [child for child in filter_.children if not isinstance(child, str) and child.tag.startswith("fe")]
    for primitive in primitives:
        if primitive.tag == "feMerge":
            inputs = [look_up(node.get("in")) for node in primitive.children
                      if not isinstance(node, str) and node.tag == "feMergeNode"]
        else:
            inputs = [look_up(primitive.get("in")), look_up(primitive.get("in2"))]
            if primitive.get("in2") is None:
                inputs = inputs[:1]
        previous = _primitive_reach(primitive, previous, inputs, units)
        name = primitive.get("result")
        if name is not None:
            results[_text(name)] = previous
    return previous


def _region(filter_: Element, geometry: BBox) -> BBox | None:
    """The filter region in local coordinates, or None when it cannot be known (viewport percentages)."""
    user_space = _text(filter_.get("filterUnits", "objectBoundingBox")) == "userSpaceOnUse"
    values: dict[str, float] = {}
    for name, default in REGION_DEFAULTS.items():
        raw = filter_.get(name)
        if raw is None:
            if user_space:
                return None
            values[name] = default
            continue
        text = _text(raw)
        if text.endswith("%"):
            if user_space:
                return None
            values[name] = float(text[:-1]) / 100
        elif user_space:
            values[name] = _length(text, 0.0)
        else:
            values[name] = _length(text, default)
    if user_space:
        return type(geometry)(values["x"], values["y"], values["width"], values["height"])
    return type(geometry)(geometry.x + values["x"] * geometry.width, geometry.y + values["y"] * geometry.height,
                values["width"] * geometry.width, values["height"] * geometry.height)


def filter_box(element: Element, geometry: BBox | None, painted: BBox | None) -> BBox | None:
    """*painted* as *element*'s filter draws it: grown by the effects and clipped to the filter region.

    Parameters
    ----------
    element : Element
        The filtered element; without a filter *painted* is returned unchanged.
    geometry : BBox or None
        Its geometric box in local coordinates, the base of an ``objectBoundingBox`` region.
    painted : BBox or None
        What it paints before filtering (stroke and children included), in local coordinates.

    Returns
    -------
    BBox or None
        The box in local coordinates.

    Notes
    -----
    Offsets, blurs (two standard deviations), dilation, displacement and drop shadows grow the
    box; floods, turbulence, images, tiles and lighting fill the whole filter region. The region
    is the filter's ``x``, ``y``, ``width`` and ``height`` (``-10%``, ``-10%``, ``120%``, ``120%``
    of the bounding box unless set).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._visual import filter_box
    >>> r = svg.rect(0, 0, 10, 10)
    >>> r.filter = svg.filters.blur(1)
    >>> filter_box(r, r.local_bbox, r.local_bbox)
    BBox(x=-2.0, y=-2.0, width=14.0, height=14.0)
    """
    from ._tree import resolve

    if painted is None:
        return None
    value = element.get("filter")
    if value is None:
        value = element.computed("filter")
    if value is None or _text(value) == "none":
        return painted
    filter_ = resolve(element, value)
    if filter_ is None or filter_.tag != "filter":
        return painted
    base = geometry if geometry is not None else painted
    bounding = _text(filter_.get("primitiveUnits", "userSpaceOnUse")) == "objectBoundingBox"
    reach = _filter_reach(filter_, (base.width, base.height) if bounding else (1.0, 1.0))
    region = _region(filter_, base)
    if region is None and math.inf in reach:
        return painted
    grown = _grow(painted, *(min(side, 1e300) for side in reach))
    if region is None:
        return grown
    left, top = max(grown.x, region.x), max(grown.y, region.y)
    right = min(grown.x + grown.width, region.x + region.width)
    bottom = min(grown.y + grown.height, region.y + region.height)
    return type(painted)(left, top, max(right - left, 0.0), max(bottom - top, 0.0))


def clipped_box(element: Element, box: BBox | None) -> BBox | None:
    """*box* (in *element*'s local coordinates) cut to the box of the element's ``clip-path``.

    Parameters
    ----------
    element : Element
        The element; without a clip path that can be found *box* is returned unchanged.
    box : BBox or None
        What it covers before clipping, in local coordinates.

    Returns
    -------
    BBox or None
        The part of *box* inside the clip region's box; an empty box where they do not meet.

    Notes
    -----
    The clip region counts by its box, so a round clip keeps the square around it. ``objectBoundingBox``
    units measure against the element's own local box.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._visual import clipped_box
    >>> art = svg.rect(0, 0, 100, 100).clip(svg.rect(10, 20, 30, 40))
    >>> clipped_box(art, art.local_bbox)
    BBox(x=10.0, y=20.0, width=30.0, height=40.0)
    """
    from ._tree import resolve

    if box is None or "clip-path" not in element.attributes:
        return box
    region = resolve(element, element.attributes["clip-path"])
    if region is None or region.tag != "clipPath":
        return box
    clip = measured_box(region.bbox)  # type: ignore[attr-defined]
    if clip is None:
        return type(box)(box.x, box.y, 0.0, 0.0)
    if str(region.get("clipPathUnits", "userSpaceOnUse")) == "objectBoundingBox":
        own = measured_box(element.local_bbox)  # type: ignore[attr-defined]
        if own is None:
            return box
        clip = type(box)(own.x + clip.x * own.width, own.y + clip.y * own.height, clip.width * own.width,
                         clip.height * own.height)
    left, top = max(box.x, clip.x), max(box.y, clip.y)
    right, bottom = min(box.x + box.width, clip.x + clip.width), min(box.y + box.height, clip.y + clip.height)
    return type(box)(left, top, max(right - left, 0.0), max(bottom - top, 0.0))
