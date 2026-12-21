"""
Draw ``<text>`` as real glyphs on a skia canvas, so PDF output keeps selectable, searchable text.

Skia's SVG renderer draws no text, so rasters use glyph outlines. A PDF canvas can hold real text
with an embedded font subset, so text whose paint and effects the PDF can reproduce exactly is kept
as a ``<text>`` leaf and drawn here in z-order, like an image. Characters that need a shaper
(Devanagari, Arabic, ...) or have no glyph in any font are drawn as outlines inside the same text.
Color glyphs (emoji) have no outlines, so every canvas, rasters included, draws them here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._internal._backend import lazy_backend
from ..._internal._render._rendering import native_text
from ...model.transform.matrix import Matrix
from .._constants import (
    DEFAULT_FONT_SIZE,
    LIGATURE_FORMS,
    MISSING_GLYPH,
    POSITION_TOLERANCE,
    SEARCHABLE_ALPHA,
)

if TYPE_CHECKING:
    import skia
    import skia as sk

    from ...model.color.color import Color
    from ...model.elements.core import Element
    from ...model.elements.text import Text
else:
    sk = lazy_backend(globals(), "raster output")

__all__ = ["draw_text", "native_text"]


def draw_text(canvas: skia.Canvas, text: Text, root: Element, view: Matrix, *, only_color: bool = False,
              searchable: bool = False) -> None:
    """Paint *text* as glyph runs with its transforms, clips, opacity, fill and stroke.

    Parameters
    ----------
    canvas : skia.Canvas
        Destination canvas.
    text : Text
        A ``<text>`` element accepted by :func:`native_text`, or any text with *only_color*.
    root : Element
        The tree being rendered; ancestors up to *root* contribute transforms, clips and opacity.
    view : Matrix
        Maps *root*'s parent coordinates to canvas user units.
    only_color : bool, optional
        Draw only the color glyphs (emoji); the rest of the text is drawn as outlines elsewhere.
        Defaults to False.
    searchable : bool, optional
        Under each emoji made of several code points, write its characters invisibly, so a PDF
        copies them (the single shaped glyph maps to no text). Defaults to False.

    See Also
    --------
    native_text : Which texts can be drawn this way.

    Examples
    --------
    >>> import skia
    >>> import svgwriter as svg
    >>> from svgwriter.ops._raster._native_text import draw_text
    >>> surface = skia.Surface(40, 20)
    >>> text = svg.Text("hi", x=0, y=15)
    >>> draw_text(surface.getCanvas(), text, text, svg.Matrix())
    """
    from ..._internal._render._layers import ancestry
    from ..._internal._tree import clip_outline
    from ...model.elements import Transformable
    from .._skia import to_skia
    from ._layers import _chain, skia_matrix

    _, opacity = ancestry(text, root)
    canvas.save()
    canvas.concat(skia_matrix(view))
    for node in _chain(text, root):
        if isinstance(node, Transformable):
            canvas.concat(skia_matrix(node.matrix))
        clip = clip_outline(node)
        if clip is not None:
            canvas.clipPath(to_skia(clip), doAntiAlias=True)
    pending: list[tuple[Any, Any, skia.RSXform]] = []
    joined = 0
    for box in text.glyph_boxes():
        if box.color is not None:
            _flush(canvas, pending, opacity)
            _draw_color(canvas, box, opacity, searchable)
            continue
        if box.ligature is not None:
            joined = len(box.ligature.text) - 1
            if not only_color:
                _flush(canvas, pending, opacity)
                _draw_ligature(canvas, box, opacity, searchable)
            continue
        if joined:
            joined -= 1
            continue
        if only_color or not box.char.strip():
            continue
        glyph_font = _glyph_font(box)
        if glyph_font is None:
            _flush(canvas, pending, opacity)
            if len(box.outline):
                fill, stroke = _paints(box.source, opacity)
                for paint in (fill, stroke):
                    if paint is not None:
                        canvas.drawPath(to_skia(box.placed()), paint)
            continue
        if pending and (pending[-1][0].source is not box.source or not _same(pending[-1][1], glyph_font)):
            _flush(canvas, pending, opacity)
        turn = Matrix.rotate(box.angle)
        pending.append((box, glyph_font, sk.RSXform(turn.a, turn.b, box.x, box.y)))
    _flush(canvas, pending, opacity)
    canvas.restore()


def _draw_color(canvas: skia.Canvas, box: Any, opacity: float, searchable: bool) -> None:
    """Draw the color glyphs of *box* at its place and angle; only the fill's opacity applies to them."""
    from ..._internal._flat._flatten import _number
    from ..._internal._flat._paints import _paint
    from ..._internal._typography._emoji import draw_glyphs

    if _paint(box.source, "fill", "black", []) is None:
        return
    group = opacity * _number(box.source, "opacity", 1.0, []) if box.source.tag != "text" else opacity
    paint = _solid_alpha(group * _number(box.source, "fill-opacity", 1.0, []))
    place = Matrix.translate(box.x, box.y) @ Matrix.rotate(box.angle)
    color = box.color
    if searchable and not set(color.glyphs) <= set(color.font.textToGlyphs(color.text)):
        _hidden_text(canvas, color, place, paint.getAlphaf() * SEARCHABLE_ALPHA)
    draw_glyphs(canvas, color.font, color.glyphs, color.offsets, place, paint)


