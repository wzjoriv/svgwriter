"""
Text layout across ``<text>`` and nested ``<tspan>`` runs, following SVG 1.1's text rules.
"""

from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ...._internal._typography._fonts import font_key, font_size
from ...attributes.cascade import computed
from ...attributes.rules import Rule, rules_of
from ...units.lengths import Length, Unit
from ._constants import (
    BASELINE,
    BASELINE_SHIFTS,
    DEFAULT_FONT_SIZE,
    NORMAL_SPACING,
    PERCENT,
    POSITION_NAMES,
    QUARTER_TURN,
    VERTICAL_ASCENT,
    VERTICAL_CENTER,
    VERTICAL_MODES,
    WHITESPACE_DEFAULT,
    WHITESPACE_PRESERVE,
    WORD_SEPARATOR,
)

if TYPE_CHECKING:
    from ....ops._text_ops import GlyphBox
    from ..core import Element

__all__ = ["Char", "collect", "layout", "number_list"]


@dataclass
class Char:
    """One rendered character with the chain of elements it sits in (innermost first).

    Parameters
    ----------
    char : str
        The character after whitespace handling.
    chain : tuple of Element
        The element holding the character followed by its ancestors up to the text.
    child : int
        Index of the character data within the innermost element's children.
    offset : int
        Index of the character within that string.
    local : dict of int to int
        For each element in the chain (keyed by ``id``), how many characters
        of that element precede this one.

    See Also
    --------
    collect : Produce the characters of a text.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.text._textlayout import collect
    >>> first = collect(svg.text("ab", x=0, y=0))[0]
    >>> first.char, first.offset, first.chain[-1].tag
    ('a', 0, 'text')
    """

    char: str
    chain: tuple[Element, ...]
    child: int
    offset: int
    local: dict[int, int]


def _units(value: object, reference: float, size: float) -> float:
    length = Length.from_string(value)
    if length.unit is Unit.PERCENT:
        return length.value * reference / PERCENT
    return length.to_user_units(font_size=size)


