"""
HarfBuzz access for shaping complex scripts.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .._constants import (
    CJK_START,
    COMPLEX_SCRIPT_START,
    EMOJI_END,
    EMOJI_JOINERS,
    EMOJI_START,
    LATIN_EXTENDED_ADDITIONAL,
)
from .._platform import missing
from ._bidi import visual_runs
from ._font_constants import KERNING_CACHE, KERNING_FEATURES, LIGATURE_FEATURES, LIGATURE_KEYWORDS
from ._font_match import axis_tag, variation_axes
from ._fonts import color_font
from ._outlines import glyph_outline

if TYPE_CHECKING:
    from ...model.pathdata import PathData

__all__ = ["ShapedGlyphs", "harfbuzz", "hb_font", "ligature_css", "ligature_features", "needs_shaping", "pair_kerning", "shape_ligatures", "shapes_script",
           "shape_run"]


@dataclass(frozen=True)
class ShapedGlyphs:
    """The shaped glyphs of one cluster: a colour font's (an emoji), which have no outline to trace, or a ligature.

    Attributes
    ----------
    text : str
        The cluster's characters, for search and copy.
    font : skia.Font
        The font at the text's size.
    glyphs : tuple of int
        Glyph ids, usually one for the whole cluster.
    offsets : tuple of (float, float)
        Origin of each glyph relative to the glyph box, in user units.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._shaping import ShapedGlyphs
    >>> ShapedGlyphs("x", font_for("x", "sans-serif", 16), (1,), ((0.0, 0.0),)).glyphs
    (1,)
    """

    text: str
    font: Any
    glyphs: tuple[int, ...]
    offsets: tuple[tuple[float, float], ...]

_HB_FONTS: dict[int, Any] = {}
_PAIRS: dict[tuple[int, str], tuple[float, float]] = {}


def harfbuzz() -> Any:
    """The ``uharfbuzz`` module, or None when it is not installed."""
    try:
        import uharfbuzz
    except ImportError:
        return None
    return uharfbuzz


def hb_font(typeface: Any) -> Any:
    """A HarfBuzz font reading *typeface*'s tables through skia, at its variation position (cached)."""
    key = typeface.uniqueID()
    if key not in _HB_FONTS:
        hb = harfbuzz()
        tables: dict[str, bytes] = {}

        def table(face: Any, tag: str, data: Any) -> bytes:
            raw = typeface.copyTableData(int.from_bytes(tag.encode("latin-1"), "big"))
            tables[tag] = bytes(raw) if raw is not None else b""
            return tables[tag]

        face = hb.Face.create_for_tables(table, None)
        shaper = hb.Font(face)
        position = {str(axis_tag(coordinate.axis)): coordinate.value
                    for coordinate in typeface.getVariationDesignPosition()} if variation_axes(typeface) else {}
        if position:
            shaper.set_variations(position)
        _HB_FONTS[key] = (shaper, face.upem, tables, table)
    return _HB_FONTS[key]


def pair_kerning(font: Any, pair: str) -> tuple[float, float]:
    """The kerning HarfBuzz puts on the advances of two neighbouring characters, in user units.

    Kerning (OpenType ``kern`` in ``GPOS`` or the legacy ``kern`` table) adjusts mostly the first
    advance and sometimes the second; both come back, at the font's size. Pairs the font draws as
    one glyph, and every pair without ``uharfbuzz``, are not kerned. Kept per face in font units.

    Parameters
    ----------
    font : skia.Font
        The font that draws both characters, at its size.
    pair : str
        The two characters.

    Returns
    -------
    (float, float)
        Change to the first and to the second character's advance.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._shaping import pair_kerning
    >>> font = font_for("A", "sans-serif", 100)
    >>> pair_kerning(font, "AV")[0] < 0 == pair_kerning(font, "AB")[0]
    True
    """
    typeface = font.getTypeface()
    key = (typeface.uniqueID(), pair)
    units = _PAIRS.get(key)
    if units is None:
        units = (0.0, 0.0)
        hb = harfbuzz()
        if hb is not None:
            shaper = hb_font(typeface)[0]
            buffer = hb.Buffer()
            buffer.add_str(pair)
            buffer.guess_segment_properties()
            hb.shape(shaper, buffer, KERNING_FEATURES)
            infos, positions = buffer.glyph_infos, buffer.glyph_positions
            if len(infos) == len(pair) == 2 and [info.cluster for info in infos] == [0, 1]:
                first, second = (float(position.x_advance - shaper.get_glyph_h_advance(info.codepoint))
                                 for info, position in zip(infos, positions, strict=True))
                units = (first, second)
        if len(_PAIRS) >= KERNING_CACHE:
            _PAIRS.clear()
        _PAIRS[key] = units
    if units == (0.0, 0.0):
        return units
    scale = font.getSize() / hb_font(typeface)[1]
    return units[0] * scale, units[1] * scale


