"""Layout groups: stacks, grids and piles that place their children by size.

:class:`VStack`, :class:`HStack`, :class:`Grid`, :class:`Overlay`, :class:`Callout`, :class:`Cascade` and :class:`TextBlock` are
:class:`Layout` groups: ``<g>`` elements that move their children (and stretch rects, images and nested
layouts) from their measured boxes, with gaps, padding, alignment and an optional box behind them (fill,
stroke, corner_radius, shadow). ``layout.pin(child, "top_right")`` floats a child on the box instead. Changing a
child, the gap or the size re-lays the group out the next time it is measured or written. The output is
plain groups with transforms, so every exporter keeps the layout. A layout of your own subclasses
:class:`Layout` and defines ``arrange()``.

Examples
--------
>>> import svgwriter as svg
>>> keys = [svg.VStack(svg.text(k, font_size=14), padding=8, align="center", fill="box")
...         for k in "789456123"]
>>> card = svg.VStack(svg.text("Calculator", font_size=16), svg.Grid(*keys, columns=3, gap=6),
...                   gap=10, padding=12, fill="surface")
>>> doc = svg.Document()
>>> doc += card
>>> card.bbox.width > 0
True
"""

from __future__ import annotations

from typing import Any

from ..._internal._component import COMPONENTS, describe_component
from ._callout import Callout
from ._cascade import Cascade
from ._grid import Grid
from ._layout import Layout
from ._overlay import Overlay
from ._pass import settle, settled
from ._spacer import Spacer
from ._stack import HStack, Stack, VStack
from ._text import TextBlock


def _parts() -> list[Any]:
    from ..elements.shapes import Circle, Rect

    return [Circle(0, 0, 8, fill="#0ea5e9"), Rect(0, 0, 24, 12, fill="#f59e0b"), Circle(0, 0, 6, fill="#10b981")]


for _cls, _preview in ((VStack, lambda: VStack(*_parts(), gap=4)), (HStack, lambda: HStack(*_parts(), gap=4)),
                       (Overlay, lambda: Overlay(*_parts())), (Grid, lambda: Grid(*_parts(), _parts()[1], columns=2, gap=4)),
                       (Callout, lambda: Callout("Hello!", stroke="#64748b")),
                       (Cascade, lambda: Cascade(*_parts(), offset=(6, 4), rotate=(-10, 10), seed=1)),
                       (Spacer, lambda: HStack(_parts()[1], Spacer(), _parts()[1], width=80)), (TextBlock, ("Text",))):
    describe_component(_cls, category="layout", preview=_preview)
COMPONENTS.seal()

__all__ = ["Callout", "Cascade", "Grid", "HStack", "Layout", "Overlay", "Spacer", "Stack", "TextBlock", "VStack", "settle",
           "settled"]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
