"""
The color tables of a face (COLR, CPAL, SVG, sbix, CBDT) read with fontTools, once per face.
"""

from __future__ import annotations

import warnings
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from .._platform import missing
from ._color_constants import BITMAP_TABLES, COLOR_TABLE_CACHE, GLYPH_ID_PREFIX

__all__ = ["ColorTables", "color_tables", "drawn_as_shapes", "glyph_kind", "has_layers"]


def _tag(name: str) -> int:
    return int.from_bytes(name.encode("latin-1"), "big")


@dataclass
class ColorTables:
    """The parsed color tables of one face, glyphs named by id (``glyph00042``).

    Attributes
    ----------
    units : int
        Font units per em.
    font : fontTools.ttLib.TTFont
        The tables read so far, keyed by tag.
    colr : object or None
        The ``COLR`` table.
    palette : tuple of (float, float, float, float)
        The first ``CPAL`` palette as RGBA in ``0..1``.
    svg : dict of int to str
        The ``SVG `` document of each glyph id that has one.
    v1 : dict of int to object
        The COLRv1 paint of each base glyph id.
    v0 : dict of int to list of (int, int)
        The COLRv0 ``(layer glyph id, palette index)`` list of each base glyph id.
    clips : dict of int to (float, float, float, float)
        COLRv1 clip boxes ``(x min, y min, x max, y max)`` in font units, y up.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import ColorTables
    >>> ColorTables(1000, None, None).v1
    {}
    """

    units: int
    font: Any
    colr: Any
    palette: tuple[tuple[float, float, float, float], ...] = ()
    svg: dict[int, str] = field(default_factory=dict)
    v1: dict[int, Any] = field(default_factory=dict)
    v0: dict[int, list[tuple[int, int]]] = field(default_factory=dict)
    clips: dict[int, tuple[float, float, float, float]] = field(default_factory=dict)
    bitmaps: frozenset[str] = frozenset()

    def glyph_id(self, name: str) -> int:
        """The glyph id of a name these tables use.

        Parameters
        ----------
        name : str
            A name such as ``glyph00042``.

        Returns
        -------
        int
            The id.

        Examples
        --------
        >>> from svgwriter._internal._typography._color_tables import ColorTables
        >>> ColorTables(1000, None, None).glyph_id("glyph00042")
        42
        """
        return int(name[len(GLYPH_ID_PREFIX):])


_TABLES: OrderedDict[int, ColorTables] = OrderedDict()
_WARNED: set[str] = set()


def fonttools() -> Any:
    """The ``fontTools.ttLib`` module.

    Raises
    ------
    ImportError
        If fontTools (the ``fonts`` extra) is not installed.
    """
    try:
        from fontTools import ttLib
    except ImportError as error:
        raise missing("fonttools", "drawing color glyphs as shapes") from error
    return ttLib


def has_layers(*, warn: bool = True) -> bool:
    """Whether color glyphs can become shapes here (fontTools is installed); warns once when not.

    Parameters
    ----------
    warn : bool, optional
        Warn, the first time fontTools is missing, that emoji are left out of outlines. False for callers
        that draw emoji another way or report the loss themselves. Defaults to True.

    Returns
    -------
    bool
        True when fontTools can be imported.

    Warns
    -----
    UserWarning
        The first time fontTools is missing, with *warn*: emoji are left out of outlines.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import has_layers
    >>> import importlib.util
    >>> has_layers(warn=False) == (importlib.util.find_spec("fontTools") is not None)
    True
    """
    try:
        import fontTools  # noqa: F401
    except ImportError:
        if warn and "fonttools" not in _WARNED:
            _WARNED.add("fonttools")
            warnings.warn("emoji are left out of outlines: drawing color glyphs as shapes needs fontTools "
                          "(pip install 'pysvgwriter[fonts]')", stacklevel=3)
        return False
    return True