def needs_shaping(text: str) -> bool:
    """Whether *text* needs a shaper: complex scripts (Hebrew, Arabic, Indic, Thai, ...) and emoji sequences.

    Always False without ``uharfbuzz``, so text then lays out glyph by glyph.
    """
    shaped = any(COMPLEX_SCRIPT_START <= ord(char) < LATIN_EXTENDED_ADDITIONAL
                 or CJK_START <= ord(char) < EMOJI_START or EMOJI_START <= ord(char) <= EMOJI_END
                 or char in EMOJI_JOINERS for char in text)
    return shaped and harfbuzz() is not None


def shapes_script(text: str) -> bool:
    """Whether *text* holds a complex script that is shaped as a run, emoji aside.

    Characters of a shaped run share the run's origin, their place being in their outlines.
    """
    return needs_shaping("".join(char for char in text
                                 if not (EMOJI_START <= ord(char) <= EMOJI_END or char in EMOJI_JOINERS)))


def shape_run(text: str, font: Any, *, rtl: bool | None = None) -> list[tuple[PathData, float, ShapedGlyphs | None]]:
    """Shape *text* with HarfBuzz into one ``(outline, advance, colour glyphs)`` per character.

    Mixed directions are resolved first: each piece of one direction (a number or a Latin word
    inside Hebrew, say) is shaped on its own and the pieces are placed in display order.

    The first character of each cluster carries its glyphs, already placed
    relative to the run's start; the last character carries the run's whole
    advance, so per-character layout code places the run as one piece. Glyphs
    of a colour font that have no outline (emoji) are returned as
    :class:`ShapedGlyphs` instead, to be drawn as real glyphs.

    Parameters
    ----------
    text : str
        One run in a single font.
    font : skia.Font
        The font that draws the run, at its size.
    rtl : bool, optional
        The paragraph direction (the ``direction`` property). Defaults to None, which takes the
        direction of the first strong character.

    Returns
    -------
    list of (PathData, float, ShapedGlyphs or None)
        Outline, advance and colour glyphs for each character of *text*.

    Raises
    ------
    ImportError
        If ``uharfbuzz`` (a dependency of svgwriter) is missing from the environment.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._shaping import needs_shaping, shape_run
    >>> needs_shaping("plain latin")
    False
    >>> [advance > 0 for _, advance, _ in shape_run("ab", font_for("a", "sans-serif", 16))]
    [False, True]
    """
    from ...model.pathdata import PathData
    from ...model.transform import Matrix

    hb = harfbuzz()
    if hb is None:
        raise missing("harfbuzz", "text shaping")
    shaper, units, _, _ = hb_font(font.getTypeface())
    colored = color_font(font.getTypeface())
    scale = font.getSize() / units
    outlines: dict[int, list[PathData]] = {}
    colors: dict[int, list[tuple[int, float, float]]] = {}
    pen = 0.0
    for start, stop, backwards in visual_runs(text, rtl):
        buffer = hb.Buffer()
        buffer.add_str(text[start:stop])
        buffer.guess_segment_properties()
        buffer.direction = "rtl" if backwards else "ltr"
        hb.shape(shaper, buffer, {})
        for info, position in zip(buffer.glyph_infos, buffer.glyph_positions, strict=True):
            x, y = pen + position.x_offset * scale, -position.y_offset * scale
            cluster = start + info.cluster
            glyph = glyph_outline(font, info.codepoint)
            if glyph is not None and (len(glyph) or not colored):
                outlines.setdefault(cluster, []).append(glyph.transformed(Matrix.translate(x, y)))
            elif colored:
                colors.setdefault(cluster, []).append((info.codepoint, x, y))
            pen += position.x_advance * scale
    starts = sorted({*outlines, *colors, len(text)})
    result: list[tuple[PathData, float, ShapedGlyphs | None]] = []
    for index in range(len(text)):
        parts = outlines.get(index, [])
        shape = sum(parts[1:], parts[0]) if parts else PathData()
        color = None
        cluster = text[index:next((start for start in starts if start > index), len(text))]
        if index in colors and cluster.strip():
            glyphs = colors[index]
            color = ShapedGlyphs(cluster, font, tuple(g for g, _, _ in glyphs), tuple((x, y) for _, x, y in glyphs))
        result.append((shape, pen if index == len(text) - 1 else 0.0, color))
    return result


