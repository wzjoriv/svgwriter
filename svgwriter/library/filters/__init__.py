"""Ready-made filters: ``element.filter = svg.filters.glow(4)``.

Every function returns a :class:`~svgwriter.Filter` that goes into the document's ``<defs>`` when an element
refers to it, with a region enlarged so blurs and shadows are not clipped, computed in sRGB. Single
colors (shadows, outlines) default to theme roles (``"filter.shadow"``, ``"filter.ink"``), so they follow
the document theme. Filters registered with :data:`svgwriter.library.registry.filter` answer here too.

Filters combine into new filters: ``f >> g`` chains, ``f + g`` layers, ``f | g`` blends (``screen``),
``f.blend(g, mode=)`` blends with any mode, and :meth:`svgwriter.Filter.from_image` turns a picture or
element into a filter.

Example
-------
>>> import svgwriter as svg
>>> doc = svg.Document(80, 40)
>>> card = doc.rect(10, 10, 50, 20, fill="white", filter=svg.filters.drop_shadow(2, 3, blur=2))
>>> doc.root.defs[0].tag
'filter'
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._presets import FILTERS, browsing, catalog

# Import to register filters
from . import _css, _distortions, _edges, _lights, _looks, _photo, _shadows, _surface  # noqa: F401

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements import Filter
    from ._css import brightness, contrast, grayscale, hue_rotate, invert, opacity, saturate, sepia
    from ._distortions import dilate, displace, erode, glitch, ripple, wave
    from ._edges import emboss, engrave, goo, outline
    from ._lights import point_light, spot_light
    from ._looks import halftone, mosaic, noise, posterize, scanlines, sharpen, solarize, threshold, vignette
    from ._photo import (
        cartoon,
        chromatic_aberration,
        cool,
        faded,
        frosted,
        neon,
        night_vision,
        noir,
        sketch,
        thermal,
        tint,
        vintage,
        warm,
        watercolor,
        xray,
    )
    from ._shadows import (
        bloom,
        blur,
        drop_shadow,
        elevation,
        glow,
        inner_glow,
        inner_shadow,
        long_shadow,
        soft_focus,
    )
    from ._surface import bevel, duotone, grain, paper, relief

__all__ = [
    "get",
    "list",
    "swatches",
    "bevel",
    "bloom",
    "blur",
    "brightness",
    "cartoon",
    "chromatic_aberration",
    "contrast",
    "cool",
    "dilate",
    "displace",
    "drop_shadow",
    "duotone",
    "elevation",
    "emboss",
    "engrave",
    "erode",
    "faded",
    "frosted",
    "glitch",
    "glow",
    "goo",
    "grain",
    "grayscale",
    "halftone",
    "hue_rotate",
    "inner_glow",
    "inner_shadow",
    "invert",
    "long_shadow",
    "mosaic",
    "neon",
    "night_vision",
    "noir",
    "noise",
    "opacity",
    "outline",
    "paper",
    "point_light",
    "posterize",
    "relief",
    "ripple",
    "saturate",
    "scanlines",
    "sepia",
    "sharpen",
    "sketch",
    "soft_focus",
    "solarize",
    "spot_light",
    "thermal",
    "threshold",
    "tint",
    "vignette",
    "vintage",
    "warm",
    "watercolor",
    "wave",
    "xray",
]

FILTERS.seal()
__getattr__, __dir__ = catalog(FILTERS, __name__)
get: Callable[[str], Callable[..., Filter]]
list, get, swatches = browsing(FILTERS, __name__)
