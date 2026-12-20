"""Icons drawn on a 24-unit grid in the current color: browse them here, draw one with ``svg.icon(name)``.

The built-in icons come in three sets named with dots, ``weather.`` (``weather.rain``, ``weather.sun``, ...),
``ui.`` (``ui.search``, ``ui.play``, ...) and ``arrows.`` (``arrows.left``, ``arrows.refresh``, ...); the last
part alone finds an icon when no other ends with it (``svg.icon("rain")``). Every line is a round-capped
2-unit stroke in ``currentColor``, and many icons have a solid variant (``filled=True``). An icon's pieces
are named parts (``icon["drops"]``) to restyle or animate on their own. Add your own with
``svg.registry.icon``; nothing here loads until an icon is first used.

Examples
--------
>>> import svgwriter as svg
>>> "weather.rain" in svg.icons.list(), len(svg.icons.list()) >= 60
(True, True)
>>> doc = svg.Document(96, 24)
>>> for index, name in enumerate(["sun", "rain", "search", "arrows.right"]):
...     _ = doc.add(svg.icon(name)).translate(24 * index, 0)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._presets import browsing, catalog
from ._icon import Icon, icon
from ._registry import ICONS

if TYPE_CHECKING:
    from collections.abc import Callable

    from ._registry import IconDrawing

__all__ = ["Icon", "get", "icon", "list", "swatches"]

__getattr__, __dir__ = catalog(ICONS, __name__)
get: Callable[[str], IconDrawing]
list, get, swatches = browsing(ICONS, __name__, limit=None)
