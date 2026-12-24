"""
Font resolution: registered faces, generic families and system fallbacks.
"""

from __future__ import annotations

import difflib
import warnings
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from .._backend import lazy_backend
from .._constants import (
    BOLD_WEIGHT,
    COLOR_GLYPH_TABLES,
    DEFAULT_FAMILY,
    DEFAULT_FONT_SIZE,
    EMOJI_JOINERS,
    EMOJI_MODIFIERS,
    EMOJI_PRESENTATION,
    EMOJI_PROBE,
    EMOJI_SCRIPT,
    FONT_CACHE,
    FONT_SIZE_KEYWORDS,
    FONT_WEIGHTS,
    GENERIC_FAMILIES,
    GLYPH_CACHE,
    NORMAL_WEIGHT,
    NORMAL_WIDTH,
    PERCENT,
    SUGGESTIONS,
)
from .._platform import fallback_families, generic_candidates, metric_aliases, scans_fallback
from .._presets import FONTS
from ._embedded import document_faces
from ._emoji_font import fallback_emoji
from ._font_match import FaceStyle, instance, layout_font, match_rank, static_font
from ._variations import Axes, varied

if TYPE_CHECKING:
    from collections.abc import Callable

    import skia as sk

    from ...types import FontWeight
else:
    sk = lazy_backend(globals(), "measuring text")

__all__ = ["cluster_font", "color_font", "family_list", "font_for", "font_key", "font_size", "font_weight", "registered_face", "resolve_font", "weight_value"]


def font_weight(value: object) -> int:
    """A ``font-weight`` value (keyword or number) as a number."""
    text = str(value).strip()
    return FONT_WEIGHTS.get(text, int(text) if text.isdigit() else FONT_WEIGHTS["normal"])


def font_size(value: object) -> float:
    """A ``font-size`` value (keyword, length or percentage of the default) in user units."""
    from ...model.units.lengths import Length, Unit

    text = str(value).strip()
    if text in FONT_SIZE_KEYWORDS:
        return FONT_SIZE_KEYWORDS[text]
    try:
        size = Length.from_string(value)
    except ValueError:
        return DEFAULT_FONT_SIZE
    return size.value * DEFAULT_FONT_SIZE / PERCENT if size.unit is Unit.PERCENT else size.to_user_units()


def weight_value(value: FontWeight) -> int:
    """A CSS font weight as a number."""
    if value == "normal":
        return NORMAL_WEIGHT
    if value == "bold":
        return BOLD_WEIGHT
    return int(value)


_COLOR_FACES: dict[int, bool] = {}


def color_font(typeface: Any) -> bool:
    """Whether *typeface* draws glyphs in color (COLR, sbix, CBDT or SVG tables), as emoji fonts do."""
    key = typeface.uniqueID()
    if key not in _COLOR_FACES:
        _COLOR_FACES[key] = any(typeface.copyTableData(int.from_bytes(tag.encode("latin-1"), "big")) is not None
                                for tag in COLOR_GLYPH_TABLES)
    return _COLOR_FACES[key]


def registered_face(family: str, weight: int, italic: bool) -> Any:
    """The registered typeface of *family* that CSS font matching picks for the weight and slant, if any.

    Variable faces come back set to the requested weight.
    """
    faces: list[tuple[Any, FaceStyle]] = document_faces().families.get(family.lower()) or FONTS.faces(family)
    if not faces:
        return None
    style = "italic" if italic else "normal"
    typeface, face = min(faces, key=lambda entry: match_rank(entry[1], weight, style))
    return instance(typeface, face, weight, style)


def resolve_font(font_family: str, size: float, weight: FontWeight, italic: bool, axes: Axes = ()) -> Any:
    """The font for a family list, size, weight, slant and axis values (static while writing PDF).

    See :func:`_resolve_font`.
    """
    return static_font(_resolve_font(font_family, size, weight, italic, axes, document_faces().key))


