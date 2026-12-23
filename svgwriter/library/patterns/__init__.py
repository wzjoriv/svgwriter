"""Ready-made patterns, used as paints: ``fill=svg.patterns.stripes(angle=45, gap=6)``.

Every pattern returns a :class:`~svgwriter.Pattern` in user units that goes into the document's
``<defs>`` when an element refers to it. Shapes take the theme role ``"pattern"`` (the palette's primary
color) unless a ``color=`` or another ``role=`` is given; ``background=`` fills behind them. Patterns
registered with :data:`svgwriter.library.registry.pattern` answer here too, and a built-in replaced with
``replace=True`` answers with the replacement.

Example
-------
>>> import svgwriter as svg
>>> doc = svg.Document(60, 40)
>>> box = doc.rect(0, 0, 60, 40, fill=svg.patterns.hatch(gap=4, color="slategray"))
>>> doc.root.defs[0].tag
'pattern'
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._presets import PATTERNS, browsing, catalog

# Import to register patterns
from . import _geometric, _organic  # noqa: F401

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements import Pattern
    from ._geometric import checker, crosshatch, dots, grid, hatch, stripes
    from ._organic import noise, waves, zigzag
    from ._textures import clouds, grain, marble, paper, turbulence, wood
    from ._tiling import argyle, bricks, crosses, herringbone, honeycomb, plaid, scales, triangles

__all__ = ["get", "list", "swatches", "argyle", "bricks", "checker", "clouds", "crosses", "crosshatch", "dots", "grain",
           "grid", "hatch", "herringbone", "honeycomb", "marble", "noise", "paper", "plaid", "scales", "stripes",
           "triangles", "turbulence", "waves", "wood", "zigzag"]

PATTERNS.seal()
__getattr__, __dir__ = catalog(PATTERNS, __name__)
get: Callable[[str], Callable[..., Pattern]]
list, get, swatches = browsing(PATTERNS, __name__)
