"""
Ziamath layouts as glyph outlines, or as text in an embedded subset of the math font.
"""

from __future__ import annotations

import base64
import hashlib
import io
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from ..._internal._constants import FONT_CACHE, MATH_FAMILY, MATH_FONT_FORMAT
from ..._internal._tree import ancestors

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.elements.structure import Group

__all__ = ["PlacedGlyph", "outline_group", "text_group", "typeset"]

_DRAWING = threading.Lock()
"""Ziamath's glyph drawing is wrapped while one expression is laid out; one at a time."""

_SHAPES = ("rect", "path", "line", "polygon", "polyline", "ellipse", "circle")


@dataclass(frozen=True)
class PlacedGlyph:
    """One glyph where the typesetter put it.

    Attributes
    ----------
    font : str
        Path of the font file holding the glyph.
    glyph : int
        Glyph index in that font.
    char : str
        The character the glyph stands for (shown when the text is copied).
    x, y : float
        Origin on the baseline, in points.
    size : float
        Font size, in points.
    color : str or None
        The ``mathcolor``, or None to take the equation's own color.

    Examples
    --------
    >>> PlacedGlyph("STIX.ttf", 3326, "a", 0.0, 0.0, 10.0, None).glyph
    3326
    """

    font: str
    glyph: int
    char: str
    x: float
    y: float
    size: float
    color: str | None


def typeset(make: Callable[[], Any]) -> tuple[Element, list[PlacedGlyph]]:
    """Build a Ziamath expression with *make* and lay it out: its SVG and every glyph it drew.

    Size variants are glyphs of their own; an assembled delimiter or radical
    gives one entry per piece, offset as the font's assembly places it. The
    expression is built and drawn with Ziamath's default settings, whatever
    other code set globally (ziaplot switches identifiers to sans-serif on import).

    Parameters
    ----------
    make : callable
        Returns the formula (a ``ziamath.Math``); called while the defaults hold.

    Returns
    -------
    tuple
        The parsed SVG root and the placed glyphs in drawing order.

    Examples
    --------
    >>> import ziamath
    >>> root, glyphs = typeset(lambda: ziamath.Math.fromlatex("x^2", size=10))
    >>> [g.char for g in glyphs]
    ['x', '2']
    """
    from ziamath import drawable

    from ...formats.io.parser import parse

    placed: list[PlacedGlyph] = []
    original = drawable.Glyph.draw

    def draw(node: Any, x: float, y: float, svg: Any) -> tuple[float, float]:
        if not node.phantom:
            placed.extend(_pieces(node, x, y))
        return original(node, x, y, svg)

    with _DRAWING, _ziamath_defaults():
        drawable.Glyph.draw = draw  # type: ignore[method-assign]
        try:
            rendered = make().svg()
        finally:
            drawable.Glyph.draw = original  # type: ignore[method-assign]
    return parse(rendered), placed


@contextmanager
def _ziamath_defaults() -> Iterator[None]:
    """Ziamath's global settings at their defaults for the block, then as they were."""
    from ziamath.config import Config, config

    defaults = Config()
    names = ("math", "text", "debug", "numbering", "minsizefraction")
    saved = {name: getattr(config, name) for name in names}
    svg2 = config.svg2
    try:
        for name in names:
            setattr(config, name, getattr(defaults, name))
        config.svg2 = True
        yield
    finally:
        for name, value in saved.items():
            setattr(config, name, value)
        config.svg2 = svg2


def _pieces(node: Any, x: float, y: float) -> list[PlacedGlyph]:
    """The glyphs a Ziamath glyph node draws at *x*, *y*: itself (a composite glyph is one glyph of the font), or the pieces of an assembly."""
    glyph = node.glyph
    font = str(glyph.font.info.filename)
    color = str(node.style.mathcolor) if node.style.mathcolor and str(node.style.mathcolor) != "black" else None
    parts = getattr(glyph, "glyphs", None) if hasattr(glyph, "offsets") else None
    if parts is None:
        if not glyph.operators:
            return []
        return [PlacedGlyph(font, glyph.index, node.char, x, y, node.size, color)]
    scale = node.size / glyph.font.info.layout.unitsperem
    found = []
    for part, offset in zip(parts, glyph.offsets, strict=True):
        dx, dy = (0.0, -offset * scale) if glyph.vert else (offset * scale, 0.0)
        found.append(PlacedGlyph(font, part.index, node.char, x + dx, y + dy, node.size, color))
    return found


def outline_group(root: Element) -> Group:
    """The glyphs of a Ziamath SVG as paths, with its rules and boxes.

    Parameters
    ----------
    root : Element
        The parsed Ziamath SVG.

    Returns
    -------
    Group
        Filled outlines, no fonts needed. Blank glyphs (spaces) draw nothing.

    Examples
    --------
    >>> import svgwriter as svg
    >>> root = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><rect width="4" height="1"/></svg>')
    >>> outline_group(root)[0].tag
    'rect'
    """
    from ...model.elements.structure import Group

    group = Group()
    empty = {str(element.get("id")) for element in root.iter() if element.tag == "symbol" and not len(element)}
    for element in list(root.iter()):
        if element.tag == "use":
            if str(element.get("xlink:href") or element.get("href") or "").lstrip("#") in empty:
                continue
            path = element.to_path()
            color = element.get("fill")
            path.set("fill", None if color in (None, "black") else color)
            group.add(path)
        elif _is_shape(element):
            group.add(_inheriting(element.clone()))
    return group


