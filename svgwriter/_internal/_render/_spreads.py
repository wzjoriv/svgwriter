"""
Reflecting and repeating gradients unrolled into padded ones over the area they paint, so every period is plain stops.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from .._constants import NONE, OBJECT_BOUNDING_BOX, PAINT_PROPERTIES, PERCENT, SPREAD_PERIODS_MAX
from .._tree import resolve

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["padded_spreads"]

_SPREADS = ("reflect", "repeat")


def _number(gradient: Element, name: str, default: float, extent: float) -> float:
    from ...model.units.lengths import Length, Unit

    raw = gradient.get(name)
    if raw is None:
        return default
    length = Length.from_string(raw)
    if length.unit is Unit.PERCENT:
        return length.value / PERCENT * extent
    return length.to_user_units()


def _corners(element: Element, gradient: Element) -> list[tuple[float, float]] | None:
    """The corners of the area *element* paints (stroke included), in *gradient*'s coordinates."""
    from ...model.attributes.cascade import computed
    from ...model.transform.matrix import Matrix

    try:
        box = getattr(element, "local_bbox", None)
    except (TypeError, ValueError):
        return None
    if box is None:
        return None
    margin = 0.0
    if str(computed(element, "stroke", NONE, [])) != NONE:
        width = float(str(computed(element, "stroke-width", 1, [])).removesuffix("px") or 1)
        margin = width * max(float(str(computed(element, "stroke-miterlimit", 4, []))), 1.0)
    to_gradient = getattr(gradient, "matrix", None) or Matrix()
    if str(gradient.get("gradientUnits", OBJECT_BOUNDING_BOX)) == OBJECT_BOUNDING_BOX:
        if not box.width or not box.height:
            return None
        to_gradient = Matrix(box.width, 0, 0, box.height, box.x, box.y) @ to_gradient
    inverse = to_gradient.inverse()
    xs, ys = (box.x - margin, box.x + box.width + margin), (box.y - margin, box.y + box.height + margin)
    return [tuple(inverse @ (x, y)) for x in xs for y in ys]  # type: ignore[misc]


def _geometry(gradient: Element) -> dict[str, float]:
    from ._layers import viewport_extent

    bounding = str(gradient.get("gradientUnits", OBJECT_BOUNDING_BOX)) == OBJECT_BOUNDING_BOX
    width, height = (1.0, 1.0) if bounding else viewport_extent(gradient)
    diagonal = math.hypot(width, height) / math.sqrt(2)
    if gradient.tag == "linearGradient":
        return {"x1": _number(gradient, "x1", 0.0, width), "y1": _number(gradient, "y1", 0.0, height),
                "x2": _number(gradient, "x2", width, width), "y2": _number(gradient, "y2", 0.0, height)}
    cx, cy = _number(gradient, "cx", width / 2, width), _number(gradient, "cy", height / 2, height)
    return {"cx": cx, "cy": cy, "r": _number(gradient, "r", diagonal / 2, diagonal),
            "fx": _number(gradient, "fx", cx, width), "fy": _number(gradient, "fy", cy, height),
            "fr": _number(gradient, "fr", 0.0, diagonal)}


def _range(geometry: dict[str, float], corners: list[tuple[float, float]]) -> tuple[float, float] | None:
    """The lowest and highest gradient position over *corners*, or None when it has no bound."""
    if "x1" in geometry:
        dx, dy = geometry["x2"] - geometry["x1"], geometry["y2"] - geometry["y1"]
        length = dx * dx + dy * dy
        if not length:
            return None
        ts = [((x - geometry["x1"]) * dx + (y - geometry["y1"]) * dy) / length for x, y in corners]
        return min(ts), max(ts)
    if geometry["fr"]:
        return None
    reach = geometry["r"] - math.hypot(geometry["cx"] - geometry["fx"], geometry["cy"] - geometry["fy"])
    if reach <= 0:
        return None
    return 0.0, max(math.hypot(x - geometry["fx"], y - geometry["fy"]) for x, y in corners) / reach