def number_list(value: object, reference: float = 0.0, size: float = DEFAULT_FONT_SIZE) -> list[float]:
    """Convert an SVG number or length list to floats.

    Accepts a string such as ``"1 2,3"``, a single number or a sequence of
    numbers and lengths.

    Parameters
    ----------
    value : object
        The list to convert; ``None`` gives an empty list.
    reference : float, optional
        Value that percentages resolve against. Defaults to 0.0.
    size : float, optional
        The font size ``em`` and ``ex`` resolve against. Defaults to the default font size.

    Returns
    -------
    list of float
        The values in user units.

    Examples
    --------
    >>> number_list("1 2,3")
    [1.0, 2.0, 3.0]
    >>> number_list("50%", 200)
    [100.0]
    >>> number_list("2em", size=24)
    [48.0]
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [_units(v, reference, size) for v in value]
    if isinstance(value, (int, float)):
        return [float(value)]
    return [_units(v, reference, size) for v in str(value).replace(",", " ").split()]


def _raw(element: Element, chain: tuple[Element, ...], out: list[tuple[str, tuple[Element, ...], int, int]]) -> None:
    from ..core import Element as _Element

    for position, child in enumerate(element.children):
        if isinstance(child, str):
            for offset, char in enumerate(child):
                out.append((char, chain, position, offset))
        elif isinstance(child, _Element) and child.tag in ("tspan", "a", "altGlyph", "textPath"):
            _raw(child, (child, *chain), out)


def collect(text: Element) -> list[Char]:
    """Collect the rendered characters of a text.

    Applies ``xml:space`` handling: newlines are dropped, tabs become spaces
    and runs of spaces collapse, unless ``xml:space="preserve"``.

    Parameters
    ----------
    text : Element
        A ``<text>`` element.

    Returns
    -------
    list of Char
        One entry per rendered character, each with its element chain.

    Examples
    --------
    >>> import svgwriter as svg
    >>> "".join(c.char for c in collect(svg.text("a  b", x=0, y=0)))
    'a b'
    """
    raw: list[tuple[str, tuple[Element, ...], int, int]] = []
    _raw(text, (text,), raw)
    preserve = str(text.get("xml:space", "default")) == "preserve"
    kept: list[tuple[str, tuple[Element, ...], int, int]] = []
    for char, chain, child, offset in raw:
        mapped = char.translate(WHITESPACE_PRESERVE if preserve else WHITESPACE_DEFAULT)
        if not mapped:
            continue
        if not preserve and mapped == " " and (not kept or kept[-1][0] == " "):
            continue
        kept.append((mapped, chain, child, offset))
    if not preserve:
        while kept and kept[-1][0] == " ":
            kept.pop()
    counters: dict[int, int] = {}
    chars = []
    for char, chain, child, offset in kept:
        local = {}
        for element in chain:
            local[id(element)] = counters.get(id(element), 0)
            counters[id(element)] = local[id(element)] + 1
        chars.append(Char(char, chain, child, offset, local))
    return chars


def _viewport(element: Element) -> tuple[float, float]:
    root = element.root
    box = getattr(root, "view_box", None)
    return (box.width, box.height) if box else (0.0, 0.0)


class _Lists:
    """Per-element positioning lists, parsed once per layout."""

    def __init__(self, width: float, height: float, rules: list[Rule]) -> None:
        self.reference = {"x": width, "dx": width, "y": height, "dy": height, "rotate": 0.0}
        self.rules = rules
        self.cache: dict[tuple[int, str], list[float]] = {}

    def of(self, element: Element, name: str) -> list[float]:
        key = (id(element), name)
        if key not in self.cache:
            size = font_size(computed(element, "font-size", DEFAULT_FONT_SIZE, self.rules))
            self.cache[key] = number_list(element.get(name), self.reference[name], size)
        return self.cache[key]

    def value(self, char: Char, name: str) -> float | None:
        for element in char.chain:
            values = self.of(element, name)
            index = char.local[id(element)]
            if index < len(values):
                return values[index]
            if name == "rotate" and values:
                return values[-1]
        return None


def layout(text: Element, rules: list[Rule] | None = None) -> list[GlyphBox]:
    """Place every character of *text* (``tspan`` positions and fonts included).

    Parameters
    ----------
    text : Element
        A ``<text>`` element.
    rules : list of Rule, optional
        Pre-collected style sheet rules (collected from the root otherwise).

    Returns
    -------
    list of GlyphBox
        One box per rendered character; ``source`` is the innermost element.

    Examples
    --------
    >>> import svgwriter as svg
    >>> len(layout(svg.text("abc", x=0, y=20)))
    3
    """
    from ...._internal._typography._embedded import DOCUMENT_FACES, document_fonts

    if DOCUMENT_FACES.get() is None:
        with document_fonts(text.root):
            return _layout(text, rules)
    return _layout(text, rules)


def _layout(text: Element, rules: list[Rule] | None) -> list[GlyphBox]:
    """:func:`layout` with the document's own fonts resolvable."""
    from ...._internal._constants import ANCHOR_SHIFT, RTL_ANCHORS
    from ....ops._text_ops import GlyphBox, glyph_shape
    from ._textfit import fit_lengths
    from ._textkern import Kerning

    if rules is None:
        root = text.root
        rules = rules_of(root) if root is not text or "class" in text.attributes else []
    chars = collect(text)
    lists = _Lists(*_viewport(text), rules)
    fonts: dict[int, tuple[Any, ...]] = {}
    spacings: dict[int, tuple[float, float]] = {}
    rises: dict[int, float] = {}
    boxes: list[GlyphBox] = []
    chunks: list[int] = [0]
    pen_x = pen_y = 0.0
    shaped = _shaped_runs(chars, lists, fonts, rules)
    kerning = Kerning(rules)
    vertical = str(computed(text, "writing-mode", "lr-tb", rules)).strip() in VERTICAL_MODES
    for index, char in enumerate(chars):
        source = char.chain[0]
        key = _font_key(source, fonts, rules)
        x, y = lists.value(char, "x"), lists.value(char, "y")
        if x is not None:
            pen_x = x
        if (y if vertical else x) is not None and index:
            chunks.append(index)
        if x is not None or y is not None or index in shaped:
            kerning.stop()
        if y is not None:
            pen_y = y
        pen_x += lists.value(char, "dx") or 0.0
        pen_y += lists.value(char, "dy") or 0.0
        if index in shaped:
            outline, advance, color, ligature = shaped[index]
        else:
            (outline, advance), color, ligature = glyph_shape(char.char, *key), None, None
            before, after = kerning.step(source, char.char, key)
            if before:
                boxes[-1].advance += before
                pen_x += before
            advance += after
        rise = _rise(char, rises, rules)
        angle = lists.value(char, "rotate") or 0.0
        letter, word = _spacing(source, key[1], spacings, rules)
        gap = letter + (word if char.char == WORD_SEPARATOR else 0.0)
        if vertical:
            size = key[1]
            if _upright(char.char, source, rules):  # centered on the column, its em box hanging from the pen
                boxes.append(GlyphBox(char.char, outline, pen_x - advance / 2 + rise, pen_y + VERTICAL_ASCENT * size,
                                      angle, size, source, color, ligature))
                pen_y += size + gap
            else:  # turned a quarter clockwise, centered on the column
                boxes.append(GlyphBox(char.char, outline, pen_x - VERTICAL_CENTER * size + rise, pen_y,
                                      angle + QUARTER_TURN, advance, source, color, ligature))
                pen_y += advance + gap
            continue
        boxes.append(GlyphBox(char.char, outline, pen_x, pen_y - rise, angle, advance, source, color, ligature))
        pen_x += advance + gap
    chunks.append(len(boxes))
    fit_lengths(chars, boxes, chunks, lists.reference["x"])
    origins = [box.x for box in boxes]  # where each glyph's chunk started before anchoring
    for start, stop in zip(chunks, chunks[1:], strict=False):
        if start == stop:
            continue
        anchor = str(computed(boxes[start].source, "text-anchor", "start", rules))
        if str(computed(boxes[start].source, "direction", "ltr", rules)) == "rtl":
            anchor = RTL_ANCHORS.get(anchor, anchor)
        if vertical:
            last = boxes[stop - 1]
            extent = _vertical_end(last) - _vertical_start(boxes[start])
            shift = ANCHOR_SHIFT.get(anchor, 0.0) * extent
            for box in boxes[start:stop]:
                box.y -= shift
            continue
        shift = ANCHOR_SHIFT.get(anchor, 0.0) * (boxes[stop - 1].x + boxes[stop - 1].advance - boxes[start].x)
        for box in boxes[start:stop]:
            box.x -= shift
    _along_paths(chars, boxes, origins)
    return boxes


