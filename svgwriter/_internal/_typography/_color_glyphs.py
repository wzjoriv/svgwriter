"""
Color glyphs (emoji) as elements and outlines: whichever color table a face uses, one entry point.
"""

from __future__ import annotations

import warnings
from collections import OrderedDict
from typing import TYPE_CHECKING, Any

from ._color_constants import OUTLINE_CACHE
from ._colr import ColorShapes, _union
from ._outlines import glyph_outline

if TYPE_CHECKING:
    from ...model.elements import Group
    from ...model.pathdata import PathData
    from ._shaping import ShapedGlyphs

__all__ = ["color_group", "color_outline", "color_shapes", "has_layers"]

_OUTLINES: OrderedDict[tuple[Any, ...], PathData] = OrderedDict()
_WARNED: set[str] = set()


def _glyph_shapes(font: Any, glyph: int, foreground: str) -> ColorShapes:
    """The shapes of one glyph in the glyph frame, whatever table draws it."""
    from ...model.elements import Image, Path
    from ._color_tables import color_tables, glyph_kind
    from ._colr import colr_shapes
    from ._glyph_pictures import bitmap_image, svg_glyph

    typeface = font.getTypeface()
    kind = glyph_kind(typeface, glyph)
    tables = color_tables(typeface)
    if kind in ("colr1", "colr0"):
        return colr_shapes(font, tables, glyph, foreground)
    if kind == "svg":
        drawing = svg_glyph(font, tables, glyph)
        if drawing is not None:
            try:
                region = drawing.outline()
            except TypeError:
                region = None
            return ColorShapes([drawing], [region] if region is not None and len(region) else [])
    if kind == "bitmap":
        picture = bitmap_image(font, tables, glyph)
        if picture is None:
            from ._emoji import render_color_glyphs
            from ._shaping import ShapedGlyphs

            pixels, grid = render_color_glyphs(ShapedGlyphs("", font, (glyph,), ((0.0, 0.0),)))
            rows, columns = pixels.shape
            corner = grid.map(0, 0)
            picture = Image(pixels, x=corner.x, y=corner.y, width=columns * grid.a, height=rows * grid.d)
        return ColorShapes([picture], [])
    outline = glyph_outline(font, glyph)
    if outline is None or not len(outline):
        return ColorShapes()
    return ColorShapes([Path(outline, fill=foreground)], [outline])


def color_shapes(shaped: ShapedGlyphs, foreground: str = "currentColor") -> ColorShapes:
    """The shapes of a shaped cluster's glyphs, each moved to its offset.

    Parameters
    ----------
    shaped : ShapedGlyphs
        The cluster, usually one glyph.
    foreground : str, optional
        The paint of layers drawn in the text color. Defaults to ``"currentColor"``.

    Returns
    -------
    ColorShapes
        Elements in paint order and their painted regions, origin on the baseline.

    Raises
    ------
    ImportError
        If fontTools (the ``fonts`` extra) is not installed.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_glyphs import color_shapes
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._shaping import ShapedGlyphs
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> shapes = color_shapes(ShapedGlyphs("a", font, tuple(font.textToGlyphs("a")), ((0.0, 0.0),)))
    >>> [element.tag for element in shapes.elements]
    ['path']
    """
    from ...model.elements import Group
    from ...model.transform.matrix import Matrix

    shapes = ColorShapes()
    for glyph, (dx, dy) in zip(shaped.glyphs, shaped.offsets, strict=True):
        part = _glyph_shapes(shaped.font, glyph, foreground)
        if dx or dy:
            shift = Matrix.translate(dx, dy)
            part = ColorShapes([Group(*part.elements, transform=shift)] if part.elements else [],
                               [region.transformed(shift) for region in part.regions])
        shapes = shapes + part
    return shapes


def color_group(shaped: ShapedGlyphs, foreground: str = "currentColor") -> Group:
    """A cluster's color glyph as a ``<g>`` of editable layers, origin on the baseline.

    Parameters
    ----------
    shaped : ShapedGlyphs
        The cluster.
    foreground : str, optional
        The paint of layers drawn in the text color. Defaults to ``"currentColor"``.

    Returns
    -------
    Group
        Paths, gradients, and images for bitmap glyphs, labeled with the cluster's characters.

    Raises
    ------
    ImportError
        If fontTools (the ``fonts`` extra) is not installed.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_glyphs import color_group
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._shaping import ShapedGlyphs
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> color_group(ShapedGlyphs("a", font, tuple(font.textToGlyphs("a")), ((0.0, 0.0),))).get("aria-label")
    'a'
    """
    from ...model.elements import Group

    group = Group(*color_shapes(shaped, foreground).elements)
    if shaped.text:
        group.set("aria-label", shaped.text)
    return group


def has_layers() -> bool:
    """Whether color glyphs can become shapes here (fontTools is installed); warns once when not."""
    try:
        import fontTools  # noqa: F401
    except ImportError:
        if "fonttools" not in _WARNED:
            _WARNED.add("fonttools")
            warnings.warn("emoji are left out of outlines: drawing color glyphs as shapes needs fontTools "
                          "(pip install 'pysvgwriter[fonts]')", stacklevel=3)
        return False
    return True


def color_outline(shaped: ShapedGlyphs) -> PathData:
    """The silhouette of a cluster's color glyph: the union of its layers' outlines (kept per glyph and size).

    Bitmap glyphs have no outline and give empty data, and so does every color glyph without fontTools
    (with a warning, once).

    Parameters
    ----------
    shaped : ShapedGlyphs
        The cluster.

    Returns
    -------
    PathData
        One outline in the glyph frame, origin on the baseline.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_glyphs import color_outline
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._shaping import ShapedGlyphs
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> len(color_outline(ShapedGlyphs("a", font, tuple(font.textToGlyphs("a")), ((0.0, 0.0),)))) > 0
    True
    """
    from ...model.pathdata import PathData

    key = (shaped.font.getTypeface().uniqueID(), shaped.font.getSize(), shaped.glyphs, shaped.offsets)
    found = _OUTLINES.get(key)
    if found is None:
        found = _union(color_shapes(shaped, "black").regions) if has_layers() else PathData()
        if len(_OUTLINES) >= OUTLINE_CACHE:
            _OUTLINES.popitem(last=False)
        _OUTLINES[key] = found
    return found
