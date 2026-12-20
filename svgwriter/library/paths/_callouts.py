"""
Callout outlines: the presets of :func:`svgwriter.paths.callout` (and the bubble of ``svg.Callout``), in
``svg.registry.callout``.

An outline is a function ``outline(box, tail, radius)`` returning a path (or any element with an outline,
or path data): *box* is the content box plus padding (a :class:`BBox` from the origin), *tail* the tip's
point and *radius* the callout's corner radius. Packages add more through the ``svgwriter.callout``
entry-point group.
"""

from __future__ import annotations

import inspect
import math
from collections.abc import Callable
from typing import Any, Final

from ..._internal._constants import SHOUT_SPIKES
from ..._internal._registry import Registry
from ...model.elements.shapes import Path
from ...model.pathdata.data import BBox
from ._constants import (
    CALLOUT_TAIL_RATIO,
    CLOUD_BUMP,
    ROUND_RADIUS,
    SAME_POINT,
    THOUGHT_CLEARANCE,
    THOUGHT_DOTS,
)
from ._rounded import rounded_outline

__all__ = ["OUTLINES", "Outline", "outline_data"]

Outline = Callable[..., Any]
"""A callout outline: ``(box, tail, radius)`` to a path, an element with an outline, or path data."""


def _load() -> None:
    for name, outline in (("speech", speech), ("rect", rect), ("round", round_), ("thought", thought),
                          ("shout", shout)):
        OUTLINES.register(outline, name=name)


OUTLINES: Final[Registry[Outline]] = Registry("callout", _load)
"""The callout outlines by name (``svg.registry.callout``)."""


def speech(box: BBox, tail: tuple[float, float], radius: float) -> Path:
    """A rounded box with a pointed tail (the default).

    Examples
    --------
    >>> from svgwriter.model.pathdata.data import BBox
    >>> from svgwriter.library.paths._callouts import *
    >>> speech(BBox(0, 0, 60, 30), (10, 45), 8).bbox.height
    45.0
    """
    x, y, width, height = box.x, box.y, box.width, box.height
    tx, ty = tail
    radius = min(radius, width / 2, height / 2)
    reach = {"top": y - ty, "bottom": ty - (y + height), "left": x - tx, "right": tx - (x + width)}
    side = max(reach, key=lambda name: reach[name])
    base = min(width, height) * CALLOUT_TAIL_RATIO
    corners = [(x, y), (x + width, y), (x + width, y + height), (x, y + height)]
    if side in ("top", "bottom"):
        span = min(base, width - 2 * radius)
        mid = min(max(tx, x + radius + span / 2), x + width - radius - span / 2)
        edge = y if side == "top" else y + height
        wings = [(mid - span / 2, edge), (tx, ty), (mid + span / 2, edge)]
        wings = wings if side == "top" else wings[::-1]
    else:
        span = min(base, height - 2 * radius)
        mid = min(max(ty, y + radius + span / 2), y + height - radius - span / 2)
        edge = x + width if side == "right" else x
        wings = [(edge, mid - span / 2), (tx, ty), (edge, mid + span / 2)]
        wings = wings if side == "right" else wings[::-1]
    slot = {"top": 1, "right": 2, "bottom": 3, "left": 4}[side]
    points = [*corners[:slot], *wings, *corners[slot:]]
    radii = [radius] * slot + [0] * len(wings) + [radius] * (len(corners) - slot)
    kept = [index for index, point in enumerate(points)
            if math.dist(point, points[index - 1]) > SAME_POINT]
    return rounded_outline([points[i] for i in kept], [radii[i] for i in kept])


def rect(box: BBox, tail: tuple[float, float], radius: float) -> Path:
    """A square-cornered box with a pointed tail.

    Examples
    --------
    >>> from svgwriter.model.pathdata.data import BBox
    >>> from svgwriter.library.paths._callouts import *
    >>> "A" in str(rect(BBox(0, 0, 60, 30), (10, 45), 8).d)
    False
    """
    return speech(box, tail, 0.0)


def round_(box: BBox, tail: tuple[float, float], radius: float) -> Path:
    """A pill: a box with round ends (leaving the tail room to leave a side), and a pointed tail.

    Examples
    --------
    >>> from svgwriter.model.pathdata.data import BBox
    >>> from svgwriter.library.paths._callouts import *
    >>> round_(BBox(0, 0, 80, 30), (10, 45), 8).bbox.width
    80.0
    """
    return speech(box, tail, min(box.width, box.height) * ROUND_RADIUS)


def _perimeter(box: BBox, step: float) -> list[tuple[float, float]]:
    """Points around *box* clockwise from its top-left corner, about *step* apart, corners included."""
    corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x + box.width, box.y + box.height),
               (box.x, box.y + box.height)]
    points: list[tuple[float, float]] = []
    for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1], strict=True):
        count = max(1, round(math.hypot(bx - ax, by - ay) / step))
        points.extend((ax + (bx - ax) * i / count, ay + (by - ay) * i / count) for i in range(count))
    return points


