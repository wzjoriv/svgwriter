"""
Fill and stroke paints resolved for flattened items: solid colors and gradient shadings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np

from .._boxes import measured_box
from .._constants import NONE, PERCENT
from .._numbers import clamp01
from .._tree import resolve

if TYPE_CHECKING:
    from ...model.color.color import Color
    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix

__all__ = ["Shading"]


def _paint(element: Element, name: str, default: str, rules: list) -> Color | None:
    from ...model.attributes.cascade import computed
    from ...model.color.color import Color, as_color

    value = computed(element, name, default, rules)
    svg_value = getattr(value, "svg_value", None)
    text = str(svg_value() if svg_value is not None else value).strip()
    if text == NONE:
        return None
    if text == "currentColor":
        text = str(computed(element, "color", "black", rules))
    if text.startswith("url("):
        server = resolve(element, value)
        stops = _stops(server, rules) if server is not None else []
        fallback = text.split(")", 1)[1].strip()
        if stops:
            return _mean_color(stops)
        return as_color(fallback) if fallback and fallback != NONE else None
    try:
        return as_color(value if isinstance(value, Color) else text)
    except (TypeError, ValueError):
        return None


def _stops(server: Element, rules: list) -> list[tuple[float, Color]]:
    """The ``(offset, color)`` stops of a gradient, offsets clamped to ``0..1``."""
    from ...model.attributes.cascade import computed
    from ...model.units.lengths import Length

    return [(min(max(float(Length.from_string(stop.get("offset", 0)).value) / (PERCENT if "%" in str(stop.get("offset", ""))
             else 1.0), 0.0), 1.0), _stop_color(computed(stop, "stop-color", "black", rules)))
            for stop in server.iter("stop")]


def _stop_opacities(server: Element, rules: list) -> tuple[float, ...]:
    """The ``stop-opacity`` of each stop of a gradient, clamped to ``0..1``."""
    from ...model.attributes.cascade import computed
    from ...model.units.lengths import Length

    def opacity(stop: Element) -> float:
        try:
            return clamp01(float(Length.from_string(computed(stop, "stop-opacity", 1.0, rules)).to_user_units()))
        except (TypeError, ValueError):
            return 1.0

    return tuple(opacity(stop) for stop in server.iter("stop"))


def _stop_color(value: object) -> Color:
    from ...model.color.color import Color, as_color

    return value if isinstance(value, Color) else as_color(str(value))


def _mean_color(stops: list[tuple[float, Color]]) -> Color:
    """The average color along a gradient's axis: the solid color that stands in for it."""
    from ...model.color.color import Color

    offsets = np.maximum.accumulate([0.0, *(offset for offset, _ in stops), 1.0])
    colors = np.array([stops[0][1].rgb, *(color.rgb for _, color in stops), stops[-1][1].rgb])
    return Color(*((colors[1:] + colors[:-1]) / 2 * np.diff(offsets)[:, None]).sum(axis=0))


@dataclass
class Shading:
    """A gradient fill in gradient space plus the matrix that maps it to the page.

    Attributes
    ----------
    kind : {"axial", "radial"}
        Linear or radial gradient.
    coords : tuple of float
        ``(x1, y1, x2, y2)`` for axial, ``(fx, fy, 0, cx, cy, r)`` for radial, in gradient space.
    stops : list of (float, Color)
        Offsets in ``0..1`` with their colors.
    matrix : Matrix
        Gradient space to page coordinates (bounding-box units, ``gradientTransform`` and the element's
        transforms included).
    opacities : tuple of float
        The ``stop-opacity`` of each stop, for formats that keep it or report it lost. Defaults to ().
    """

    kind: str
    coords: tuple[float, ...]
    stops: list[tuple[float, Color]]
    matrix: Matrix
    opacities: tuple[float, ...] = field(default=())


def _shading(element: Element, to_page: Matrix, rules: list, name: str = "fill") -> Shading | None:
    """The gradient behind *name* (``fill`` or ``stroke``), when it is a linear or radial gradient with stops."""
    from ...model.attributes.cascade import computed
    from ...model.transform.matrix import Matrix
    from ...model.units.lengths import Length

    value = computed(element, name, "black" if name == "fill" else NONE, rules)
    if not str(getattr(value, "svg_value", lambda: value)()).startswith("url("):
        return None
    server = resolve(element, value)
    if server is None or server.tag not in ("linearGradient", "radialGradient"):
        return None
    stops = _stops(server, rules)
    if not stops:
        return None
    matrix = to_page
    if str(server.get("gradientUnits", "objectBoundingBox")) != "userSpaceOnUse":
        box = measured_box(element.local_bbox)  # type: ignore[attr-defined]
        if box is None or not box.width or not box.height:
            return None
        matrix = matrix @ Matrix(box.width, 0, 0, box.height, box.x, box.y)
    transform = getattr(server, "matrix", None)
    if transform is not None:
        matrix = matrix @ transform

    def number(name: str, default: float) -> float:
        raw = server.get(name)
        if raw is None:
            return default
        length = Length.from_string(raw)
        return length.value / PERCENT if length.unit.value == "%" else length.value

    if server.tag == "linearGradient":
        coords: tuple[float, ...] = (number("x1", 0.0), number("y1", 0.0), number("x2", 1.0), number("y2", 0.0))
        return Shading("axial", coords, stops, matrix, _stop_opacities(server, rules))
    cx, cy, r = number("cx", 0.5), number("cy", 0.5), number("r", 0.5)
    return Shading("radial", (number("fx", cx), number("fy", cy), 0.0, cx, cy, r), stops, matrix,
                   _stop_opacities(server, rules))
