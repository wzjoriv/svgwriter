"""Ready-made gradients, used as paints: ``fill=svg.gradients.sunset()``.

Blends between distant colors are sampled in OKLCH, so they stay vivid where a plain sRGB blend turns
gray. Gradients are in bounding-box units, so one paint stretches to any shape; ``radial`` rings out from a
center, ``glass`` is a translucent shine to lay over a shape and ``mesh`` is a pattern of layered radial blends. Colors left to the theme follow the theme of the document that writes the gradient.
Gradients registered with :data:`svgwriter.library.registry.gradient` answer here too.

Example
-------
>>> import svgwriter as svg
>>> doc = svg.Document(80, 40)
>>> sky = doc.rect(0, 0, 80, 40, fill=svg.gradients.sunset())
>>> doc.root.defs[0].tag
'linearGradient'
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._presets import GRADIENTS, browsing, catalog

# Import to register gradients
from . import _library  # noqa: F401

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements import LinearGradient, Pattern, RadialGradient
    from ._library import blend, iridescent, mesh, metallic, ocean, sunset, theme
    from ._scenes import aurora, fire, forest, glass, neon, pastel, radial, sky, sunrise

__all__ = ["get", "list", "swatches", "aurora", "blend", "fire", "forest", "glass", "iridescent", "mesh", "metallic",
           "neon", "ocean", "pastel", "radial", "sky", "sunrise", "sunset", "theme"]

GRADIENTS.seal()
__getattr__, __dir__ = catalog(GRADIENTS, __name__)
get: Callable[[str], Callable[..., LinearGradient | RadialGradient | Pattern]]
list, get, swatches = browsing(GRADIENTS, __name__)