@lru_cache(maxsize=FONT_CACHE)
def _resolve_font(font_family: str, size: float, weight: FontWeight, italic: bool, axes: Axes = (),
                  scope: tuple[str, ...] = ()) -> Any:
    """The skia font for a CSS family list, weight, slant and axis values; warns when the family is missing.

    *scope* names the document faces in use, so fonts of one document are not cached for another.
    """
    return varied(_family_font(font_family, size, weight, italic), axes)


def _family_font(font_family: str, size: float, weight: FontWeight, italic: bool) -> Any:
    """The skia font for a CSS family list, weight and slant; warns when the family is missing.

    The first family of the list that is registered or installed draws, as in CSS; a registered family wins
    over an installed one of the same name.
    """
    families = family_list(font_family)
    for family in families or [DEFAULT_FAMILY]:
        typeface = _listed_face(family, weight_value(weight), italic)
        if typeface is not None:
            return layout_font(typeface, size)
    slant = sk.FontStyle.kItalic_Slant if italic else sk.FontStyle.kUpright_Slant
    typeface = sk.Typeface(families[-1], sk.FontStyle(weight_value(weight), NORMAL_WIDTH, slant))
    warnings.warn(f"font {font_family!r} not found{_font_hint(families)}; using {typeface.getFamilyName()!r}",
                  stacklevel=4)
    return layout_font(typeface, size)


def family_list(font_family: str) -> list[str]:
    """The family names of a CSS ``font-family`` list, unquoted, in order.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import family_list
    >>> family_list("Inter, 'Segoe UI', sans-serif")
    ['Inter', 'Segoe UI', 'sans-serif']
    """
    return [name.strip().strip("'\"") for name in font_family.split(",") if name.strip()]


def _listed_face(family: str, weight: int, italic: bool) -> Any:
    """The typeface one family of a list names, registered or installed (a generic family always), else None.

    A named family that is not installed takes an installed :func:`metric_aliases` stand-in, as viewers do.
    """
    face = registered_face(family, weight, italic)
    if face is not None:
        return face
    slant = sk.FontStyle.kItalic_Slant if italic else sk.FontStyle.kUpright_Slant
    style = sk.FontStyle(weight, NORMAL_WIDTH, slant)
    for concrete in generic_candidates(family):
        match = sk.Typeface(concrete, style)
        if match.getFamilyName().lower() == concrete.lower():
            return match
    candidate = sk.Typeface(family, style)
    if family.lower() in GENERIC_FAMILIES or candidate.getFamilyName().lower() == family.lower():
        return candidate
    for alias in metric_aliases(family):
        match = sk.Typeface(alias, style)
        if match.getFamilyName().lower() == alias.lower():
            return match
    return None


def _font_hint(families: list[str]) -> str:
    """`` (did you mean 'Roboto'?)`` for the first of *families* close to a registered or installed font."""
    manager = sk.FontMgr.RefDefault()
    known = [*FONTS.list(), *(manager.getFamilyName(index) for index in range(manager.countFamilies()))]
    lowered = {name.lower(): name for name in known}
    for family in families:
        close = difflib.get_close_matches(family.lower(), list(lowered), n=SUGGESTIONS)
        if close:
            return f" (did you mean {' or '.join(repr(lowered[name]) for name in close)}?)"
    return ""


def font_for(char: str, font_family: str, size: float, weight: FontWeight = "normal", italic: bool = False,
             language: str | None = None, axes: Axes = ()) -> Any:
    """The font for *char* (static while writing PDF); see :func:`_font_for`."""
    return static_font(_font_for(char, font_family, size, weight, italic, language, axes, document_faces().key))


