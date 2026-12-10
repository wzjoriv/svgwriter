"""Composite shapes (star, gear, heart, callout, wave, ...), shape classes that keep their parameters, and the ``drawing`` decorator.

Plain elements are built with the classes or their lowercase aliases (``svg.circle``); this module adds
what the element classes do not provide. The lowercase functions draw plain shapes; the classes
(``Star``, ``Arc``, ``Gear``, ``Arrow``, ...) are components: assigning a parameter redraws them, and a
saved file opens as the class again.
"""

from __future__ import annotations

from ..._internal._component import COMPONENTS
from ..._internal._presets import SHAPES, browsing
from ._classes import Arrow, Callout, Cross, Gear, Heart, RegularPolygon, Spiral, Wave
from ._drawing import drawing
from ._functions import dashed_line, dot, outline
from ._lines import grid, spiral, wave
from ._parametric import Arc, Star, parametric
from ._shapes import arrow, gear, regular_polygon, star
from ._symbols import callout, cross, heart

__all__ = [
    "Arc",
    "Arrow",
    "Callout",
    "Cross",
    "Gear",
    "Heart",
    "RegularPolygon",
    "Spiral",
    "Star",
    "Wave",
    "arrow",
    "callout",
    "cross",
    "dashed_line",
    "dot",
    "drawing",
    "gear",
    "get",
    "grid",
    "heart",
    "list",
    "outline",
    "parametric",
    "regular_polygon",
    "spiral",
    "star",
    "swatches",
    "wave",
]

SHAPES.seal()
COMPONENTS.seal()
list, get, swatches = browsing(SHAPES, __name__)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
