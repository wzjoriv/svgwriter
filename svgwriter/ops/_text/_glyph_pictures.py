"""
Color glyphs that are pictures: OpenType ``SVG `` documents as elements, ``sbix`` and ``CBDT`` bitmaps as images.
"""

from __future__ import annotations

import importlib
import re
from typing import TYPE_CHECKING, Any

from ..._internal._typography._color_constants import PNG_GRAPHIC, SVG_GLYPH_ID
from ..._internal._typography._color_tables import ColorTables
from .._constants import MARKUP_PARSER

if TYPE_CHECKING:
    from ...model.elements import Element

__all__ = ["bitmap_image", "svg_glyph"]

_GLYPH_ID = re.compile(r"glyph\d+")


def svg_glyph(font: Any, tables: ColorTables, glyph: int) -> Element | None:
    """The OpenType ``SVG `` drawing of one glyph as a group of editable elements.

    The glyph's element comes with everything else in its document (definitions, shared styles) except the
    other glyphs. OpenType SVG documents draw in font units with y down and the origin on the baseline, so
    the group scales them to the font's size.

    Parameters
    ----------
    font : skia.Font
        The face at the drawing's size.
    tables : ColorTables
        The face's color tables.
    glyph : int
        The glyph id.

    Returns
    -------
    Element or None
        A ``<g>`` in the glyph frame, or None when the glyph has no SVG drawing.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import color_tables
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter.ops._text._glyph_pictures import svg_glyph
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> svg_glyph(font, color_tables(font.getTypeface()), 1) is None
    True
    """
    from ...model.elements import Group
    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix

    document = tables.svg.get(glyph)
    if document is None:
        return None
    root = importlib.import_module(MARKUP_PARSER).parse(document)
    wanted = SVG_GLYPH_ID.format(glyph)
    group = Group(transform=Matrix.scale(font.getSize() / tables.units))
    for child in list(root.children):
        if not isinstance(child, Element):
            continue
        name = child.get("id")
        if isinstance(name, str) and _GLYPH_ID.fullmatch(name) and name != wanted:
            continue
        group.add(child.clone())
    return group


def bitmap_image(font: Any, tables: ColorTables, glyph: int) -> Element | None:
    """The ``sbix`` or ``CBDT`` bitmap of one glyph as an ``<image>`` placed in the glyph frame.

    The largest strike is used, scaled to the font's size.

    Parameters
    ----------
    font : skia.Font
        The face at the drawing's size.
    tables : ColorTables
        The face's color tables.
    glyph : int
        The glyph id.

    Returns
    -------
    Element or None
        An ``<image>`` holding the glyph's PNG, or None when the face has no PNG for the glyph.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import color_tables
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter.ops._text._glyph_pictures import bitmap_image
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> bitmap_image(font, color_tables(font.getTypeface()), 1) is None
    True
    """
    from ...model.elements import Image

    name = tables.font.getGlyphName(glyph)
    placed = _sbix(tables, name) if "sbix" in tables.bitmaps else _cbdt(tables, name) if "CBDT" in tables.bitmaps else None
    if placed is None:
        return None
    data, ppem, left, top, width, height = placed
    scale = font.getSize() / ppem
    return Image._decoded(data, x=left * scale, y=-top * scale, width=width * scale, height=height * scale)


def _png_size(data: bytes) -> tuple[int, int]:
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _sbix(tables: ColorTables, name: str) -> tuple[bytes, float, float, float, float, float] | None:
    strikes = tables.font["sbix"].strikes
    for ppem in sorted(strikes, reverse=True):
        found = strikes[ppem].glyphs.get(name)
        if found is not None and found.graphicType == PNG_GRAPHIC and found.imageData:
            width, height = _png_size(found.imageData)
            return found.imageData, ppem, found.originOffsetX, found.originOffsetY + height, width, height
    return None


def _cbdt(tables: ColorTables, name: str) -> tuple[bytes, float, float, float, float, float] | None:
    sizes = tables.font["CBLC"].strikes
    data = tables.font["CBDT"].strikeData
    for index in sorted(range(len(sizes)), key=lambda i: -sizes[i].bitmapSizeTable.ppemY):
        found = data[index].get(name) if index < len(data) else None
        image = getattr(found, "imageData", None)
        if image:
            metrics = getattr(found, "metrics", None)
            ppem = sizes[index].bitmapSizeTable.ppemY
            width, height = _png_size(image)
            left = getattr(metrics, "BearingX", getattr(metrics, "horiBearingX", 0))
            top = getattr(metrics, "BearingY", getattr(metrics, "horiBearingY", height))
            return image, ppem, left, top, getattr(metrics, "width", width), getattr(metrics, "height", height)
    return None
