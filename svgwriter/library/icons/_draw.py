"""
The pieces every built-in icon is drawn from: outlined paths, paths filled in the solid variant, and dots.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from ...model.elements import Circle, Element, Group, Path
from ._constants import INK, STROKE
from ._geometry import Segment, path_data

__all__ = ["dots", "group", "outline", "shape"]


def outline(data: str | Sequence[Segment]) -> Path:
    """A stroked path; naming its own stroke lets a color set on the piece reach it in every renderer."""
    return Path(data if isinstance(data, str) else path_data(data), stroke=INK)


def shape(data: str | Sequence[Segment], filled: bool, *, holes: bool = False) -> Path:
    """A closed path, filled in the current color when *filled*; *holes* cuts its inner loops out."""
    path = Path(data if isinstance(data, str) else path_data(data, closed=True), stroke=INK)
    if filled:
        path.fill = INK
        if holes:
            path.fill_rule = "evenodd"
    return path


def dots(points: Iterable[tuple[float, float]], radius: float = STROKE) -> Group:
    """Solid round dots of *radius* at *points*."""
    return Group(*(Circle(x, y, radius, fill=INK, stroke="none") for x, y in points))


def group(*pieces: Element) -> Group:
    """The pieces as one part."""
    return Group(*pieces)
