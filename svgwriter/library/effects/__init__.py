"""Effects for any element: ``svg.effects.fire(shape)``, ``element.effect("neon")`` or ``text[4:9].effect("ice")``.

Effects are looks that may combine several things: each sets paint (a color, gradient or pattern), a filter
and, unless ``animate=False``, a small SMIL loop, so the effect plays in browsers, GIFs and videos alike. Every
filter preset is an effect too: ``svg.effects.glow(shape, 4)`` sets ``shape.filter = svg.filters.glow(4)``;
where an effect and a filter share a name (``neon``), the effect builds on the filter and wins here. Effects size themselves to the element: a text to the height of its glyphs,
anything else to the shorter side of its bounding box. Text stays text, selectable and searchable. On a range
of a text, the characters move onto a copy of the text placed just above it (see
:meth:`CharacterRange.isolate <svgwriter.CharacterRange.isolate>`), so filters reach exactly those characters;
the text must already be in a document or group. Effects registered with :data:`svgwriter.registry.effect`
answer here too.

Example
-------
>>> import svgwriter as svg
>>> doc = svg.Document(300, 50)
>>> line = doc.text("Smoke and Snow", x=10, y=36, font_size=28)
>>> _ = svg.effects.smoke(line[0:5])
>>> _ = line[10:14].effect("snow")
>>> len(doc.root.find_all(svg.Text))
3
>>> doc.circle(270, 25, 15).effect("neon", color="deeppink").get("filter") is not None
True
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._presets import EFFECTS, browsing, catalog

# Import to register effects
from . import _elements, _finishes, _looks, _materials  # noqa: F401

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements import Element
    from ._elements import fire, ice, smoke, snow
    from ._finishes import crt, hologram, paper_cutout, rainbow
    from ._looks import embossed_metal, glass, retro_print, spotlight_sweep, sticker
    from ._materials import metal, neon, wind

__all__ = [
    "get",
    "list",
    "swatches",
    "crt",
    "embossed_metal",
    "fire",
    "glass",
    "hologram",
    "ice",
    "metal",
    "neon",
    "paper_cutout",
    "rainbow",
    "retro_print",
    "smoke",
    "snow",
    "spotlight_sweep",
    "sticker",
    "wind",
]

EFFECTS.seal()
__getattr__, __dir__ = catalog(EFFECTS, __name__)
get: Callable[[str], Callable[..., Element]]
list, get, swatches = browsing(EFFECTS, __name__)