def _circle(cx: float, cy: float, r: float) -> str:
    return f"M{cx + r:g} {cy:g} A{r:g} {r:g} 0 1 0 {cx - r:g} {cy:g} A{r:g} {r:g} 0 1 0 {cx + r:g} {cy:g} Z"


def thought(box: BBox, tail: tuple[float, float], radius: float) -> Path:
    """A cloud around the box, and a trail of shrinking circles out to the tail point.

    Examples
    --------
    >>> from svgwriter.model.pathdata.data import BBox
    >>> from svgwriter.library.paths._callouts import *
    >>> cloud = thought(BBox(0, 0, 80, 40), (-20, 70), 8)
    >>> str(cloud.d).count("Z")
    4
    """
    points = _perimeter(box, CLOUD_BUMP)
    first = points[0]
    parts = [f"M{first[0]:g} {first[1]:g}"]
    for start, end in zip(points, points[1:] + points[:1], strict=True):
        bump = math.hypot(end[0] - start[0], end[1] - start[1]) * 0.6
        parts.append(f"A{bump:g} {bump:g} 0 0 1 {end[0]:g} {end[1]:g}")
    parts.append("Z")
    chord = max(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:] + points[:1], strict=True))
    bulge = chord * (0.6 - math.sqrt(0.6 ** 2 - 0.25))
    cx, cy = box.x + box.width / 2, box.y + box.height / 2
    half_w, half_h = box.width / 2 + bulge, box.height / 2 + bulge
    dx, dy = tail[0] - cx, tail[1] - cy
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length

    def clear(along: float, radius: float) -> bool:
        gap_x = max(abs(ux * along) - half_w, 0.0)
        gap_y = max(abs(uy * along) - half_h, 0.0)
        return math.hypot(gap_x, gap_y) >= radius + CLOUD_BUMP * THOUGHT_CLEARANCE

    radius = CLOUD_BUMP * THOUGHT_DOTS[0]
    low, high = 0.0, max(half_w, half_h) * 2 + radius * 4
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (low, middle) if clear(middle, radius) else (middle, high)
    start = high
    end = max(length, start)
    for index, fraction in enumerate(THOUGHT_DOTS):
        along = start + (end - start) * index / max(len(THOUGHT_DOTS) - 1, 1)
        parts.append(_circle(cx + ux * along, cy + uy * along, CLOUD_BUMP * fraction))
    return Path(" ".join(parts))


def shout(box: BBox, tail: tuple[float, float], radius: float) -> Path:
    """A jagged burst around the box, its spike nearest the tail point reaching out to it.

    Examples
    --------
    >>> from svgwriter.model.pathdata.data import BBox
    >>> from svgwriter.library.paths._callouts import *
    >>> burst = shout(BBox(0, 0, 80, 40), (120, 20), 8)
    >>> round(burst.bbox.x + burst.bbox.width)
    120
    """
    cx, cy = box.x + box.width / 2, box.y + box.height / 2
    rx, ry = box.width / math.sqrt(2), box.height / math.sqrt(2)
    toward = math.atan2((tail[1] - cy) / (ry or 1), (tail[0] - cx) / (rx or 1))
    count = SHOUT_SPIKES
    nearest = round(toward / (2 * math.pi / count)) % count
    points = []
    for index in range(count * 2):
        angle = index * math.pi / count
        if index % 2 == 0 and index // 2 == nearest:
            points.append(tail)
            continue
        scale = 1.0 if index % 2 else 1.2
        points.append((cx + rx * scale * math.cos(angle), cy + ry * scale * math.sin(angle)))
    return Path("M" + " L".join(f"{x:g} {y:g}" for x, y in points) + " Z")


def outline_data(shape: str | Outline, box: BBox, tail: tuple[float, float], radius: float) -> str:
    """The path data of the *shape* outline (a preset name or an outline function) for *box* and *tail*.

    Raises
    ------
    TypeError
        When the outline returns something without an outline.

    Examples
    --------
    >>> from svgwriter.model.pathdata.data import BBox
    >>> from svgwriter.library.paths._callouts import *
    >>> outline_data("rect", BBox(0, 0, 10, 10), (5, 20), 2).startswith("M")
    True
    """
    function = OUTLINES.get(shape) if isinstance(shape, str) else shape
    try:
        takes_radius = len(inspect.signature(function).parameters) >= 3
    except (TypeError, ValueError):
        takes_radius = True
    made = function(box, tail, radius) if takes_radius else function(box, tail)
    if isinstance(made, str):
        return made
    d = getattr(made, "attributes", {}).get("d") if isinstance(made, Path) else None
    if d is None:
        outline = getattr(made, "local_outline", None)
        if outline is None:
            raise TypeError(f"a callout outline returned {type(made).__name__}, not a path, shape or path data")
        d = outline() if callable(outline) else outline
    return str(d)