def ligature_features(value: object) -> dict[str, bool] | None:
    """HarfBuzz features for a computed ``font-variant-ligatures``, or None when it draws no ligatures.

    ``normal`` turns on common and contextual ligatures; keywords then switch each kind on or off.
    An unset property (None) also gives None: text then lays out glyph by glyph, without ligatures.

    Parameters
    ----------
    value : object
        The computed value: a keyword, space-separated keywords, a list of them, or None.

    Returns
    -------
    dict of str to bool or None
        Feature switches when a ligature feature is on.

    Raises
    ------
    ValueError
        If a keyword is not a ``font-variant-ligatures`` keyword.

    Examples
    --------
    >>> from svgwriter._internal._typography._shaping import ligature_features
    >>> ligature_features("normal")["liga"], ligature_features(None), ligature_features("none")
    (True, None, None)
    >>> ligature_features("no-common-ligatures discretionary-ligatures")["dlig"]
    True
    """
    if value is None:
        return None
    features = dict(LIGATURE_FEATURES)
    for word in ligature_css(value).split():
        features.update(LIGATURE_KEYWORDS[word])
    return features if any(features.values()) else None


def ligature_css(value: object) -> str:
    """A ``font-variant-ligatures`` value as CSS text, its keywords checked.

    Parameters
    ----------
    value : object
        A keyword, space-separated keywords, or a list of them.

    Returns
    -------
    str
        The keywords separated by spaces.

    Raises
    ------
    ValueError
        If a keyword is not a ``font-variant-ligatures`` keyword.

    Examples
    --------
    >>> from svgwriter._internal._typography._shaping import ligature_css
    >>> ligature_css(["common-ligatures", "no-contextual"])
    'common-ligatures no-contextual'
    """
    words = (value if isinstance(value, str) else " ".join(map(str, value))).split()  # type: ignore[call-overload]
    for word in words:
        if word not in LIGATURE_KEYWORDS:
            raise ValueError(f"unknown font-variant-ligatures keyword {word!r}; expected one of "
                             f"{', '.join(LIGATURE_KEYWORDS)}")
    return " ".join(words)


def shape_ligatures(text: str, font: Any, features: dict[str, bool], *,
                    kerning: bool = True) -> list[tuple[PathData, float, ShapedGlyphs | None]] | None:
    """Shape *text* with ligature *features* into one ``(outline, advance, ligature)`` per character.

    Each cluster is placed on its own: its first character carries the cluster's
    outline and advance, and the characters a ligature joins after it carry
    nothing. A ligature's first character also gets its glyphs as
    :class:`ShapedGlyphs`, so real-text outputs (PDF) draw the ligature glyph.

    Parameters
    ----------
    text : str
        One run in a single font.
    font : skia.Font
        The font that draws the run, at its size.
    features : dict of str to bool
        HarfBuzz feature switches, from :func:`ligature_features`.
    kerning : bool, optional
        Apply the font's pair kerning. Defaults to True.

    Returns
    -------
    list of (PathData, float, ShapedGlyphs or None) or None
        Outline, advance and ligature glyphs for each character; None when no ligature forms
        (or without ``uharfbuzz``), so the text keeps its glyph-by-glyph layout.

    Examples
    --------
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> from svgwriter._internal._typography._shaping import ligature_features, shape_ligatures
    >>> shape_ligatures("ab", font_for("a", "sans-serif", 16), ligature_features("normal")) is None
    True
    """
    from ...model.pathdata import PathData
    from ...model.transform import Matrix

    hb = harfbuzz()
    if hb is None:
        return None
    shaper, units, _, _ = hb_font(font.getTypeface())
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(shaper, buffer, {**features, "kern": kerning})
    infos, positions = buffer.glyph_infos, buffer.glyph_positions
    clusters = sorted({info.cluster for info in infos})
    if len(clusters) == len(text):
        return None
    scale = font.getSize() / units
    glyphs: dict[int, list[tuple[int, float, float]]] = {}
    advances: dict[int, float] = {}
    for info, position in zip(infos, positions, strict=True):
        x = advances.get(info.cluster, 0.0) + position.x_offset * scale
        glyphs.setdefault(info.cluster, []).append((info.codepoint, x, -position.y_offset * scale))
        advances[info.cluster] = advances.get(info.cluster, 0.0) + position.x_advance * scale
    result: list[tuple[PathData, float, ShapedGlyphs | None]] = [(PathData(), 0.0, None)] * len(text)
    for start, stop in zip(clusters, [*clusters[1:], len(text)], strict=True):
        parts = [outline.transformed(Matrix.translate(x, y)) for gid, x, y in glyphs[start]
                 if (outline := glyph_outline(font, gid)) is not None]
        shape = sum(parts[1:], parts[0]) if parts else PathData()
        joined = ShapedGlyphs(text[start:stop], font, tuple(g for g, _, _ in glyphs[start]),
                              tuple((x, y) for _, x, y in glyphs[start])) if stop - start > 1 else None
        result[start] = (shape, advances[start], joined)
    return result
