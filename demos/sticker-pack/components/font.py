"""The pack as a color font: each character drawn on its own emoji, so text that types the emoji shows the
pack's drawing wherever the font is installed or embedded."""

from collections.abc import Iterable, Mapping

import svgwriter as svg

from .characters import character
from .faces import Palette

FAMILY = "Pocket Pals"
"""The font's family name."""


def sticker_font(stickers: Iterable[Mapping[str, str]], palette: Palette) -> svg.FontBuilder:
    """A color font with one glyph per sticker row: the row's ``character`` drawn on its ``emoji``, named after
    the row's ``name``."""
    font = svg.FontBuilder(FAMILY)
    for row in stickers:
        font.icon(row["name"], character(row["character"], palette), char=row["emoji"])
    return font
