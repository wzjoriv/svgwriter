"""
The arrow icons: straight and diagonal arrows, chevrons, turning arrows and pairs of arrows.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from ...model.elements import Element
from ._draw import outline
from ._geometry import Arc, arrowhead, path_data, polyline, rotated
from ._registry import ICONS

__all__: list[str] = []

SHAFT = [(4.5, 12.0), (19.5, 12.0)]
HEAD = [(13.0, 5.5), (19.5, 12.0), (13.0, 18.5)]
CHEVRON = [(9.0, 5.5), (15.5, 12.0), (9.0, 18.5)]
TURNS = {"right": 0, "down": 1, "left": 2, "up": 3}
"""Quarter turns clockwise from pointing right."""
DIAGONAL_SHAFT = [(6.0, 18.0), (18.0, 6.0)]
DIAGONAL_HEAD = [(8.5, 6.0), (18.0, 6.0), (18.0, 15.5)]
DIAGONALS = {"up_right": 0, "down_right": 1, "down_left": 2, "up_left": 3}
"""Quarter turns clockwise from pointing up and right."""


def _arrow(direction: str, turns: int) -> Callable[[], dict[str, Element]]:
    def arrow() -> dict[str, Element]:
        return {"shaft": outline(polyline(rotated(SHAFT, turns))), "head": outline(polyline(rotated(HEAD, turns)))}

    arrow.__name__ = arrow.__qualname__ = direction
    arrow.__doc__ = f"""An arrow pointing {direction}."""
    return arrow


def _chevron(direction: str, turns: int) -> Callable[[], dict[str, Element]]:
    def chevron() -> dict[str, Element]:
        return {"chevron": outline(polyline(rotated(CHEVRON, turns)))}

    chevron.__name__ = chevron.__qualname__ = f"chevron_{direction}"
    chevron.__doc__ = f"""A chevron pointing {direction}."""
    return chevron


def _diagonal(direction: str, turns: int) -> Callable[[], dict[str, Element]]:
    def arrow() -> dict[str, Element]:
        return {"shaft": outline(polyline(rotated(DIAGONAL_SHAFT, turns))),
                "head": outline(polyline(rotated(DIAGONAL_HEAD, turns)))}

    arrow.__name__ = arrow.__qualname__ = direction
    arrow.__doc__ = f"""An arrow pointing {direction.replace("_", " and ")}."""
    return arrow


for _direction, _turns in TURNS.items():
    ICONS.register(_arrow(_direction, _turns), name=f"arrows.{_direction}")
    ICONS.register(_chevron(_direction, _turns), name=f"arrows.chevron_{_direction}")
for _direction, _turns in DIAGONALS.items():
    ICONS.register(_diagonal(_direction, _turns), name=f"arrows.{_direction}")


@ICONS.register(name="arrows.refresh")
def refresh() -> dict[str, Element]:
    """A circle almost closed, turning clockwise."""
    end = math.radians(315)
    ring = Arc(12, 12, 8, math.radians(35), end)
    x, y = ring.at(1)
    return {"ring": outline(path_data([ring])), "head": outline(arrowhead(x, y, end + math.pi / 2, 4))}


@ICONS.register(name="arrows.undo")
def undo() -> dict[str, Element]:
    """An arrow turning back to the left."""
    return {"head": outline("M8.5 4.5L4 9L8.5 13.5"), "shaft": outline("M4 9H15a5 5 0 0 1 0 10H11")}


@ICONS.register(name="arrows.redo")
def redo() -> dict[str, Element]:
    """An arrow turning back to the right."""
    return {"head": outline("M15.5 4.5L20 9L15.5 13.5"), "shaft": outline("M20 9H9a5 5 0 0 0 0 10H13")}


@ICONS.register(name="arrows.external")
def external() -> dict[str, Element]:
    """An arrow leaving a box at its upper right."""
    return {"box": outline("M18.5 13.5V18a2.5 2.5 0 0 1-2.5 2.5H6A2.5 2.5 0 0 1 3.5 18V8A2.5 2.5 0 0 1 6 5.5H10.5"),
            "arrow": outline("M14.5 3.5H20.5V9.5M20.5 3.5L11.5 12.5")}


@ICONS.register(name="arrows.sync")
def sync() -> dict[str, Element]:
    """Two arrows chasing each other round a circle."""
    rings, heads = [], []
    for start in (200, 20):
        ring = Arc(12, 12, 8, math.radians(start), math.radians(start + 130))
        x, y = ring.at(1)
        rings.append(ring)
        heads.append(arrowhead(x, y, ring.end + math.pi / 2, 4))
    return {"ring": outline(path_data(rings)), "heads": outline("".join(heads))}


@ICONS.register(name="arrows.swap")
def swap() -> dict[str, Element]:
    """An arrow to the right above an arrow to the left."""
    return {"right": outline("M4 8H20M16 4L20 8L16 12"), "left": outline("M20 16H4M8 12L4 16L8 20")}


@ICONS.register(name="arrows.expand")
def expand() -> dict[str, Element]:
    """Two arrows pointing out to opposite corners."""
    return {"arrows": outline("M14 3.5H20.5V10M20.5 3.5L14 10M10 20.5H3.5V14M3.5 20.5L10 14")}


@ICONS.register(name="arrows.collapse")
def collapse() -> dict[str, Element]:
    """Two arrows pointing in from opposite corners."""
    return {"arrows": outline("M14 4V10H20M14 10L20.5 3.5M10 20V14H4M10 14L3.5 20.5")}
