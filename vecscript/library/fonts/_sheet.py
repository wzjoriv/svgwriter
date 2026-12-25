"""
Icon-font companions: the CSS that names each icon and a cheatsheet of every glyph.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ...model.elements import LinearGradient, RadialGradient, Stop
from ...model.transform import Matrix
from ._color import ColorLayer
from ._compile import FontInfo, GlyphRecord
from ._constants import (
    CHEAT_CELL,
    CHEAT_COLUMNS,
    CHEAT_GAP,
    CHEAT_GLYPH,
    CHEAT_LABEL,
    CHEAT_LABEL_SIZE,
    CHEAT_MUTED,
    CHEAT_STROKE,
)

if TYPE_CHECKING:
    from ...document import Document

__all__ = ["cheatsheet", "icon_css"]


def icon_css(family: str, font: str, css_format: str, prefix: str, icons: dict[str, str]) -> str:
    r"""``@font-face`` for *font* plus one ``::before`` class per icon.

    Parameters
    ----------
    family : str
        The font family.
    font : str
        The font's URL.
    css_format : str
        The ``format()`` hint.
    prefix : str
        The class prefix.
    icons : dict of str to str
        Icon names and their characters.

    Returns
    -------
    str
        The stylesheet.

    Examples
    --------
    >>> from vecscript.library.fonts._sheet import icon_css
    >>> print(icon_css("Icons", "i.woff2", "woff2", "icon", {"x": chr(0xE000)}).splitlines()[-1])
    .icon-x::before { content: "\e000"; }
    """
    lines = [
        "@font-face {",
        f'  font-family: "{family}";',
        f'  src: url("{font}") format("{css_format}");',
        "  font-display: block;",
        "}",
        "",
        f'[class^="{prefix}-"]::before, [class*=" {prefix}-"]::before {{',
        f'  font-family: "{family}";',
        "  font-style: normal;",
        "  font-weight: normal;",
        "  font-variant: normal;",
        "  line-height: 1;",
        "  -webkit-font-smoothing: antialiased;",
        "}",
        "",
    ]
    lines += [f'.{prefix}-{name}::before {{ content: "\\{ord(char):x}"; }}' for name, char in icons.items()]
    return "\n".join(lines) + "\n"


def cheatsheet(info: FontInfo, glyphs: list[GlyphRecord], columns: int | None) -> Document:
    """A grid of glyphs labeled with name and code point: color glyphs in their colors, the others in black.

    Parameters
    ----------
    info : FontInfo
        The font's metrics.
    glyphs : list of GlyphRecord
        The glyphs to show.
    columns : int or None
        Cells per row; None picks six.

    Returns
    -------
    Document
        The sheet.

    Examples
    --------
    >>> from vecscript.library.fonts._sheet import cheatsheet
    >>> from vecscript.library.fonts._compile import FontInfo
    >>> cheatsheet(FontInfo("X", "Regular", 400, 1000, 800, 200, 700, 500, 0, "1"), [], None).root[0].tag
    'rect'
    """
    from ...document import Document

    count = columns or CHEAT_COLUMNS
    rows = max(1, -(-len(glyphs) // count))
    pitch_x, pitch_y = CHEAT_CELL + CHEAT_GAP, CHEAT_CELL + CHEAT_LABEL + CHEAT_GAP
    doc = Document(CHEAT_GAP + min(count, max(len(glyphs), 1)) * pitch_x, CHEAT_GAP + rows * pitch_y)
    doc.rect(0, 0, "100%", "100%", fill="white")
    scale = CHEAT_CELL * CHEAT_GLYPH / info.units_per_em
    for index, glyph in enumerate(glyphs):
        x = CHEAT_GAP + index % count * pitch_x
        y = CHEAT_GAP + index // count * pitch_y
        doc.rect(x, y, CHEAT_CELL, CHEAT_CELL + CHEAT_LABEL, rx=CHEAT_GAP / 2, fill="none", stroke=CHEAT_STROKE)
        baseline = y + CHEAT_CELL / 2 + (info.ascent - info.descent) * scale / 2
        origin = x + (CHEAT_CELL - glyph.advance * scale) / 2
        place = Matrix(scale, 0, 0, -scale, origin, baseline)
        if glyph.layers:
            for layer in glyph.layers:
                doc.path(str(layer.outline @ place), **_paint(layer, place))
        else:
            doc.path(str(glyph.outline @ place), fill="black")
        label = f"U+{glyph.codepoint:04X}" if glyph.codepoint is not None else ""
        middle = x + CHEAT_CELL / 2
        doc.text(glyph.name, x=middle, y=y + CHEAT_CELL, font_size=CHEAT_LABEL_SIZE, text_anchor="middle")
        doc.text(label, x=middle, y=y + CHEAT_CELL + CHEAT_LABEL / 2, font_size=CHEAT_LABEL_SIZE,
                 text_anchor="middle", fill=CHEAT_MUTED)
    return doc


def _paint(layer: ColorLayer, place: Matrix) -> dict[str, Any]:
    """The fill attributes that paint a color glyph's *layer*, drawn through *place*."""
    if layer.kind == "solid":
        *rgb, alpha = layer.color
        return {"fill": _hex(rgb), "fill_opacity": alpha if alpha < 1 else None}
    stops = [Stop(offset, _hex(rgba[:3]), stop_opacity=rgba[3] if rgba[3] < 1 else None)
             for offset, rgba in layer.stops]
    common = {"gradient_units": "userSpaceOnUse", "spread_method": layer.spread,
              "gradient_transform": place @ layer.matrix}
    if layer.kind == "linear":
        x1, y1, x2, y2 = layer.coords
        return {"fill": LinearGradient(*stops, x1=x1, y1=y1, x2=x2, y2=y2, **common)}
    fx, fy, cx, cy, r = layer.coords
    return {"fill": RadialGradient(*stops, fx=fx, fy=fy, cx=cx, cy=cy, r=r, **common)}


def _hex(rgb: Sequence[float]) -> str:
    return "#" + "".join(f"{round(min(max(channel, 0.0), 1.0) * 255):02x}" for channel in rgb)