@lru_cache(maxsize=GLYPH_CACHE)
def _font_for(char: str, font_family: str, size: float, weight: FontWeight = "normal", italic: bool = False,
             language: str | None = None, axes: Axes = (), scope: tuple[str, ...] = ()) -> Any:
    """The font for *char*: the first family of the list that has the glyph, else a system font that does.

    Like a browser, layout falls back per character, first through the later families of the list (so a
    registered emoji or symbol font listed after a text font draws its characters), then to a system font,
    so Devanagari, Bengali, CJK and other scripts render even when the chosen families lack them.

    Parameters
    ----------
    char : str
        The character (first code point is used).
    font_family : str
        CSS font family list.
    size : float
        Font size in user units.
    weight : {"normal", "bold"} or int, optional
        Font weight. Defaults to "normal".
    italic : bool, optional
        Prefer an italic face. Defaults to False.
    language : str, optional
        BCP 47 language hint (``"zh"``, ``"ja"``, ...) for choosing among fonts
        that cover the character. Defaults to None.
    axes : tuple of (str, float), optional
        Variation axis values by tag (``font-variation-settings`` and optical sizing); axes a
        font lacks are ignored. Defaults to none.
    scope : tuple of str, optional
        Key of the document faces in use, keeping the cache per document. Defaults to none.

    Returns
    -------
    skia.Font
        A font that can draw *char*, or the requested one when nothing can.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> font_for("A", "sans-serif", 16).getSize()
    16.0
    """
    font = resolve_font(font_family, size, weight, italic, axes)
    if not char:
        return font
    code = ord(char[0])
    slant = sk.FontStyle.kItalic_Slant if italic else sk.FontStyle.kUpright_Slant
    style = sk.FontStyle(weight_value(weight), NORMAL_WIDTH, slant)
    if font.unicharToGlyph(code):
        emoji = _color_emoji(code, style) if _plain_emoji(code, font, font_family) else None
        return font if emoji is None else varied(layout_font(emoji, size), axes)
    for family in family_list(font_family)[1:]:
        face = _listed_face(family, weight_value(weight), italic)
        if face is not None and sk.Font(face).unicharToGlyph(code):
            return varied(layout_font(face, size), axes)
    emoji = _color_emoji(code, style) if _emoji_presentation(code) else None
    if emoji is not None:
        return varied(layout_font(emoji, size), axes)
    if scans_fallback():
        name = _scanned_family(code, weight_value(weight), italic)
    else:
        family = font.getTypeface().getFamilyName()
        hints = [language] if language else []
        match = sk.FontMgr.RefDefault().matchFamilyStyleCharacter(family, style, hints, code)
        name = match.getFamilyName() if match is not None else None
    if name is None:
        return fallback_emoji(char, size) or font
    return varied(layout_font(sk.Typeface(name, style), size), axes)


def _plain_emoji(code: int, font: Any, font_family: str) -> bool:
    """Whether *font*, which the system or a generic family picked, draws the emoji *code* without color.

    A family named in the list keeps its own glyph; only a font nobody asked for by name gives way to the
    color emoji font, as in browsers (Linux text fonts such as DejaVu Sans have plain smileys).
    """
    if not _emoji_presentation(code) or color_font(font.getTypeface()):
        return False
    first = family_list(font_family)[:1] or [DEFAULT_FAMILY]
    return first[0].lower() in GENERIC_FAMILIES or font.getTypeface().getFamilyName().lower() != first[0].lower()


def _emoji_presentation(code: int) -> bool:
    return any(low <= code <= high for low, high in EMOJI_PRESENTATION)


def _color_emoji(code: int, style: Any) -> Any:
    """The installed color emoji typeface that draws *code*, or None."""
    if scans_fallback():
        return None
    match = sk.FontMgr.RefDefault().matchFamilyStyleCharacter("", style, [EMOJI_SCRIPT], code)
    if match is None:
        return None
    typeface = sk.Typeface(match.getFamilyName(), style)    # the match itself cannot be held
    return typeface if color_font(typeface) and sk.Font(typeface).unicharToGlyph(code) else None


@lru_cache(maxsize=GLYPH_CACHE)
def _scanned_family(code: int, weight: int, italic: bool) -> str | None:
    """The first installed family with a glyph for *code*: common macOS fallbacks first, then all families.

    skia-python's character matching crashes on macOS, so fallback there searches the families itself.
    """
    manager = sk.FontMgr.RefDefault()
    slant = sk.FontStyle.kItalic_Slant if italic else sk.FontStyle.kUpright_Slant
    style = sk.FontStyle(weight, NORMAL_WIDTH, slant)
    installed = [manager.getFamilyName(index) for index in range(manager.countFamilies())]
    for name in dict.fromkeys([*fallback_families(), *installed]):
        typeface = sk.Typeface(name, style)
        if typeface.getFamilyName().lower() == name.lower() and sk.Font(typeface).unicharToGlyph(code):
            return name
    return None


