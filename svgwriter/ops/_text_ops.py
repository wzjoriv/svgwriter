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
from ._constants import DEFAULT_FONT_SIZE, GLYPH_CACHE
from ._text import GlyphBox, color_glyph_items, color_group, emoji_layers, layout_glyphs

if TYPE_CHECKING:
    from ..model.theme.theme import Theme
    from ..types import (
        Anchor,
        FontKerning,
        FontStyle,
        FontVariantLigatures,
        FontVariations,
        FontWeight,
        LengthLike,
        OpticalSizing,
        RoleLike,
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
    role: RoleLike | None = None,
    theme: Theme | str | None = None,
    font_family: str | None = None,
    font_size: float | None = None,
    font_weight: FontWeight | None = None,
    font_style: FontStyle | None = None,
    font_variation_settings: FontVariations | None = None,
    font_optical_sizing: OpticalSizing = "auto",
    font_kerning: FontKerning = "auto",
    font_variant_ligatures: FontVariantLigatures | None = None,
    letter_spacing: LengthLike | None = None,
    word_spacing: LengthLike | None = None,
) -> float:
    """Advance width of *text* set in the given font.

    Parameters
    ----------
    text : str
        The characters to measure.
    role : str or Role, optional
        A theme role whose font sets the text (``"chart.tick"``): its family, size, weight and style, and the
        theme's body text font for what the role leaves unset. Defaults to None (no role).
    theme : Theme or str, optional
        The theme *role* resolves in, and whose ``fonts.family`` sets text without *role* or *font_family*.
        Defaults to None, the theme in effect (:meth:`Theme.current`).
    font_family : str, optional
        Family name or comma-separated fallback list. Defaults to None: the role's, else the theme's
        ``fonts.family``, as plain text draws in.
    font_size : float, optional
        Font size in user units. Defaults to None: the role's, else 16.0.
    font_weight : int or {"normal", "bold"}, optional
        Font weight. Defaults to None: the role's, else "normal".
    font_style : {"normal", "italic", "oblique"}, optional
        Font style; ``"italic"`` and ``"oblique"`` use the slanted face. Defaults to None: the role's, else
        "normal".
    font_variation_settings : mapping of str to float or str, optional
        Variable font axis values, as the CSS property: ``{"wght": 650, "GRAD": 50}``. Defaults to None.
    font_optical_sizing : {"auto", "none"}, optional
        ``"auto"`` sets a font's ``opsz`` axis to the size. Defaults to "auto".
    font_kerning : {"auto", "normal", "none"}, optional
        ``"none"`` turns off the font's pair kerning, as the CSS property. Defaults to "auto".
    font_variant_ligatures : str or sequence of str, optional
        Ligatures to draw, as the CSS property: ``"normal"`` joins ``fi``, ``ffl`` and the like in
        fonts that have them. Defaults to None (none).
    letter_spacing : float or str, optional
        Extra space between characters, as the CSS property: user units or a length such as ``"0.1em"``.
        Defaults to None (none).
    word_spacing : float or str, optional
        Extra space after each space character, as the CSS property. Defaults to None (none).

    Returns
    -------
    float
        Width in user units, from the start of the first character to the end of the last one's advance:
        the same as ``svg.Text(text, ...)`` with these properties lays out, spacing included.

    Raises
    ------
    ThemeError
        If the theme has no such role.

    See Also
    --------
    text_outline : The glyph outlines themselves.

    Notes
    -----
    The font arguments given win over the role's, so ``role="chart.tick", font_weight="bold"`` measures the
    tick font in bold.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops import text_width
    >>> text_width("Hello") > text_width("Hi") > 0
    True
    >>> text_width("AV", font_size=100) < text_width("AV", font_size=100, font_kerning="none")
    True
    >>> text_width("office", font_family="DejaVu Sans", font_variant_ligatures="normal") < text_width(
    ...     "office", font_family="DejaVu Sans")
    True
    >>> round(text_width("a b", letter_spacing=2, word_spacing=5) - text_width("a b"), 6)
    9.0
    >>> text_width("Sales", role="chart.title") > text_width("Sales", role="chart.tick")
    True
    >>> text_width("Sales", role="text", theme="paper") == text_width(
    ...     "Sales", font_family=str(svg.themes.get("paper").fonts.family), font_size=14)
    True
    """
    font_family, font_size, font_weight, font_style = _font(role, theme, font_family, font_size, font_weight,
                                                            font_style)
    italic = font_style != "normal"
    if text.isascii() and font_variant_ligatures is None and letter_spacing is None and word_spacing is None:
        axes = font_axes(font_variation_settings, font_optical_sizing, font_size)
        font = resolve_font(font_family, font_size, font_weight, italic, axes)
        kerned = 0.0 if font_kerning == KERNING_OFF else sum(
            sum(pair_kerning(font, text[index:index + 2])) for index in range(len(text) - 1))
        return float(font.measureText(text)) + kerned
    boxes = _laid_out(text, font_family, font_size, font_weight, italic, font_variation_settings,
                      font_optical_sizing, font_kerning, font_variant_ligatures, letter_spacing, word_spacing)
    return float(boxes[-1].x + boxes[-1].advance - boxes[0].x) if boxes else 0.0


