"""Layout groups: stacks and grids that place their children by size.

:class:`VStack`, :class:`HStack`, :class:`Grid`, :class:`Overlay` and :class:`TextBlock` are
``<g>`` elements that move their children (and stretch rects, images and nested layouts) from their measured boxes, with gaps,
padding, alignment and an optional background. Changing a child, the gap or the size re-lays
the group out the next time it is measured or written. The output is plain groups with
transforms, so every exporter keeps the layout.

Examples
--------
>>> import svgwriter as svg
>>> keys = [svg.VStack(svg.text(k, font_size=14), padding=8, align="center", background="box")
...         for k in "789456123"]
>>> card = svg.VStack(svg.text("Calculator", font_size=16), svg.Grid(*keys, columns=3, gap=6),
...                   gap=10, padding=12, background="surface")
>>> doc = svg.Document()
>>> doc += card
>>> card.bbox.width > 0
True
"""

from __future__ import annotations

from typing import Any

from ..._internal._component import COMPONENTS, describe_component
from ._frame import Frame, settle, settled
from ._grid import Grid
from ._items import item
from ._overlay import Overlay
from ._stack import HStack, Spacer, Stack, VStack
from ._text import TextBlock


def _parts() -> list[Any]:
    from ..elements.shapes import Circle, Rect

    return [Circle(0, 0, 8, fill="#0ea5e9"), Rect(0, 0, 24, 12, fill="#f59e0b"), Circle(0, 0, 6, fill="#10b981")]


for _cls, _example in ((VStack, lambda: VStack(*_parts(), gap=4)), (HStack, lambda: HStack(*_parts(), gap=4)),
                       (Overlay, lambda: Overlay(*_parts())), (Grid, lambda: Grid(*_parts(), _parts()[1], columns=2, gap=4)),
                       (Spacer, None), (TextBlock, ("Text",))):
    describe_component(_cls, category="layout", example=_example)
COMPONENTS.seal()

__all__ = ["Frame", "Grid", "HStack", "Overlay", "Spacer", "Stack", "TextBlock", "VStack", "item", "settle",
           "settled"]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
