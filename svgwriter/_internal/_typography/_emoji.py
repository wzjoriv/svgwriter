"""
Color glyphs (emoji): drawing them on a skia canvas and rendering them as images for formats without color fonts.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Iterator, Sequence
from typing import TYPE_CHECKING, Any

import numpy as np

from .._backend import lazy_backend, supports
from .._constants import CHANNEL_MAX, EMOJI_CELL_LEVELS, EMOJI_PIXELS_PER_EM
from ._color_constants import COLR_TABLE, DRAWING_FACE_CACHE, FREETYPE_FEATURE

if TYPE_CHECKING:
    import skia
    import skia as sk

    from ...document import Document
    from ...model.elements.structure import Pixels
    from ...model.transform.matrix import Matrix
    from ...ops._text_ops import GlyphBox
    from .._flat._flatten import Item
    from ._shaping import ShapedGlyphs
else:
    sk = lazy_backend(globals(), "measuring text")

__all__ = ["color_glyph_boxes", "color_glyph_cells", "color_glyph_images", "draw_glyphs", "drawing_font",
           "may_draw_color", "pixel_cells", "render_color_glyphs"]

_DRAWING_FACES: OrderedDict[int, Any] = OrderedDict()


def may_draw_color(text: Any) -> bool:
    """Whether *text* can hold color glyphs: it has characters beyond ASCII or one of its runs uses a color font.

    A quick test before laying the text out: plain ASCII in ordinary fonts never draws emoji.

    Parameters
    ----------
    text : Text
        A text element.

    Returns
    -------
    bool
        False when the text surely draws no color glyph.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._emoji import may_draw_color
    >>> may_draw_color(svg.Text("plain")), may_draw_color(svg.Text("\U0001f600"))
    (False, True)
    """
    from ._fonts import color_font, font_key, resolve_font

    if not text.characters.isascii():
        return True
    for node in {id(e): e for e in [text, *text.iter()]}.values():
        family, size, weight, italic = font_key(node, [])[:4]
        if color_font(resolve_font(family, size, weight, italic).getTypeface()):
            return True
    return False


def drawing_font(font: Any) -> Any:
    """*font*, reopened through the FreeType font manager when its face has COLR color glyphs.

    How a COLR face draws depends on the platform's font manager: macOS's CoreText draws COLRv1 glyphs
    without their colors. Skia's FreeType manager paints COLRv0 and COLRv1 itself, so color glyphs look the
    same on every platform. Faces without COLR, and backends without a FreeType manager (CanvasKit, whose
    fonts already are FreeType's), keep their own face.

    Parameters
    ----------
    font : skia.Font
        The font of the glyphs to draw.

    Returns
    -------
    skia.Font
        *font* itself, or a copy at the same size and settings over the FreeType face.

    Examples
    --------
    >>> from svgwriter._internal._typography._emoji import drawing_font
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> font = font_for("A", "DejaVu Sans", 16)
    >>> drawing_font(font) is font
    True
    """
    if not supports(FREETYPE_FEATURE, "drawing color glyphs"):
        return font
    typeface = font.getTypeface()
    if not typeface.getTableSize(int.from_bytes(COLR_TABLE.encode("latin-1"), "big")):
        return font
    key = typeface.uniqueID()
    face = _DRAWING_FACES.get(key)
    if face is None:
        face = _freetype_face(typeface)
        if len(_DRAWING_FACES) >= DRAWING_FACE_CACHE:
            _DRAWING_FACES.popitem(last=False)
        _DRAWING_FACES[key] = face
    else:
        _DRAWING_FACES.move_to_end(key)
    if face is None:
        return font
    drawn = font.makeWithSize(font.getSize())
    drawn.setTypeface(face)
    return drawn


def _freetype_face(typeface: Any) -> Any:
    """*typeface*'s tables opened by the FreeType font manager at its variation position; None if it refuses them."""
    from ._font_match import variation_axes
    from ._sfnt import sfnt_bytes

    face = sk.FontMgr.New_Custom_Empty().makeFromData(sk.Data.MakeWithCopy(sfnt_bytes(typeface)))
    if face is not None and variation_axes(typeface):
        arguments = sk.FontArguments()
        arguments.setVariationDesignPosition(
            sk.FontArguments.VariationPosition(typeface.getVariationDesignPosition()))
        face = face.makeClone(arguments)
    return face


def draw_glyphs(canvas: skia.Canvas, font: Any, glyphs: Sequence[int], offsets: Sequence[tuple[float, float]],
                place: Matrix, paint: skia.Paint) -> None:
    """Draw *glyphs* with their origins at *offsets* mapped by *place*.

    Unrotated runs use plain positions, so a PDF keeps them on one text line.

    Parameters
    ----------
    canvas : skia.Canvas
        Destination canvas.
    font : skia.Font
        The font of the glyphs.
    glyphs : sequence of int
        Glyph ids.
    offsets : sequence of (float, float)
        Origin of each glyph before *place*.
    place : Matrix
        A rotation, uniform scale and translation.
    paint : skia.Paint
        The paint; color glyphs only take its opacity.

    Notes
    -----
    COLR faces are drawn through :func:`drawing_font`, so their color glyphs look the same on every platform.

    Examples
    --------
    >>> import skia
    >>> from svgwriter import Matrix
    >>> from svgwriter._internal._typography._emoji import draw_glyphs
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> font = font_for("A", "sans-serif", 16)
    >>> draw_glyphs(skia.Surface(20, 20).getCanvas(), font, font.textToGlyphs("A"), [(2.0, 16.0)], Matrix(),
    ...             skia.Paint())
    """
    font = drawing_font(font)
    builder = sk.TextBlobBuilder()
    if place.b == 0 and place.c == 0 and place.a == place.d == 1:
        builder.allocRunPos(font, list(glyphs), [sk.Point(*place.map(dx, dy)) for dx, dy in offsets])
    else:
        builder.allocRunRSXform(font, list(glyphs), [sk.RSXform(place.a, place.b, *place.map(dx, dy))
                                                     for dx, dy in offsets])
    canvas.drawTextBlob(builder.make(), 0, 0, paint)


def render_color_glyphs(color: ShapedGlyphs, alpha: float = 1.0,
                        pixels_per_em: float = EMOJI_PIXELS_PER_EM) -> tuple[Pixels, Matrix]:
    """Render one emoji to pixels.

    Parameters
    ----------
    color : ShapedGlyphs
        The shaped emoji.
    alpha : float, optional
        Opacity multiplied into the pixels. Defaults to 1.0.
    pixels_per_em : float, optional
        Resolution, in pixels per font size. Defaults to ``EMOJI_PIXELS_PER_EM`` (72).

    Returns
    -------
    (Pixels, Matrix)
        The pixels and the matrix from their grid to the glyph box (origin on the baseline).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._emoji import render_color_glyphs
    >>> boxes = [b for b in svg.Text("\\U0001f600", x=0, y=0, font_size=20).glyph_boxes() if b.color]
    >>> all(render_color_glyphs(b.color)[0].rgba().shape[0] > 0 for b in boxes)
    True
    """
    from ...model.elements.structure import Pixels
    from ...model.transform.matrix import Matrix

    bounds = drawing_font(color.font).getBounds(list(color.glyphs))
    left = min(rect.left() + dx for rect, (dx, _) in zip(bounds, color.offsets, strict=True))
    top = min(rect.top() + dy for rect, (_, dy) in zip(bounds, color.offsets, strict=True))
    right = max(rect.right() + dx for rect, (dx, _) in zip(bounds, color.offsets, strict=True))
    bottom = max(rect.bottom() + dy for rect, (_, dy) in zip(bounds, color.offsets, strict=True))
    scale = pixels_per_em / color.font.getSize()
    columns, rows = max(1, math.ceil((right - left) * scale)), max(1, math.ceil((bottom - top) * scale))
    surface = sk.Surface(columns, rows)
    paint = sk.Paint(AntiAlias=True)
    paint.setColor4f(sk.Color4f(0.0, 0.0, 0.0, alpha))
    grid = Matrix.scale(scale) @ Matrix.translate(-left, -top)
    draw_glyphs(surface.getCanvas(), color.font, color.glyphs, color.offsets, grid, paint)
    pixels = surface.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType,
                                                 alphaType=sk.kUnpremul_AlphaType)
    return Pixels.from_array(pixels.astype(np.float32) / CHANNEL_MAX), grid.inverse()