def _offset(stop: Element) -> float:
    text = str(stop.get("offset", 0)).strip()
    value = float(text[:-1]) / PERCENT if text.endswith("%") else float(text)
    return min(max(value, 0.0), 1.0)


def _unroll(gradient: Element, geometry: dict[str, float], low: int, high: int) -> None:
    stops = [child for child in gradient if not isinstance(child, str) and child.tag == "stop"]
    offsets, previous = [], 0.0
    for stop in stops:
        previous = max(previous, _offset(stop))
        offsets.append(previous)
    period = [(0.0, stops[0]), *zip(offsets, stops, strict=True), (1.0, stops[-1])]
    reflect = str(gradient.get("spreadMethod")) == "reflect"
    for stop in stops:
        gradient.remove(stop)
    for index in range(low, high):
        flipped = reflect and index % 2 != 0
        for offset, stop in reversed(period) if flipped else period:
            copy = stop.clone()
            copy.attributes.pop("id", None)
            copy.attributes["offset"] = (index - low + (1.0 - offset if flipped else offset)) / (high - low)
            gradient.add(copy)
    if "x1" in geometry:
        dx, dy = geometry["x2"] - geometry["x1"], geometry["y2"] - geometry["y1"]
        gradient.attributes.update(x1=geometry["x1"] + low * dx, y1=geometry["y1"] + low * dy,
                                   x2=geometry["x1"] + high * dx, y2=geometry["y1"] + high * dy)
    else:
        fx, fy = geometry["fx"], geometry["fy"]
        gradient.attributes.update(cx=fx + high * (geometry["cx"] - fx), cy=fy + high * (geometry["cy"] - fy),
                                   r=high * geometry["r"], fx=fx, fy=fy)
    gradient.attributes.pop("spreadMethod", None)


def padded_spreads(root: Element) -> None:
    """Unroll every reflecting or repeating gradient into a padded one, in place.

    The gradient vector (or circle) grows by whole periods until it covers every shape the
    gradient paints, strokes included, and each period gets the stops again, mirrored for
    ``reflect``, with hard edges between periods for ``repeat``. The drawing is unchanged; a
    renderer that converts gradient stops (to printing ink, say) then sees only stops. Gradients
    without a bounded area, with a focal radius, or needing more than a few thousand periods are
    left as they are.

    Parameters
    ----------
    root : Element
        A render copy whose servers are self-contained (see ``resolve_servers``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._spreads import padded_spreads
    >>> doc = svg.Document.from_string(
    ...     '<svg xmlns="http://www.w3.org/2000/svg"><linearGradient id="g" x2=".5" spreadMethod="repeat">'
    ...     '<stop offset="0" stop-color="red"/><stop offset="1" stop-color="blue"/></linearGradient>'
    ...     '<rect width="10" height="10" fill="url(#g)"/></svg>')
    >>> padded_spreads(doc.root)
    >>> gradient = doc.get_element_by_id("g")
    >>> gradient.get("x2"), gradient.get("spreadMethod"), len(list(gradient.iter("stop")))
    (1.0, None, 8)
    """
    ranges: dict[int, tuple[Element, float, float] | None] = {}
    for element in list(root.iter()):
        for name in PAINT_PROPERTIES:
            gradient = resolve(element, element.attributes.get(name), paint=True)
            if gradient is None or gradient.tag not in ("linearGradient", "radialGradient") \
                    or str(gradient.get("spreadMethod")) not in _SPREADS or ranges.get(id(gradient), ()) is None:
                continue
            corners = _corners(element, gradient)
            span = _range(_geometry(gradient), corners) if corners is not None else None
            if span is None:
                ranges[id(gradient)] = None
                continue
            known = ranges.get(id(gradient))
            low, high = (min(span[0], known[1]), max(span[1], known[2])) if known else span
            ranges[id(gradient)] = (gradient, low, high)
    for entry in ranges.values():
        if entry is None:
            continue
        gradient, low, high = entry
        first, last = math.floor(low), max(math.ceil(high), 1)
        if not any(not isinstance(c, str) and c.tag == "stop" for c in gradient) or last - first > SPREAD_PERIODS_MAX:
            continue
        _unroll(gradient, _geometry(gradient), min(first, 0), last)
