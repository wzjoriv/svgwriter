"""Moves the drawings share: a feature and its mirror image, the shade on a body's far side, a stroked arc."""

from typing import Any

import svgwriter as svg

LIGHT = (-0.06, -0.08)
"""Where the light comes from, as a share of a body's size: up and to the left, so shade falls bottom right."""


def pair(feature: svg.Element, middle: svg.Element) -> svg.Path:
    """*feature* and its mirror image across the upright line through *middle*'s center, as one shape."""
    return feature | feature.copy().flip_x(about=middle.center)


def shade(body: svg.Element, *, depth: float = 1.0, **paint: Any) -> svg.Path:
    """The crescent of *body* that its own copy, moved toward the light, leaves uncovered."""
    box = body.bbox
    lit = body.copy().translate(box.width * LIGHT[0] * depth, box.height * LIGHT[1] * depth)
    return svg.path(body - lit, **paint)


def arc(outline: svg.Element, start: float, end: float, color: str, width: float) -> svg.Path:
    """The piece of *outline* from *start* to *end* (shares of the way round, clockwise from the right), stroked."""
    return outline.between(start, end).update(fill="none", stroke=color, stroke_width=width, stroke_linecap="round")