def _upright(char: str, source: Element, rules: list[Rule]) -> bool:
    """Whether *char* stands upright in vertical text: ``glyph-orientation-vertical`` 0, or ``auto`` for
    full-width (East Asian) characters; others lie turned a quarter clockwise."""
    value = str(computed(source, "glyph-orientation-vertical", "auto", rules)).strip().removesuffix("deg")
    if value != "auto":
        try:
            return float(value) % 180 == 0
        except ValueError:
            pass
    return unicodedata.east_asian_width(char) in ("W", "F")


def _vertical_start(box: GlyphBox) -> float:
    """Where *box* begins along a vertical line (the top of its em box)."""
    return box.y if box.angle % 180 else box.y - VERTICAL_ASCENT * box.advance


def _vertical_end(box: GlyphBox) -> float:
    return _vertical_start(box) + box.advance


def _rise(char: Char, rises: dict[int, float], rules: list[Rule]) -> float:
    """How far ``baseline-shift`` raises *char*: the shifts of its ``tspan`` and other inline ancestors added up.

    ``sub`` and ``super`` move by a fraction of the font size, a percentage is of the font size (SVG's line
    height) and a length is in user units; positive raises.
    """
    from ...attributes.cascade import specified

    total = 0.0
    for element in char.chain[:-1]:  # the <text> itself has no baseline to shift from
        if id(element) not in rises:
            value = str(specified(element, "baseline-shift", rules) or BASELINE).strip()
            size = font_size(computed(element, "font-size", DEFAULT_FONT_SIZE, rules))
            if value in BASELINE_SHIFTS:
                rise = BASELINE_SHIFTS[value] * size
            elif value.endswith("%"):
                rise = float(value[:-1]) / PERCENT * size
            else:
                try:
                    rise = Length.from_string(value).to_user_units(font_size=size)
                except ValueError:
                    rise = 0.0
            rises[id(element)] = rise
        total += rises[id(element)]
    return total


