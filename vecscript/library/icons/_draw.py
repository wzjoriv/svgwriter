"""
The pieces every built-in icon is drawn from: outlined paths, paths filled in the solid variant, and dots.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Final

from ...model.elements import Circle, Element, Group, Path
from ._constants import GAP, INK, STROKE
from ._geometry import Segment, Straight, near_polyline, path_data, trim

__all__ = ["SLASH", "dots", "group", "outline", "shape", "slashed", "solid"]

SLASH: Final = (3.0, 3.0, 21.0, 21.0)
"""The line striking an icon through for its "off" form, from top left to bottom right."""
SLASH_CLEARANCE: Final = STROKE + GAP / 2
"""How far the lines a slash crosses stop short of its middle: a gap half as wide as in front of a shape."""


def outline(data: str | Sequence[Segment]) -> Path:
    """A stroked path in the current color."""
    return Path(data if isinstance(data, str) else path_data(data))


def shape(data: str | Sequence[Segment], filled: bool, *, holes: bool = False) -> Path:
    """A closed path, filled in the current color when *filled*; *holes* cuts its inner loops out."""
    path = Path(data if isinstance(data, str) else path_data(data, closed=True))
    if filled:
        path.fill = INK
        if holes:
            path.fill_rule = "evenodd"
    return path


def solid(body: str | Sequence[Segment], cuts: str) -> Path:
    """The closed *body* filled, with the lines *cuts* carved out of it one stroke wide.

    The cut is two strokes wide; the body's own outline stroke narrows it back to one, as the holes of the
    other solid icons are.
    """
    from ...ops import difference, stroked

    area = Path(body if isinstance(body, str) else path_data(body, closed=True))
    carved = difference(area, stroked(Path(cuts), 2 * STROKE, cap="round", join="round"))
    return shape(str(carved), True, holes=True)


def slashed(name: str, *pieces: Sequence[Segment]) -> dict[str, Element]:
    """*pieces* as the part *name*, struck through by :data:`SLASH` and broken with a clear gap where it crosses them."""
    x0, y0, x1, y1 = SLASH
    hidden = near_polyline([(x0, y0), (x1, y1)], SLASH_CLEARANCE)
    kept = [segment for piece in pieces for segment in trim(piece, hidden)]
    return {name: outline(kept), "slash": outline([Straight(x0, y0, x1, y1)])}


def dots(points: Iterable[tuple[float, float]], radius: float = STROKE) -> Group:
    """Solid round dots of *radius* at *points*."""
    return Group(*(Circle(x, y, radius, fill=INK, stroke="none") for x, y in points))


def group(*pieces: Element) -> Group:
    """The pieces as one part."""
    return Group(*pieces)