def _draw_ligature(canvas: skia.Canvas, box: Any, opacity: float, searchable: bool) -> None:
    """Draw the ligature glyph of *box* as real text, its outline stroked over it.

    A ligature glyph without a presentation form (``ﬁ``) maps to no characters in the PDF, so with
    *searchable* the joined characters are written under it at almost no opacity, for copy and search.
    """
    from ..._internal._typography._emoji import draw_glyphs
    from .._skia import to_skia

    ligature = box.ligature
    place = Matrix.translate(box.x, box.y) @ Matrix.rotate(box.angle)
    fill, stroke = _paints(box.source, opacity)
    if fill is not None:
        if searchable and not _copies(ligature):
            _hidden_text(canvas, ligature, place, fill.getAlphaf() * SEARCHABLE_ALPHA)
        draw_glyphs(canvas, ligature.font, ligature.glyphs, ligature.offsets, place, fill)
    if stroke is not None:
        canvas.drawPath(to_skia(box.placed()), stroke)


def _copies(ligature: Any) -> bool:
    """Whether the font maps a Latin ligature presentation form to *ligature*'s glyph, so a PDF copies it."""
    import unicodedata

    forms = [chr(code) for code in LIGATURE_FORMS if unicodedata.normalize("NFKC", chr(code)) == ligature.text]
    return any(tuple(ligature.font.textToGlyphs(form)) == ligature.glyphs for form in forms)


def _hidden_text(canvas: skia.Canvas, color: Any, place: Matrix, alpha: float) -> None:
    """The characters of an emoji, shrunk side by side into its width at almost no opacity, for text extraction.

    The single shaped glyph of a skin-tone, keycap or ZWJ emoji maps to no characters in the PDF.
    """
    from ..._internal._typography._emoji import draw_glyphs

    glyphs = list(color.font.textToGlyphs(color.text))
    small = color.font.makeWithSize(color.font.getSize() / len(glyphs))
    step = sum(color.font.getWidths(list(color.glyphs))) / len(glyphs)
    dx, dy = color.offsets[0]
    draw_glyphs(canvas, small, glyphs, [(dx + step * i, dy) for i in range(len(glyphs))], place, _solid_alpha(alpha))


def _solid_alpha(alpha: float) -> skia.Paint:
    paint = sk.Paint(AntiAlias=True)
    paint.setColor4f(sk.Color4f(0.0, 0.0, 0.0, alpha))
    return paint


def _glyph_font(box: Any) -> Any:
    """The skia font that draws *box* as one glyph, or None when it must be an outline."""
    from ..._internal._typography._fonts import font_for, font_size, font_weight
    from ..._internal._typography._shaping import needs_shaping
    from ..._internal._typography._variations import run_axes
    from ...model.attributes.cascade import computed

    if needs_shaping(box.char) or box.source is None:
        return None
    family = str(computed(box.source, "font-family", "sans-serif", []))
    size = font_size(computed(box.source, "font-size", DEFAULT_FONT_SIZE, []))
    weight = font_weight(computed(box.source, "font-weight", "normal", []))
    italic = str(computed(box.source, "font-style", "", [])) in ("italic", "oblique")
    font = font_for(box.char, family, size, weight, italic, None, run_axes(box.source, size, []))
    if font is None or font.textToGlyphs(box.char)[:1] in ([], [MISSING_GLYPH]):
        return None
    return font