def _inheriting(element: Element) -> Element:
    """*element* without Ziamath's default black, so the equation takes the color set on it."""
    for key in ("fill", "stroke"):
        if element.get(key) == "black":
            element.set(key, None)
    return element


def _is_shape(element: Element) -> bool:
    """Whether *element* is a drawn rule or box, not a glyph symbol's own outline."""
    return element.tag in _SHAPES and not any(ancestor.tag == "symbol" for ancestor in ancestors(element))


def text_group(root: Element, placed: list[PlacedGlyph]) -> Group:
    """The glyphs as ``<text>`` in embedded font subsets, with the rules and boxes of the Ziamath SVG.

    Every glyph is a ``<tspan>`` at its own origin. Glyphs reach their
    subset by their own character; when two glyphs share a character (a
    parenthesis and its larger size), the second goes to another subset,
    so copied text reads as the formula.

    Parameters
    ----------
    root : Element
        The parsed Ziamath SVG.
    placed : list of PlacedGlyph
        The glyphs it drew.

    Returns
    -------
    Group
        A ``<style>`` with the ``@font-face`` rules, one ``<text>``, and the shapes.

    Raises
    ------
    ImportError
        If fontTools is not installed.

    Examples
    --------
    >>> import svgwriter as svg
    >>> root = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"/>')
    >>> len(text_group(root, []))
    0
    """
    from ...model.elements.structure import Group, StyleTag
    from ...model.elements.text import Text, TSpan

    group = Group()
    if placed:
        slots: dict[tuple[str, int], dict[int, int]] = {}
        chosen: list[tuple[str, int, str]] = []
        for item in placed:
            char = _character(item.font, item.glyph) or item.char or " "
            slot = 0
            while slots.setdefault((item.font, slot), {}).get(ord(char[0]), item.glyph) != item.glyph:
                slot += 1
            slots[(item.font, slot)][ord(char[0])] = item.glyph
            chosen.append((item.font, slot, char[0]))
        families = {key: _subset(key[0], tuple(sorted(mapping.items()))) for key, mapping in slots.items() if mapping}
        rules = [f'@font-face {{ font-family: "{family}"; src: url("{url}") format("{MATH_FONT_FORMAT}"); }}'
                 for family, url in dict(families.values()).items()]
        group.add(StyleTag("\n".join(rules)))
        spans = [TSpan(char, x=round(item.x, 3), y=round(item.y, 3), font_family=families[(font, slot)][0],
                       font_size=round(item.size, 3), fill=item.color)
                 for item, (font, slot, char) in zip(placed, chosen, strict=True)]
        group.add(Text(*spans))
    for element in list(root.iter()):
        if _is_shape(element):
            group.add(_inheriting(element.clone()))
    return group


@lru_cache(maxsize=FONT_CACHE)
def _reverse_cmap(path: str) -> dict[int, int]:
    """Glyph index to its lowest character code, for the glyphs the font maps directly."""
    from fontTools.ttLib import TTFont

    font = TTFont(path, lazy=True)
    order = {name: index for index, name in enumerate(font.getGlyphOrder())}
    reverse: dict[int, int] = {}
    for code, name in sorted((font.getBestCmap() or {}).items(), reverse=True):
        reverse[order[name]] = code
    return reverse


def _character(path: str, glyph: int) -> str:
    """The character the font maps straight to *glyph*, or "" for variants and assembly pieces."""
    try:
        code = _reverse_cmap(path).get(glyph)
    except ImportError:
        raise _no_fonttools() from None
    return chr(code) if code is not None else ""


def _no_fonttools() -> Exception:
    from ..._internal._platform import missing

    return missing("fonttools", "svg.math with as_text=True")


@lru_cache(maxsize=FONT_CACHE)
def _subset(path: str, mapping: tuple[tuple[int, int], ...]) -> tuple[str, str]:
    """A TrueType subset of the font at *path* holding the glyphs of *mapping* (character code, glyph).

    The subset's own character map is *mapping*, so size variants and
    assembly pieces get the character they stand for. Returns the family
    name (from a digest of the bytes) and a ``data:`` URL.
    """
    try:
        from fontTools import subset
        from fontTools.ttLib import TTFont, newTable
        from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
    except ImportError:
        raise _no_fonttools() from None
    font = TTFont(path, recalcTimestamp=False)
    order = font.getGlyphOrder()
    names = {code: order[glyph] for code, glyph in mapping}
    options = subset.Options()
    options.layout_features = []
    options.hinting = False
    options.notdef_outline = True
    options.drop_tables += ["MATH", "GSUB", "GPOS", "GDEF", "BASE"]
    subsetter = subset.Subsetter(options)
    subsetter.populate(gids=[glyph for _, glyph in mapping])
    subsetter.subset(font)
    table: Any = newTable("cmap")
    table.tableVersion = 0
    table.tables = []
    for form, encoding, codes in ((4, 1, {c: n for c, n in names.items() if c <= 0xFFFF}), (12, 10, names)):
        subtable = CmapSubtable.newSubtable(form)
        subtable.platformID, subtable.platEncID, subtable.language = 3, encoding, 0
        subtable.cmap = codes
        table.tables.append(subtable)
    font["cmap"] = table
    buffer = io.BytesIO()
    font.save(buffer)
    data = buffer.getvalue()
    family = MATH_FAMILY.format(digest=hashlib.blake2b(data, digest_size=6).hexdigest())
    return family, f"data:font/ttf;base64,{base64.b64encode(data).decode('ascii')}"