def cluster_font(cluster: str, font_family: str, size: float, weight: FontWeight = "normal", italic: bool = False,
                 language: str | None = None, axes: Axes = ()) -> Any:
    """The font for one grapheme cluster: like :func:`font_for`, but an emoji sequence picks the emoji font.

    A cluster that asks for emoji presentation (variation selector 16, keycap, ZWJ or skin tone) is
    drawn from the color emoji font when that font has its first character, so ``"1\ufe0f\u20e3"``
    is a keycap rather than a digit. Without an installed color emoji font, the downloaded open-license
    one (``svg.fonts.emoji_font()``) draws it when it is in the cache.

    Parameters
    ----------
    cluster : str
        One user-perceived character, possibly several code points.
    font_family : str
        CSS font family list.
    size : float
        Font size in user units.
    weight : {"normal", "bold"} or int, optional
        Font weight. Defaults to "normal".
    italic : bool, optional
        Prefer an italic face. Defaults to False.
    language : str, optional
        BCP 47 language hint. Defaults to None.
    axes : tuple of (str, float), optional
        Variation axis values by tag. Defaults to none.

    Returns
    -------
    skia.Font
        The font that draws the cluster.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import cluster_font
    >>> cluster_font("A", "sans-serif", 16).getSize()
    16.0
    """
    font = font_for(cluster[:1], font_family, size, weight, italic, language, axes)
    if not any(char in EMOJI_JOINERS or EMOJI_MODIFIERS[0] <= ord(char) <= EMOJI_MODIFIERS[1] for char in cluster[1:]):
        return font
    emoji = font_for(EMOJI_PROBE, font_family, size, weight, italic, language, axes)
    if color_font(emoji.getTypeface()) and emoji.unicharToGlyph(ord(cluster[0])):
        return emoji
    return fallback_emoji(cluster, size) or font


resolve_font.cache_clear = _resolve_font.cache_clear  # type: ignore[attr-defined]
font_for.cache_clear = _font_for.cache_clear  # type: ignore[attr-defined]
FONTS.on_change(_resolve_font.cache_clear)
FONTS.on_change(_font_for.cache_clear)


def font_key(source: Any, rules: list[Any], plain: Callable[[Any], str] | None = None) -> tuple[Any, ...]:
    """``(family, size, weight, italic, language, axes)`` of a text element: everything that picks its glyphs.

    Parameters
    ----------
    source : Element
        A ``<text>`` or ``<tspan>``.
    rules : list of Rule
        Style sheet rules of its tree.
    plain : callable, optional
        Gives the family of *source* when nothing sets one (the theme's, see
        :func:`~svgwriter.model.theme.plain.plain_family`). Defaults to None, ``sans-serif``.

    Returns
    -------
    tuple
        The arguments :func:`cluster_font` takes after the cluster.

    Examples
    --------
    >>> import svgwriter as svg
    >>> font_key(svg.Text("a", font_size=12), [])[:4]
    ('sans-serif', 12.0, 400, False)
    """
    from ...model.attributes.cascade import computed
    from .._constants import DEFAULT_FONT_SIZE
    from ._variations import run_axes

    size = font_size(computed(source, "font-size", DEFAULT_FONT_SIZE, rules))
    language = None
    node = source
    while node is not None and language is None:
        language = node.get("xml:lang") or node.get("lang") or None
        node = node.parent
    family = computed(source, "font-family", None, rules)
    if family is None:
        family = DEFAULT_FAMILY if plain is None else plain(source)
    return (str(family), size,
            font_weight(computed(source, "font-weight", "normal", rules)),
            str(computed(source, "font-style", "", rules)) in ("italic", "oblique"),
            None if language is None else str(language), run_axes(source, size, rules))