def color_tables(typeface: Any) -> ColorTables:
    """The color tables of a skia typeface, parsed on first use and kept for the last few faces.

    Tables are read straight from the typeface, so faces without a file (built in memory) work too.
    COLRv1 paints are read lazily: only the glyphs drawn are decoded.

    Parameters
    ----------
    typeface : skia.Typeface
        The face.

    Returns
    -------
    ColorTables
        Its color tables; empty ones for a face without color.

    Raises
    ------
    ImportError
        If fontTools is not installed.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import color_tables
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> tables = color_tables(font_for("a", "DejaVu Sans", 16).getTypeface())
    >>> tables.colr is None, tables.units
    (True, 2048)
    """
    key = typeface.uniqueID()
    if key in _TABLES:
        _TABLES.move_to_end(key)
        return _TABLES[key]
    ttLib = fonttools()
    font = ttLib.TTFont(lazy=True)
    font.setGlyphOrder([f"{GLYPH_ID_PREFIX}{index:05d}" for index in range(typeface.countGlyphs())])
    present = {tag.to_bytes(4, "big").decode("latin-1") for tag in typeface.getTableTags()}
    for tag in ("head", "maxp", "CPAL", "COLR", "SVG ", "sbix", "CBLC", "CBDT"):
        if tag in present:
            table = ttLib.newTable(tag)
            table.decompile(bytes(typeface.getTableData(_tag(tag))), font)
            font[tag] = table
    tables = ColorTables(font["head"].unitsPerEm if "head" in present else typeface.getUnitsPerEm(), font,
                         font["COLR"] if "COLR" in present else None,
                         bitmaps=frozenset(tag for tag in BITMAP_TABLES if tag in present))
    _read_palette(tables, font, present)
    _read_colr(tables)
    if "SVG " in present:
        for document in font["SVG "].docList:
            for glyph in range(document.startGlyphID, document.endGlyphID + 1):
                tables.svg[glyph] = document.data
    if len(_TABLES) >= COLOR_TABLE_CACHE:
        _TABLES.popitem(last=False)
    _TABLES[key] = tables
    return tables


def _read_palette(tables: ColorTables, font: Any, present: set[str]) -> None:
    if "CPAL" in present and font["CPAL"].palettes:
        tables.palette = tuple((c.red / 255, c.green / 255, c.blue / 255, c.alpha / 255)
                               for c in font["CPAL"].palettes[0])


def _read_colr(tables: ColorTables) -> None:
    colr = tables.colr
    if colr is None:
        return
    if colr.version == 0:
        for name, layers in colr.ColorLayers.items():
            tables.v0[tables.glyph_id(name)] = [(tables.glyph_id(layer.name), layer.colorID) for layer in layers]
        return
    table = colr.table
    records = table.BaseGlyphRecordArray.BaseGlyphRecord if table.BaseGlyphRecordArray else []
    layers = table.LayerRecordArray.LayerRecord if table.LayerRecordArray else []
    for record in records:
        tables.v0[tables.glyph_id(record.BaseGlyph)] = [
            (tables.glyph_id(layer.LayerGlyph), layer.PaletteIndex)
            for layer in layers[record.FirstLayerIndex:record.FirstLayerIndex + record.NumLayers]]
    if table.BaseGlyphList is not None:
        for paint in table.BaseGlyphList.BaseGlyphPaintRecord:
            tables.v1[tables.glyph_id(paint.BaseGlyph)] = paint.Paint
    if table.ClipList is not None:
        for name, box in table.ClipList.clips.items():
            tables.clips[tables.glyph_id(name)] = (box.xMin, box.yMin, box.xMax, box.yMax)


def glyph_kind(typeface: Any, glyph: int) -> str | None:
    """How a face draws one glyph in color: ``"colr1"``, ``"colr0"``, ``"svg"``, ``"bitmap"`` or None.

    Parameters
    ----------
    typeface : skia.Typeface
        The face.
    glyph : int
        The glyph id.

    Returns
    -------
    str or None
        The kind; None for a glyph drawn as a plain outline.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import glyph_kind
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> glyph_kind(font.getTypeface(), font.textToGlyphs("a")[0]) is None
    True
    """
    tables = color_tables(typeface)
    if glyph in tables.v1:
        return "colr1"
    if glyph in tables.v0:
        return "colr0"
    if glyph in tables.svg:
        return "svg"
    return "bitmap" if tables.bitmaps else None


def drawn_as_shapes(typeface: Any, glyphs: Sequence[int]) -> bool:
    """Whether a cluster of color glyphs can be drawn as vector shapes: its layers are readable and none is a bitmap.

    Every output without color fonts branches on this: COLR and SVG glyphs become paths and gradients, while
    bitmap glyphs (``sbix`` as in Apple Color Emoji, ``CBDT``) only have pictures, and without fontTools no
    glyph's layers can be read.

    Parameters
    ----------
    typeface : skia.Typeface
        The face of the glyphs.
    glyphs : sequence of int
        The glyph ids of the cluster.

    Returns
    -------
    bool
        True when fontTools is installed and every glyph is a vector color glyph or a plain outline.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import drawn_as_shapes, has_layers
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> drawn_as_shapes(font.getTypeface(), font.textToGlyphs("a")) == has_layers(warn=False)
    True
    """
    return has_layers(warn=False) and all(glyph_kind(typeface, glyph) != "bitmap" for glyph in glyphs)
