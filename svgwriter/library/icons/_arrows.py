"""
The arrow icons: straight arrows, chevrons and turning arrows.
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


for _direction, _turns in TURNS.items():
    ICONS.register(_arrow(_direction, _turns), name=f"arrows.{_direction}")
    ICONS.register(_chevron(_direction, _turns), name=f"arrows.chevron_{_direction}")


@ICONS.register(name="arrows.refresh")
def refresh() -> dict[str, Element]:
    """A circle almost closed, turning clockwise."""
    end = math.radians(305)
    ring = Arc(12, 12, 8, math.radians(25), end)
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