def color_glyph_boxes(document: Document) -> Iterator[tuple[GlyphBox, Matrix, float]]:
    """Every emoji of the rendered texts of *document*, with its page placement and opacity.

    Parameters
    ----------
    document : Document
        The document.

    Yields
    ------
    (GlyphBox, Matrix, float)
        The glyph box holding the color glyphs, the matrix from the box's frame (origin on the
        baseline) to the page (``viewBox`` included) and the fill opacity.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._emoji import color_glyph_boxes
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.text("plain", x=0, y=15)
    >>> list(color_glyph_boxes(doc))
    []
    """
    from ...model.attributes.rules import rules_of
    from ...model.elements import Text
    from ...model.transform.matrix import Matrix
    from ...ops._render import page_size
    from .._flat._flatten import _hidden, _number
    from .._flat._paints import _paint
    from .._render._layers import ancestry, drawable_order
    from .._render._rendering import view_matrix

    with document._prepared():
        width, height = page_size(document)
        view = view_matrix(document, width, height)
        root = document.root
        rules = rules_of(root)
        for text in [e for e in drawable_order(root) if isinstance(e, Text)]:
            if not may_draw_color(text) or _hidden(text, root):
                continue
            placement, opacity = ancestry(text, root)
            for box in text.glyph_boxes():
                if box.color is None or _paint(box.source, "fill", "black", rules) is None:
                    continue
                alpha = opacity * _number(box.source, "fill-opacity", 1.0, rules)
                if box.source is not text:
                    alpha *= _number(box.source, "opacity", 1.0, rules)
                yield box, view @ placement @ Matrix.translate(box.x, box.y) @ Matrix.rotate(box.angle), alpha