def _font_key(source: Element, fonts: dict[int, tuple[Any, ...]], rules: list[Rule]) -> tuple[Any, ...]:
    """``(family, size, weight, italic, language, axes)`` of *source*, cached in *fonts*; text nothing sets a family
    for takes the theme's (:func:`~svgwriter.model.theme.plain.plain_family`)."""
    if id(source) not in fonts:
        from ...theme.plain import plain_family

        fonts[id(source)] = font_key(source, rules, plain_family)
    return fonts[id(source)]


def _spacing(source: Element, size: float, spacings: dict[int, tuple[float, float]],
             rules: list[Rule]) -> tuple[float, float]:
    """``letter-spacing`` and ``word-spacing`` of *source* in user units (``normal`` is zero)."""
    if id(source) not in spacings:
        values = []
        for name in ("letter-spacing", "word-spacing"):
            value = str(computed(source, name, NORMAL_SPACING, rules)).strip()
            values.append(0.0 if value == NORMAL_SPACING else Length.from_string(value).to_user_units(font_size=size))
        spacings[id(source)] = (values[0], values[1])
    return spacings[id(source)]


def _shaped_runs(chars: list[Char], lists: Any, fonts: dict[int, tuple[Any, ...]],
                 rules: list[Rule]) -> dict[int, tuple[Any, float, Any, Any]]:
    """Shaped ``(outline, advance, color glyphs, ligature glyphs)`` by character index, for runs in one font
    that need a shaper.

    Runs in a color font (emoji) are always shaped, so each emoji cluster becomes one glyph; runs whose
    ``font-variant-ligatures`` asks for ligatures are shaped when a ligature forms in them.
    """
    from ...._internal._typography._fonts import color_font
    from ...._internal._typography._shaping import needs_shaping, shape_ligatures, shape_run

    result: dict[int, tuple[Any, float, Any, Any]] = {}
    switches: dict[int, tuple[Any, bool]] = {}
    start = 0
    while start < len(chars):
        key = _font_key(chars[start].chain[0], fonts, rules)
        features, kerning = _ligatures(chars[start].chain[0], switches, rules)
        stop = start + 1
        while stop < len(chars) and _font_key(chars[stop].chain[0], fonts, rules) == key and _ligatures(
                chars[stop].chain[0], switches, rules) == (features, kerning) and not any(
                lists.value(chars[stop], name) is not None for name in POSITION_NAMES):
            stop += 1
        for first, last, font in _font_segments(chars, start, stop, key):
            run = "".join(char.char for char in chars[first:last])
            if needs_shaping(run) or color_font(font.getTypeface()):
                rtl = str(computed(chars[first].chain[0], "direction", "ltr", rules)).strip() == "rtl"
                for offset, (outline, advance, color) in enumerate(shape_run(run, font, rtl=rtl)):
                    result[first + offset] = (outline, advance, color, None)
            elif features is not None:
                for offset, (outline, advance, ligature) in enumerate(
                        shape_ligatures(run, font, features, kerning=kerning) or ()):
                    result[first + offset] = (outline, advance, None, ligature)
        start = stop
    return result


