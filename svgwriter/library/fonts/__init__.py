"""Fonts from drawings: letters, icons, kerning, OpenType and web-font export.

:class:`FontBuilder` collects glyphs drawn with svgwriter shapes and writes
``.otf``, ``.ttf``, ``.woff`` and ``.woff2`` files, an icon stylesheet and a
cheatsheet; colored drawings become color glyphs. :func:`emoji` draws emoji as editable color layers and
:func:`emoji_font` fetches the open-license Noto Color Emoji once. Compiling needs the ``fonts`` extra (``pip install 'pysvgwriter[fonts]'``). The module is also
the catalog of the fonts registered with ``svg.registry.font``: ``list()``, ``get(name)`` and ``swatches()``,
and ``await fetch(url)`` downloads font files into it (in the browser, the way text gets its fonts).

Examples
--------
>>> import svgwriter as svg
>>> fb = svg.fonts.FontBuilder(family="Shapes")
>>> fb.icon("square", svg.rect(0, 0, 10, 10))
'\ue000'
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...ops.typeface import Typeface
    from ._emoji import emoji, emoji_font

from ..._internal._presets import FONTS as _FONTS
from ..._internal._presets import browsing as _browsing
from ._fetch import fetch
from .builder import FontBuilder

__all__ = ["FontBuilder", "emoji", "emoji_font", "fetch", "get", "list", "swatches"]

get: Callable[[str], Typeface]
list, get, swatches = _browsing(_FONTS, __name__)  # noqa: A001


def __getattr__(name: str) -> Any:
    """Import the emoji helpers on first use; their module registers the ``emoji`` component."""
    if name in ("emoji", "emoji_font"):
        from . import _emoji

        value = getattr(_emoji, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