def color_glyph_images(document: Document, pixels_per_em: float = EMOJI_PIXELS_PER_EM) -> list[tuple[Pixels, Matrix]]:
    """Each emoji of *document* rendered to pixels, with the matrix from their grid to the page.

    Formats that cannot show color fonts (EPS, TikZ) place these images instead.

    Parameters
    ----------
    document : Document
        The document.
    pixels_per_em : float, optional
        Resolution, in pixels per font size. Defaults to ``EMOJI_PIXELS_PER_EM`` (72).

    Returns
    -------
    list of (Pixels, Matrix)
        Emoji images in paint order with their placement, like ``Scene.images`` from
        :func:`~svgwriter._internal._flat._flatten.flatten`.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._emoji import color_glyph_images
    >>> color_glyph_images(svg.Document(10, 10))
    []
    """
    images = []
    for box, page, alpha in color_glyph_boxes(document):
        assert box.color is not None
        pixels, grid = render_color_glyphs(box.color, alpha, pixels_per_em)
        images.append((pixels, page @ grid))
    return images


def color_glyph_cells(document: Document, pixels_per_em: float) -> list[Item]:
    """Each emoji of *document* as filled pixel cells, for vector formats that cannot embed images.

    Colors and opacities are rounded to ``EMOJI_CELL_LEVELS`` steps so neighboring pixels merge:
    each row's runs of one color become one rectangle, and each color one path.

    Parameters
    ----------
    document : Document
        The document.
    pixels_per_em : float
        Resolution, in cells per font size.

    Returns
    -------
    list of Item
        Filled paths in page coordinates, in paint order.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._emoji import color_glyph_cells
    >>> color_glyph_cells(svg.Document(10, 10), 24)
    []
    """
    return pixel_cells(color_glyph_images(document, pixels_per_em))


def pixel_cells(pictures: list[tuple[Pixels, Matrix]]) -> list[Item]:
    """Pixels placed on the page as one filled path per rounded color.

    Parameters
    ----------
    pictures : list of (Pixels, Matrix)
        Images with the matrix from their grid to the page, like :func:`color_glyph_images` gives.

    Returns
    -------
    list of Item
        One filled path per color (rounded to ``EMOJI_CELL_LEVELS`` steps), in page coordinates.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import Matrix, Pixels
    >>> from svgwriter._internal._typography._emoji import pixel_cells
    >>> red = Pixels.from_array(np.tile(np.array([1.0, 0.0, 0.0, 1.0], np.float32), (2, 3, 1)))
    >>> [len(item.data) for item in pixel_cells([(red, Matrix())])]
    [10]
    """
    from ...model.color.color import Color
    from .._flat._flatten import Item
    from .._pathbuilder import PathBuilder

    items: list[Item] = []
    step = EMOJI_CELL_LEVELS - 1
    for pixels, matrix in pictures:
        levels = np.rint(pixels.rgba() * step).astype(int)
        cells: dict[tuple[int, ...], list[tuple[float, float]]] = {}
        for row, line in enumerate(levels):
            column = 0
            while column < len(line):
                key = tuple(line[column])
                end = column + 1
                while end < len(line) and tuple(line[end]) == key:
                    end += 1
                if key[3]:
                    corners = [(column, row), (end, row), (end, row + 1), (column, row + 1)]
                    cells.setdefault(key, []).extend((point.x, point.y) for point in (matrix.map(x, y) for x, y in corners))
                column = end
        for (red, green, blue, alpha), points in cells.items():
            builder = PathBuilder()
            for index in range(0, len(points), 4):
                builder.move_to(*points[index])
                for point in points[index + 1:index + 4]:
                    builder.line_to(*point)
                builder.close()
            items.append(Item(builder.build(), Color(red / step, green / step, blue / step), alpha / step, False, None, 1.0, 0.0,
                              "butt", "miter", 4.0, ()))
    return items
