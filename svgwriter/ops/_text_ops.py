"""
Text outlines and measurement from installed fonts, and color glyphs (emoji) drawn as shapes.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING, Any

from .._internal._backend import on_switch
from .._internal._constants import ANCHOR_SHIFT
from .._internal._presets import FONTS
from .._internal._typography._font_constants import KERNING_OFF
from .._internal._typography._fonts import font_for, resolve_font
from .._internal._typography._outlines import glyph_outline
from .._internal._typography._shaping import pair_kerning
from .._internal._typography._variations import Axes, font_axes
from ..model.pathdata.data import PathData
from ..model.transform.matrix import Matrix
from ._constants import DEFAULT_FAMILY, DEFAULT_FONT_SIZE, GLYPH_CACHE
from ._text import GlyphBox, color_glyph_items, color_group, emoji_layers, layout_glyphs

if TYPE_CHECKING:
    from ..types import (
        Anchor,
        FontKerning,
        FontStyle,
        FontVariantLigatures,
        FontVariations,
        FontWeight,
        OpticalSizing,
    )

__all__ = [
    "GlyphBox", "color_glyph_items", "color_group", "emoji_layers", "glyph_shape", "layout_glyphs", "text_outline",
    "text_width",
]


@lru_cache(maxsize=GLYPH_CACHE)
def glyph_shape(char: str, font_family: str, size: float, weight: FontWeight = "normal",
                italic: bool = False, language: str | None = None, axes: Axes = ()) -> tuple[PathData, float]:
    """Outline (origin on the baseline) and advance width of one character; cached.

    Parameters
    ----------
    char : str
        A single character.
    font_family : str
        Family name or comma-separated fallback list.
    size : float
        Font size in user units.
    font_weight : int or {"normal", "bold"}, optional
        Font weight. Defaults to "normal".
    font_style : {"normal", "italic", "oblique"}, optional
        Font style; ``"italic"`` and ``"oblique"`` use the slanted face. Defaults to "normal".
    language : str, optional
        BCP 47 language hint for font fallback. Defaults to None.
    axes : tuple of (str, float), optional
        Variation axis values by tag, sorted; axes the font lacks are ignored. Defaults to none.

    Returns
    -------
    (PathData, float)
        The glyph outline and its advance width.

    See Also
    --------
    layout_glyphs : Lay out a whole string.

    Examples
    --------
    >>> from svgwriter.ops._text_ops import glyph_shape
    >>> outline, advance = glyph_shape("A", "sans-serif", 16)
    >>> advance > 0
    True
    """
    font = font_for(char, font_family, size, weight, italic, language, axes)
    glyphs = font.textToGlyphs(char)
    if not len(glyphs):
        return PathData(), 0.0
    outline = glyph_outline(font, glyphs[0])
    return (outline if outline is not None else PathData()), float(font.getWidths(glyphs)[0])


FONTS.on_change(glyph_shape.cache_clear)
on_switch(glyph_shape.cache_clear)


def text_width(
    text: str,
    *,
    font_family: str = DEFAULT_FAMILY,
    font_size: float = DEFAULT_FONT_SIZE,
    font_weight: FontWeight = "normal",
    font_style: FontStyle = "normal",
    font_variation_settings: FontVariations | None = None,
    font_optical_sizing: OpticalSizing = "auto",
    font_kerning: FontKerning = "auto",
    font_variant_ligatures: FontVariantLigatures | None = None,
) -> float:
    """Advance width of *text* set in the given font.

    Parameters
    ----------
    text : str
        The characters to measure.
    font_family : str, optional
        Family name or comma-separated fallback list. Defaults to "sans-serif".
    font_size : float, optional
        Font size in user units. Defaults to 16.0.
    font_weight : int or {"normal", "bold"}, optional
        Font weight. Defaults to "normal".
    font_style : {"normal", "italic", "oblique"}, optional
        Font style; ``"italic"`` and ``"oblique"`` use the slanted face. Defaults to "normal".
    font_variation_settings : mapping of str to float or str, optional
        Variable font axis values, as the CSS property: ``{"wght": 650, "GRAD": 50}``. Defaults to None.
    font_optical_sizing : {"auto", "none"}, optional
        ``"auto"`` sets a font's ``opsz`` axis to the size. Defaults to "auto".
    font_kerning : {"auto", "normal", "none"}, optional
        ``"none"`` turns off the font's pair kerning, as the CSS property. Defaults to "auto".
    font_variant_ligatures : str or sequence of str, optional
        Ligatures to draw, as the CSS property: ``"normal"`` joins ``fi``, ``ffl`` and the like in
        fonts that have them. Defaults to None (none).

    Returns
    -------
    float
        Width in user units.

    See Also
    --------
    text_outline : The glyph outlines themselves.

    Examples
    --------
    >>> from svgwriter.ops import text_width
    >>> text_width("Hello") > text_width("Hi") > 0
    True
    >>> text_width("AV", font_size=100) < text_width("AV", font_size=100, font_kerning="none")
    True
    >>> text_width("office", font_variant_ligatures="normal") <= text_width("office")
    True
    """
    italic = font_style != "normal"
    if text.isascii() and font_variant_ligatures is None:
        axes = font_axes(font_variation_settings, font_optical_sizing, font_size)
        font = resolve_font(font_family, font_size, font_weight, italic, axes)
        kerned = 0.0 if font_kerning == KERNING_OFF else sum(
            sum(pair_kerning(font, text[index:index + 2])) for index in range(len(text) - 1))
        return float(font.measureText(text)) + kerned
    boxes = _laid_out(text, font_family, font_size, font_weight, italic, font_variation_settings,
                      font_optical_sizing, font_kerning, font_variant_ligatures)
    return float(boxes[-1].x + boxes[-1].advance - boxes[0].x) if boxes else 0.0


def _laid_out(text: str, font_family: str, size: float, weight: FontWeight, italic: bool,
              variations: FontVariations | None = None, optical_sizing: OpticalSizing = "auto",
              kerning: FontKerning = "auto", ligatures: FontVariantLigatures | None = None) -> list[Any]:
    """Glyph boxes from the full text engine (per-character font fallback and shaping included)."""
    from ..model.elements.text import Text

    element = Text(text, x=0, y=0, font_family=font_family, font_size=size, xml_space="preserve",
                   font_weight=None if weight == "normal" else weight, font_style="italic" if italic else None,
                   font_variation_settings=variations or None,
                   font_optical_sizing=None if optical_sizing == "auto" else optical_sizing,
                   font_variant_ligatures=ligatures)
    if kerning == KERNING_OFF:
        element.set("font-kerning", kerning)
    return element.glyph_boxes()


def text_outline(
    text: str,
    *,
    font_family: str = DEFAULT_FAMILY,
    font_size: float = DEFAULT_FONT_SIZE,
    x: float = 0.0,
    y: float = 0.0,
    text_anchor: Anchor = "start",
    font_weight: FontWeight = "normal",
    font_style: FontStyle = "normal",
    font_variation_settings: FontVariations | None = None,
    font_optical_sizing: OpticalSizing = "auto",
    font_kerning: FontKerning = "auto",
    font_variant_ligatures: FontVariantLigatures | None = None,
) -> PathData:
    """Glyph outlines of *text* as path data, baseline at ``(x, y)``.

    ``font_family`` may be a CSS-style list (``"Inter, Arial, sans-serif"``);
    the first installed family wins.

    Parameters
    ----------
    text : str
        The characters to outline.
    font_family : str, optional
        Family name or comma-separated fallback list. Defaults to "sans-serif".
    font_size : float, optional
        Font size in user units. Defaults to 16.0.
    x, y : float, optional
        Baseline position of the anchor point. Defaults to 0.0.
    text_anchor : {"start", "middle", "end"}, optional
        Horizontal alignment, as ``text-anchor``. Defaults to "start".
    font_weight : int or {"normal", "bold"}, optional
        Font weight. Defaults to "normal".
    font_style : {"normal", "italic", "oblique"}, optional
        Font style; ``"italic"`` and ``"oblique"`` use the slanted face. Defaults to "normal".
    font_variation_settings : mapping of str to float or str, optional
        Variable font axis values, as the CSS property. Defaults to None.
    font_optical_sizing : {"auto", "none"}, optional
        ``"auto"`` sets a font's ``opsz`` axis to the size. Defaults to "auto".
    font_kerning : {"auto", "normal", "none"}, optional
        ``"none"`` turns off the font's pair kerning, as the CSS property. Defaults to "auto".
    font_variant_ligatures : str or sequence of str, optional
        Ligatures to draw, as the CSS property: ``"normal"`` joins ``fi``, ``ffl`` and the like in
        fonts that have them. Defaults to None (none).

    Returns
    -------
    PathData
        The combined outline of all glyphs.

    See Also
    --------
    svgwriter.Text.to_path : A text element as a ``<path>``; ``svg.Path(text_outline(...))`` wraps this data.

    Examples
    --------
    >>> from svgwriter.ops import text_outline
    >>> len(text_outline("Hi", font_size=24)) > 0
    True
    >>> import svgwriter as svg
    >>> svg.Path(text_outline("Hi", font_size=24), fill="navy").tag
    'path'
    """
    boxes = _laid_out(text, font_family, font_size, font_weight, font_style != "normal", font_variation_settings,
                      font_optical_sizing, font_kerning, font_variant_ligatures)
    if not boxes:
        return PathData()
    width = boxes[-1].x + boxes[-1].advance - boxes[0].x
    shift = Matrix.translate(x - ANCHOR_SHIFT[text_anchor] * width, y)
    return sum((box.placed(color_glyphs=True) for box in boxes), PathData()).transformed(shift)

