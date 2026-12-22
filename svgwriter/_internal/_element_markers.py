"""
Markers made from elements: ``marker_end=svg.icon("heart")`` wraps the element in a ``<marker>``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ._constants import MARKER_STROKES

if TYPE_CHECKING:
    from ..model.elements import Marker
    from ..model.elements.core import Element

__all__ = ["FOLLOWS_COLOR", "as_marker"]

DRAWN_TAGS: Final = frozenset({"g", "a", "switch", "use", "text"})
"""Tags besides the shapes and images that draw something a marker can show."""
FOLLOWS_COLOR: Final = "_marker_follows_color"
"""Set on a marker made from an element: its copy for a line sets ``color`` (its ``currentColor``) to the stroke."""


def as_marker(element: Element) -> Marker:
    """*element* as the marker ``marker_end=element`` makes: centered, sized in stroke widths, turning with the line.

    A ``<marker>`` is returned as it is; an element already in a tree is copied. The marker fills in
    ``currentColor``, so a shape without a fill of its own, like an icon, takes the line's stroke color.

    Raises
    ------
    TypeError
        If *element* draws nothing by itself (a gradient, a filter, a ``<symbol>``, an animation).
    ValueError
        If it has no area.
    """
    from ..model.elements import Marker
    from ..model.elements.core import Category

    if isinstance(element, Marker):
        return element
    tag = element.tag
    if element.category not in (Category.SHAPE, Category.GRAPHICS) and tag not in DRAWN_TAGS:
        hint = "; place it with svg.Use(symbol, width=..., height=...)" if tag == "symbol" else ""
        raise TypeError(f"<{tag}> draws nothing by itself, so it cannot be a marker; give a shape, a group, "
                        f"text, an image or an icon{hint}")
    content = element.clone() if element.parent is not None else element
    try:
        marker = Marker(content, anchor="center", size=MARKER_STROKES, orient="auto", fill="currentColor")
    except ValueError:
        raise ValueError(f"<{tag}> has no area to draw, so it cannot be a marker") from None
    object.__setattr__(marker, FOLLOWS_COLOR, True)
    return marker
