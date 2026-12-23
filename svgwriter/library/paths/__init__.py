"""Composite shapes (star, gear, heart, callout, wave, ...) and shape classes that keep their parameters.

Plain elements are built with the classes or their lowercase aliases (``svg.circle``); this module adds
what the element classes do not provide. The lowercase functions draw plain shapes; the classes
(``Star``, ``Arc``, ``Gear``, ``Arrow``, ...) are components: assigning a parameter redraws them, and a
saved file opens as the class again.
"""

from __future__ import annotations

import builtins
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements import Element
    from ._figures import cloud, cylinder, decision, page, parallelogram, ribbon, seal

from ..._internal._component import COMPONENTS as _COMPONENTS
from ..._internal._component import describe_component as _describe_component
from ..._internal._presets import SHAPES as _SHAPES
from ..._internal._presets import browsing as _browsing
from ..._internal._presets import catalog as _catalog
from ._callouts import OUTLINES as OUTLINES
from ._callouts import Outline as Outline
from ._classes import Arrow, Cross, Gear, Heart, RegularPolygon, RoundedRect, Spiral, Wave
from ._functions import dashed_line, dot
from ._lines import grid, spiral, wave
from ._parametric import Arc, Star, parametric
from ._shapes import arrow, gear, regular_polygon, star
from ._symbols import callout, cross, heart, rounded_rect

__all__ = [
    "Arc",
    "Arrow",
    "Cross",
    "Gear",
    "Heart",
    "RegularPolygon",
    "RoundedRect",
    "Spiral",
    "Star",
    "Wave",
    "arrow",
    "callout",
    "cloud",
    "cross",
    "cylinder",
    "dashed_line",
    "decision",
    "page",
    "dot",
    "gear",
    "get",
    "grid",
    "heart",
    "list",
    "parallelogram",
    "parametric",
    "regular_polygon",
    "ribbon",
    "rounded_rect",
    "seal",
    "spiral",
    "star",
    "swatches",
    "wave",
]

for _cls, _preview in (
        (Star, (0, 0, 20)), (Arc, {"cx": 0, "cy": 0, "rx": 20, "ry": 20, "end": 270}), (RegularPolygon, (0, 0, 20, 6)),
        (Gear, (0, 0, 20)), (Arrow, (0, 0, 40, 0)), (Heart, (0, 0, 20)), (Spiral, lambda: Spiral(0, 0, turns=3, start_radius=1, end_radius=20, fill="none", stroke="currentColor")),
        (Wave, lambda: Wave(0, 0, 60, amplitude=6, wavelength=20, fill="none", stroke="currentColor")),
        (Cross, (0, 0, 20)), (RoundedRect, {"x": -30, "y": -15, "width": 60, "height": 30, "corner_radius": (12, 12, 4, 4)})):
    _describe_component(_cls, category="shapes", preview=_preview)
_SHAPES.seal()
_COMPONENTS.seal()
get: Callable[[str], Callable[..., Element]]
list, get, swatches = _browsing(_SHAPES, __name__)
__getattr__, _ = _catalog(_SHAPES, __name__)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

_module_dir = _public_dir(globals(), hidden=("OUTLINES", "Outline"))


def __dir__() -> builtins.list[str]:
    return sorted({*_module_dir(), *(name for name in _SHAPES.list() if name.isidentifier())})