def _ligatures(source: Element, switches: dict[int, tuple[Any, bool]],
               rules: list[Rule]) -> tuple[Any, bool]:
    """The ligature features of *source* (None for none) and whether it kerns, cached in *switches*.

    Letter spacing turns ligatures off, as in CSS.
    """
    from ...._internal._typography._font_constants import KERNING_OFF
    from ...._internal._typography._shaping import ligature_features

    if id(source) not in switches:
        features = ligature_features(computed(source, "font-variant-ligatures", None, rules))
        spacing = str(computed(source, "letter-spacing", NORMAL_SPACING, rules)).strip()
        if spacing not in (NORMAL_SPACING, "0"):
            features = None
        kerning = str(computed(source, "font-kerning", "auto", rules)).strip() != KERNING_OFF
        switches[id(source)] = (tuple(sorted(features.items())) if features else None, kerning)
    features, kerning = switches[id(source)]
    return (dict(features) if features else None), kerning


def _font_segments(chars: list[Char], start: int, stop: int, key: tuple[Any, ...]) -> list[tuple[int, int, Any]]:
    """Split ``chars[start:stop]`` where the fallback font changes, so each piece is shaped in a font that has it.

    Grapheme clusters stay whole, and spaces and format characters stay with the cluster before them.
    """
    import unicodedata

    from ...._internal._typography._fonts import cluster_font
    from ._clusters import cluster_bounds

    run = "".join(char.char for char in chars[start:stop])
    bounds = cluster_bounds(run)
    segments: list[tuple[int, int, Any]] = []
    current, begin = None, start
    for low, high in zip(bounds, bounds[1:], strict=False):
        cluster = run[low:high]
        if all(char.isspace() or unicodedata.category(char) == "Cf" for char in cluster):
            continue
        font = cluster_font(cluster, *key)
        if current is not None and font.getTypeface().getFamilyName() != current.getTypeface().getFamilyName():
            segments.append((begin, start + low, current))
            begin = start + low
        current = font
    segments.append((begin, stop, current if current is not None else cluster_font(run[:1], *key)))
    return segments


def _guide(holder: Element) -> Any:
    """The outline a ``<textPath>`` follows, in the text's user space, or None."""
    href = holder.get("xlink:href") or holder.get("href")
    target = getattr(href, "element", None)
    if target is None and href is not None:
        target = holder.root.get_element_by_id(str(href).lstrip("#"))
    outline = getattr(target, "outline", None)
    return outline() if outline is not None else None


def _start_offset(holder: Element, length: float) -> float:
    value = str(holder.get("startOffset", 0)).strip()
    return float(value[:-1]) / PERCENT * length if value.endswith("%") else float(value or 0)


def _along_paths(chars: list[Char], boxes: list[Any], origins: list[float]) -> None:
    """Move the glyphs of each ``<textPath>`` onto its path: middles at their advance, turned with the tangent.

    *origins* are the glyphs' ``x`` before ``text-anchor`` moved them: the path's ``startOffset`` is where
    the unanchored text starts, so an anchored text sits before, around or after it.
    """
    from ....ops.measure import at_length, length, tangent_at_length
    from ...pathdata.data import PathData

    runs: dict[int, tuple[Element, list[int]]] = {}
    for index, char in enumerate(chars):
        holder = next((element for element in char.chain if element.tag == "textPath"), None)
        if holder is not None:
            runs.setdefault(id(holder), (holder, []))[1].append(index)
    for holder, indices in runs.values():
        guide = _guide(holder)
        if guide is None or not len(guide):
            continue
        total = length(guide)
        offset = _start_offset(holder, total)
        origin, baseline = origins[indices[0]], boxes[indices[0]].y
        for index in indices:
            box = boxes[index]
            middle = offset + box.x - origin + box.advance / 2
            if not 0 <= middle <= total:
                box.outline, box.color, box.ligature = PathData(), None, None
                continue
            point, tangent = at_length(guide, middle), tangent_at_length(guide, middle)
            angle = math.atan2(tangent.y, tangent.x)
            cos, sin, rise = math.cos(angle), math.sin(angle), box.y - baseline
            box.x = point.x - cos * box.advance / 2 - sin * rise
            box.y = point.y - sin * box.advance / 2 + cos * rise
            box.angle += math.degrees(angle)
