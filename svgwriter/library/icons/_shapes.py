"""
The shape icons: the ``svg.paths`` shapes drawn on the 24-unit grid from the same geometry functions.

``svg.paths.heart(cx, cy, size)`` is the sized path, ``svg.icon("shapes.heart")`` the icon; both come from
one function, so the two always draw the same outline.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ...model.elements import Element, Path
from .. import paths
from ._constants import INK, SHAPES_SET
from ._registry import ICONS

__all__: list[str] = []

CLOSED: dict[str, Callable[[], Any]] = {
    "heart": lambda: paths.heart(12, 12, 18),
    "star": lambda: paths.star(12, 12.75, 9.75),
    "gear": lambda: paths.gear(12, 12, 9.5, teeth=8),
    "cross": lambda: paths.cross(12, 12, 18, thickness=6),
    "regular_polygon": lambda: paths.regular_polygon(12, 12, 9.5, 6),
    "rounded_rect": lambda: paths.rounded_rect(3, 5, 18, 14, corner_radius=3),
    "callout": lambda: paths.callout(3, 3.5, 18, 13, tail=(7.5, 20.5), corner_radius=3),
}
"""The closed shapes, each drawn on the grid by its ``svg.paths`` function; their solid variant fills them."""
OPEN: dict[str, Callable[[], Any]] = {
    "arrow": lambda: paths.arrow(3, 12, 21, 12, head=7),
    "spiral": lambda: paths.spiral(12, 12, turns=2.5, start_radius=0.5, end_radius=9),
    "wave": lambda: paths.wave(2, 12, 20, amplitude=3.5, wavelength=10),
    "grid": lambda: paths.grid(3, 3, 18, 18, rows=3, columns=3),
}
"""The open shapes (lines only), drawn the same way."""


def _outline(shape: Element) -> Path:
    """*shape*'s geometry as a bare path, its styling and theme role left to the icon."""
    return Path(shape.to_path().get("d"))  # type: ignore[attr-defined]


def _closed(name: str, draw: Callable[[], Any]) -> Callable[..., dict[str, Element]]:
    def icon(*, filled: bool = False) -> dict[str, Element]:
        path = _outline(draw())
        if filled:
            path.fill = INK
        return {name: path}

    icon.__doc__ = f"The ``svg.paths.{name}`` shape."
    return icon


def _open(name: str, draw: Callable[[], Any]) -> Callable[[], dict[str, Element]]:
    def icon() -> dict[str, Element]:
        return {name: _outline(draw())}

    icon.__doc__ = f"The ``svg.paths.{name}`` shape."
    return icon


for _name, _draw in CLOSED.items():
    ICONS.register(_closed(_name, _draw), name=f"{SHAPES_SET}.{_name}")
for _name, _draw in OPEN.items():
    ICONS.register(_open(_name, _draw), name=f"{SHAPES_SET}.{_name}")