def _font(role: RoleLike | None, theme: Theme | str | None, family: str | None, size: float | None,
          weight: FontWeight | None, style: FontStyle | None) -> tuple[str, float, FontWeight, FontStyle]:
    """The font to set text in: the arguments given, then *role*'s font in *theme*, then plain text's."""
    from ..model.theme.theme import Theme, role_font

    if role is None:
        if family is None:
            from ..model.theme.plain import theme_family

            family = theme_family(Theme.of(theme))
        return (family, DEFAULT_FONT_SIZE if size is None else size, "normal" if weight is None else weight,
                "normal" if style is None else style)
    found = role_font(Theme.of(theme), role)
    return (found[0] if family is None else family, found[1] if size is None else size,
            found[2] if weight is None else weight, found[3] if style is None else style)  # type: ignore[return-value]


def _laid_out(text: str, font_family: str, size: float, weight: FontWeight, italic: bool,
              variations: FontVariations | None = None, optical_sizing: OpticalSizing = "auto",
              kerning: FontKerning = "auto", ligatures: FontVariantLigatures | None = None,
              letter_spacing: LengthLike | None = None, word_spacing: LengthLike | None = None) -> list[Any]:
    """Glyph boxes from the full text engine (per-character font fallback and shaping included)."""
    from ..model.elements.text import Text

    element = Text(text, x=0, y=0, font_family=font_family, font_size=size, xml_space="preserve",
                   font_weight=None if weight == "normal" else weight, font_style="italic" if italic else None,
                   font_variation_settings=variations or None,
                   font_optical_sizing=None if optical_sizing == "auto" else optical_sizing,
                   font_variant_ligatures=ligatures, letter_spacing=letter_spacing, word_spacing=word_spacing)
    if kerning == KERNING_OFF:
        element.set("font-kerning", kerning)
    return element.glyph_boxes()


def text_outline(
    text: str,
    *,
    role: RoleLike | None = None,
    theme: Theme | str | None = None,
    font_family: str | None = None,
    font_size: float | None = None,
    x: float = 0.0,
    y: float = 0.0,
    text_anchor: Anchor = "start",
    font_weight: FontWeight | None = None,
    font_style: FontStyle | None = None,
    font_variation_settings: FontVariations | None = None,
    font_optical_sizing: OpticalSizing = "auto",
    font_kerning: FontKerning = "auto",
    font_variant_ligatures: FontVariantLigatures | None = None,
    letter_spacing: LengthLike | None = None,
    word_spacing: LengthLike | None = None,
) -> PathData:
    """Glyph outlines of *text* as path data, baseline at ``(x, y)``.

    ``font_family`` may be a CSS-style list (``"Inter, Arial, sans-serif"``);
    the first installed family wins.

    Parameters
    ----------
    text : str
        The characters to outline.
    role : str or Role, optional
        A theme role whose font sets the text, as :func:`text_width` reads it. Defaults to None (no role).
    theme : Theme or str, optional
        The theme *role* resolves in, and whose ``fonts.family`` sets text without *role* or *font_family*.
        Defaults to None, the theme in effect.
    font_family : str, optional
        Family name or comma-separated fallback list. Defaults to None: the role's, else the theme's
        ``fonts.family``, as plain text draws in.
    font_size : float, optional
        Font size in user units. Defaults to None: the role's, else 16.0.
    x, y : float, optional
        Baseline position of the anchor point. Defaults to 0.0.
    text_anchor : {"start", "middle", "end"}, optional
        Horizontal alignment, as ``text-anchor``. Defaults to "start".
    font_weight : int or {"normal", "bold"}, optional
        Font weight. Defaults to None: the role's, else "normal".
    font_style : {"normal", "italic", "oblique"}, optional
        Font style; ``"italic"`` and ``"oblique"`` use the slanted face. Defaults to None: the role's, else
        "normal".
    font_variation_settings : mapping of str to float or str, optional
        Variable font axis values, as the CSS property. Defaults to None.
    font_optical_sizing : {"auto", "none"}, optional
        ``"auto"`` sets a font's ``opsz`` axis to the size. Defaults to "auto".
    font_kerning : {"auto", "normal", "none"}, optional
        ``"none"`` turns off the font's pair kerning, as the CSS property. Defaults to "auto".
    font_variant_ligatures : str or sequence of str, optional
        Ligatures to draw, as the CSS property: ``"normal"`` joins ``fi``, ``ffl`` and the like in
        fonts that have them. Defaults to None (none).
    letter_spacing : float or str, optional
        Extra space between characters, as the CSS property: user units or a length such as ``"0.1em"``.
        Defaults to None (none).
    word_spacing : float or str, optional
        Extra space after each space character, as the CSS property. Defaults to None (none).

    Returns
    -------
    PathData
        The combined outline of all glyphs.

    Raises
    ------
    ThemeError
        If the theme has no such role.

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
    >>> text_outline("Hi", role="title").bbox.height > text_outline("Hi", role="chart.tick").bbox.height
    True
    >>> text_outline("Hi", letter_spacing=10).bbox.width > text_outline("Hi").bbox.width
    True
    """
    font_family, font_size, font_weight, font_style = _font(role, theme, font_family, font_size, font_weight,
                                                            font_style)
    boxes = _laid_out(text, font_family, font_size, font_weight, font_style != "normal", font_variation_settings,
                      font_optical_sizing, font_kerning, font_variant_ligatures, letter_spacing, word_spacing)
    if not boxes:
        return PathData()
    width = boxes[-1].x + boxes[-1].advance - boxes[0].x
    shift = Matrix.translate(x - ANCHOR_SHIFT[text_anchor] * width, y)
    return sum((box.placed(color_glyphs=True) for box in boxes), PathData()).transformed(shift)