def _same(first: Any, second: Any) -> bool:
    a, b = first.getTypeface(), second.getTypeface()
    style_a, style_b = a.fontStyle(), b.fontStyle()
    return (a.getFamilyName() == b.getFamilyName()
            and (style_a.weight(), style_a.width(), style_a.slant()) == (style_b.weight(), style_b.width(), style_b.slant())
            and first.getSize() == second.getSize() and first.isEmbolden() == second.isEmbolden()
            and first.getSkewX() == second.getSkewX())


def _flush(canvas: skia.Canvas, pending: list[tuple[Any, Any, skia.RSXform]], opacity: float) -> None:
    """Draw the collected characters as one text blob and empty *pending*.

    The fill is real text; a stroke is drawn over it from the glyph outlines, so the text is written
    once and copies cleanly.
    """
    from .._skia import to_skia

    if not pending:
        return
    boxes, font = [item[0] for item in pending], pending[0][1]
    fill, stroke = _paints(boxes[0].source, opacity)
    chars = "".join(box.char for box in boxes)
    if fill is not None:
        if _natural(boxes, font):
            # Natural advances: one string, which a PDF writes as a single show operator.
            canvas.drawString(chars, boxes[0].x, boxes[0].y, font, fill)
        else:
            blob = sk.TextBlob.MakeFromRSXform(chars, [item[2] for item in pending], font)
            if blob is not None:
                canvas.drawTextBlob(blob, 0, 0, fill)
    if stroke is not None:
        for box in boxes:
            canvas.drawPath(to_skia(box.placed()), stroke)
    pending.clear()


def _natural(boxes: list[Any], font: Any) -> bool:
    """Whether *boxes* sit on one unrotated baseline, each where the font's own advances put it."""
    if any(box.angle != 0 or box.y != boxes[0].y for box in boxes):
        return False
    widths = font.getWidths(font.textToGlyphs("".join(box.char for box in boxes)))
    if len(widths) != len(boxes):
        return False
    pen = boxes[0].x
    for box, width in zip(boxes, widths, strict=True):
        if abs(box.x - pen) > POSITION_TOLERANCE:
            return False
        pen += width
    return True


def _paints(source: Element, opacity: float) -> tuple[skia.Paint | None, skia.Paint | None]:
    """Fill and stroke paints for *source* (None where it is unpainted)."""
    from ..._internal._flat._flatten import _number
    from ..._internal._flat._paints import _paint
    from ...model.attributes.cascade import computed

    fill_paint = stroke_paint = None
    group = opacity * _number(source, "opacity", 1.0, []) if source.tag != "text" else opacity
    fill = _paint(source, "fill", "black", [])
    if fill is not None:
        fill_paint = _solid(fill, group * _number(source, "fill-opacity", 1.0, []))
    stroke = _paint(source, "stroke", "none", [])
    width = _number(source, "stroke-width", 1.0, [])
    if stroke is not None and width > 0:
        paint = _solid(stroke, group * _number(source, "stroke-opacity", 1.0, []))
        paint.setStyle(sk.Paint.kStroke_Style)
        paint.setStrokeWidth(width)
        join = str(computed(source, "stroke-linejoin", "miter", []))
        paint.setStrokeJoin({"round": sk.Paint.kRound_Join, "bevel": sk.Paint.kBevel_Join}.get(
            join, sk.Paint.kMiter_Join))
        stroke_paint = paint
    return fill_paint, stroke_paint


def _solid(color: Color, alpha: float) -> skia.Paint:
    from ..._internal._color._sentinels import active_table

    red, green, blue, own = color.rgba
    table = active_table() if color._space.device else None
    if table is not None:
        red, green, blue = table.rgb(color)
    paint = sk.Paint(AntiAlias=True)
    paint.setColor4f(sk.Color4f(red, green, blue, own * alpha))
    return paint
