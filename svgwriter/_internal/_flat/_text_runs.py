"""
Text kept as text for vector exports: laid-out runs with their font, color and page placement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .._constants import DECORATION_LINES, DEFAULT_SIZE, HIDDEN_VISIBILITY, JOIN_TOLERANCE

if TYPE_CHECKING:
    from ...document import Document
    from ...model.color.color import Color
    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix

__all__ = ["TextRun", "runs_of", "text_runs"]


@dataclass
class TextRun:
    """One run of characters sharing an element, baseline and rotation.

    Attributes
    ----------
    text : str
        The characters.
    matrix : Matrix
        Maps the run's frame (origin at the start of the baseline, x along it, y down) to the page.
    size : float
        Font size in the run's frame.
    family : str
        CSS font family list.
    bold, italic : bool
        Weight and style.
    fill : Color or None
        Text color; None for unfilled text.
    opacity : float
        Fill opacity with group opacity included.
    width : float
        Advance width of the run.
    source : Element or None
        The ``<text>`` the run belongs to.
    font : skia.Font or None
        The font the renderer draws the run with (fallback, weight and variation axes applied); runs
        split where the font changes. None for runs made without fonts.
    stroke : Color or None
        Outline color; None for unstroked text.
    stroke_opacity : float
        Outline opacity with group opacity included.
    stroke_width : float
        Outline width in the run's frame.
    advances : tuple of float
        Each character's laid-out advance (kerning included) in the run's frame, a ligature's advance
        shared evenly by the characters it joins; empty when the characters and glyph boxes do not pair
        up one to one.
    ligatures : frozenset of str
        The OpenType ligature features its ``font-variant-ligatures`` turns on (``liga``, ``clig``,
        ``calt``, ``dlig``, ``hlig``); empty when it draws no ligatures.
    decorations : frozenset of str
        The ``text-decoration`` lines over the run (``"underline"``, ``"overline"``,
        ``"line-through"``), from its element and every element up to its ``<text>``.
    stroke_first : bool
        Whether its ``paint-order`` paints the outline under the fill.
    """

    text: str
    matrix: Matrix
    size: float
    family: str
    bold: bool
    italic: bool
    fill: Color | None
    opacity: float
    width: float
    source: Element | None = field(default=None, compare=False, repr=False)
    font: Any = field(default=None, compare=False, repr=False)
    stroke: Color | None = None
    stroke_opacity: float = 1.0
    stroke_width: float = 0.0
    advances: tuple[float, ...] = field(default=(), compare=False, repr=False)
    ligatures: frozenset[str] = frozenset()
    decorations: frozenset[str] = frozenset()
    stroke_first: bool = False


def _font(source: Element, rules: list[Any]) -> tuple[str, float, bool, bool]:
    from ...model.attributes.cascade import computed
    from .._typography._fonts import font_size, font_weight

    family = str(computed(source, "font-family", "sans-serif", rules))
    size = font_size(computed(source, "font-size", DEFAULT_SIZE, rules))
    weight = font_weight(computed(source, "font-weight", "normal", rules))
    italic = str(computed(source, "font-style", "", rules)) in ("italic", "oblique")
    return family, size, weight >= 600, italic


def text_runs(document: Document, *, color_glyphs: bool = True) -> list[TextRun]:
    """Every ``<text>`` of *document* as page-placed runs, in paint order.

    Parameters
    ----------
    document : Document
        The document.
    color_glyphs : bool, optional
        Keep emoji in the runs; False leaves them out (splitting the run) for formats that place
        them as images. Defaults to True.

    Returns
    -------
    list of TextRun
        The runs; characters with their own rotation or position start a new run.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.text("Hello", x=10, y=30, font_size=20)
    >>> [(run.text, run.size, round(run.matrix.e, 1)) for run in text_runs(doc)]
    [('Hello', 20.0, 10.0)]
    """
    from ...model.attributes.rules import rules_of
    from ...model.elements import Text
    from ...ops._render import page_size
    from .._render._layers import ancestry
    from .._render._perspective import drawn_flat
    from .._render._rendering import view_matrix

    runs: list[TextRun] = []
    with document._prepared():
        width, height = page_size(document)
        view = view_matrix(document, width, height)
        root = text_items(document.root)
        rules = rules_of(root)
        for text in [e for e in root.iter() if isinstance(e, Text)]:
            if str(text.get("display", "")) == "none" or not drawn_flat(text):
                continue
            placement, opacity = ancestry(text, root)
            runs += runs_of(text, view @ placement, opacity, rules, color_glyphs=color_glyphs)
    return runs


def text_items(root: Element) -> Element:
    """*root*, or a copy with its compact text batches expanded so every text is a ``<text>`` element."""
    from ...model.batch import Batch
    from ...model.elements import Text
    from .._render._rendering import expand_batches

    if not any(isinstance(e, Batch) and e.compact and e.item_type is Text for e in root.iter()):
        return root
    copy = root.clone()
    expand_batches(copy, keep_shapes=True)
    return copy


def runs_of(text: Element, page: Matrix, opacity: float, rules: list[Any], *, color_glyphs: bool = True,
            fonts: bool = False) -> list[TextRun]:
    """The runs of one ``<text>`` placed by *page* (its own transform included) with group *opacity*.

    Parameters
    ----------
    text : Element
        The ``<text>``.
    page : Matrix
        Maps the text's user space to the page.
    opacity : float
        Opacity of the text and its ancestors.
    rules : list of Rule
        Style sheet rules of the tree.
    color_glyphs : bool, optional
        Keep emoji in the runs. Defaults to True.
    fonts : bool, optional
        Look up the font of each character as the renderer does, splitting runs where it changes and
        setting :attr:`TextRun.font`; an emoji's characters (joiners, modifiers) stay in one run.
        Defaults to False.

    Returns
    -------
    list of TextRun
        The runs with visible characters.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.transform.matrix import IDENTITY
    >>> runs = runs_of(svg.text("Hi", x=1, y=9), IDENTITY, 1.0, [], fonts=True)
    >>> runs[0].text, runs[0].font is not None
    ('Hi', True)
    """
    from ...model.attributes.cascade import computed
    from ._flatten import _number
    from ._paints import _paint

    runs: list[TextRun] = []
    current: list[Any] = []
    face: Any = None
    skip = joined = 0

    def close() -> None:
        if current:
            runs.append(_run(current, page, opacity, rules, _font, _paint, _number, face))

    for box in text.glyph_boxes():  # type: ignore[attr-defined]
        if skip:
            skip -= 1
            continue
        if box.color is not None and not color_glyphs:
            close()
            current, skip = [], len(box.color.text) - 1
            continue
        if str(computed(box.source, "visibility", "visible", rules)) in HIDDEN_VISIBILITY:
            close()
            current = []
            continue
        if joined and current:
            joined -= 1
            current.append(box)
            continue
        joined = len(box.color.text) - 1 if box.color is not None else 0
        font = _box_font(box, rules) if fonts else None
        if current and (not _continues(current[-1], box) or not _same_font(face, font)):
            close()
            current = []
        if box.char.strip() or current:
            if not current:
                face = font
            current.append(box)
    close()
    return [run for run in runs if run.text.strip()]


def _box_font(box: Any, rules: list[Any]) -> Any:
    """The font the renderer picks for *box*'s character."""
    from .._typography._fonts import cluster_font, font_key

    return cluster_font(box.char, *font_key(box.source, rules))


