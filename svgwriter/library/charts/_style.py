"""
Theme roles for chart marks and text: role names by series, role-styled elements and text measurement.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Any, TypeVar

from ..._internal._roles import with_role
from ...model.elements.core import Element
from ...model.elements.text import Text
from ...model.pathdata import BBox
from ...model.theme.theme import Theme
from ._constants import SERIES, TEXT_MIDDLE

if TYPE_CHECKING:
    from ...types import TextAnchor

__all__ = ["box", "dimension", "font_size", "highlighted", "role", "series_role", "text", "text_width"]

E = TypeVar("E", bound=Element)

SIZES = {"chart.title": "subtitle"}
"""Theme font size of each text role; the others use ``caption``."""


def role(element: E, name: str, given: Iterable[str] = ()) -> E:
    """Mark *element* with theme role *name*, writing the current theme's look as fallback attributes."""
    style = Theme.current().style(name)
    return with_role(element, name, given, dict(style.items()))


def series_role(index: int, kind: str = "series", highlight: set[int] | None = None) -> str:
    """The role of series *index* (from 0): ``chart.series.N`` or ``chart.line.N``, or the highlight roles."""
    if highlight:
        state = "highlight" if index in highlight else "dim"
        return f"chart.{state}" if kind == "series" else f"chart.line.{state}"
    return f"chart.{kind}.{index % SERIES + 1}"


def highlighted(highlight: Any, names: Sequence[str], owner: str) -> set[int]:
    """The indexes *highlight* picks among *names*: an index, a name, or a list of them."""
    if highlight is None:
        return set()
    picks = highlight if isinstance(highlight, (list, tuple, set)) else [highlight]
    found = set()
    for pick in picks:
        if isinstance(pick, int) and not isinstance(pick, bool):
            if not -len(names) <= pick < len(names):
                raise ValueError(f"{owner} highlight index {pick} is out of range for {len(names)} items")
            found.add(pick % len(names))
        elif str(pick) in names:
            found.add(names.index(str(pick)))
        else:
            raise ValueError(f"{owner} highlight {pick!r} is not one of {', '.join(map(repr, names))}")
    return found


def box(element: Element, width: float, height: float) -> BBox:
    """The box ``0, 0, width, height`` of *element*, in its parent's coordinates."""
    matrix = element.matrix  # type: ignore[attr-defined]
    corners = ((0.0, 0.0), (width, 0.0), (0.0, height), (width, height))
    return BBox.from_points(matrix.map(x, y) for x, y in corners)


def dimension(key: str) -> float:
    """The current theme's chart dimension ``chart.<key>``, such as ``"axis.gap"``."""
    return float(Theme.current().dimensions[f"chart.{key}"])


def font_size(role_name: str) -> float:
    """The current theme's font size for a chart text role."""
    return float(Theme.current().fonts.sizes[SIZES.get(role_name, "caption")])


def text_width(content: str, role_name: str) -> float:
    """Width of *content* in the current theme's font for *role_name*."""
    from ...ops._text_ops import text_width as measure

    fonts = Theme.current().fonts
    weight = "bold" if role_name == "chart.title" else "normal"
    return measure(content, font_family=str(fonts.family), font_size=font_size(role_name), font_weight=weight)


def text(content: str, x: float, y: float, role_name: str, anchor: TextAnchor = "start", *, middle: bool = False,
         rotate: float = 0.0) -> Text:
    """Real text with a chart role; *middle* centers the line on *y* rather than sitting on it."""
    if middle:
        y += font_size(role_name) * TEXT_MIDDLE
    element = Text(content, x=x, y=y, text_anchor=None if anchor == "start" else anchor)
    if rotate:
        element.rotate(rotate, about=(x, y))
    return role(element, role_name)