def _same_font(one: Any, other: Any) -> bool:
    if one is None or other is None:
        return one is other
    return bool(one.getTypeface().uniqueID() == other.getTypeface().uniqueID() and one.getSize() == other.getSize())


def _continues(previous: Any, box: Any) -> bool:
    return (box.source is previous.source and box.angle == previous.angle == 0
            and abs(box.y - previous.y) < JOIN_TOLERANCE
            and abs(box.x - (previous.x + previous.advance)) < JOIN_TOLERANCE)


def _run(boxes: list[Any], page: Matrix, opacity: float, rules: list[Any], font: Any, paint: Any, number: Any,
         face: Any = None) -> TextRun:
    from ...model.attributes.cascade import computed
    from ...model.transform.matrix import Matrix
    from .._render._paint_order import stroke_first
    from .._typography._shaping import ligature_features

    first, last = boxes[0], boxes[-1]
    family, size, bold, italic = font(first.source, rules)
    frame = page @ Matrix.translate(first.x, first.y) @ Matrix.rotate(first.angle)
    fill = paint(first.source, "fill", "black", rules)
    alpha = opacity * number(first.source, "fill-opacity", 1.0, rules)
    if first.source.tag != "text":  # the <text>'s own opacity is already in *opacity*
        alpha *= number(first.source, "opacity", 1.0, rules)
    stroke = paint(first.source, "stroke", "none", rules)
    outline = opacity * number(first.source, "stroke-opacity", 1.0, rules)
    if first.source.tag != "text":
        outline *= number(first.source, "opacity", 1.0, rules)
    width = last.x + last.advance - first.x if first.angle == 0 else math.fsum(b.advance for b in boxes)
    text = "".join(b.char for b in boxes).rstrip()
    advances = _advances(boxes)[:len(text)] if all(len(b.char) == 1 for b in boxes) else ()
    features = ligature_features(computed(first.source, "font-variant-ligatures", None, rules))
    return TextRun(text, frame, size, family, bold, italic, fill, alpha, width,
                   _text_of(first.source), face, stroke, outline,
                   number(first.source, "stroke-width", 1.0, rules) if stroke is not None else 0.0, advances,
                   frozenset(name for name, on in (features or {}).items() if on),
                   _decorations(first.source, rules), stroke is not None and stroke_first(first.source))


def _advances(boxes: list[Any]) -> tuple[float, ...]:
    """Each box's advance, a ligature's shared evenly by the characters it joins."""
    advances = [box.advance for box in boxes]
    for index, box in enumerate(boxes):
        if box.ligature is not None:
            joined = advances[index:index + len(box.ligature.text)]
            advances[index:index + len(joined)] = [box.advance / len(joined)] * len(joined)
    return tuple(advances)


def _decorations(source: Element, rules: list[Any]) -> frozenset[str]:
    """The decoration lines drawn over *source*: its own and its ancestors' up to the ``<text>``."""
    from ...model.attributes.cascade import computed

    found: set[str] = set()
    node: Any = source
    while node is not None:
        found |= set(str(computed(node, "text-decoration", "", rules) or "").split()) & DECORATION_LINES
        if getattr(node, "tag", None) == "text":
            break
        node = node.parent
    return frozenset(found)


def _text_of(element: Element) -> Element:
    """The ``<text>`` holding *element* (itself, or the ancestor of a ``tspan``)."""
    node: Element | None = element
    while node is not None and node.tag != "text":
        node = node.parent
    return node if node is not None else element
