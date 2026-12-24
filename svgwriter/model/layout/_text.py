"""
``TextBlock``: text that wraps to the width a layout gives it, written as ``<text>`` with one ``<tspan>`` per line.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Literal

from ..._internal._component import component
from ..._internal._constants import DEFAULT_FONT_SIZE
from ..._internal._typography._fonts import font_size, font_weight, resolve_font
from ..._internal._typography._variations import run_axes
from .._box_points import side_choice
from ..elements import BaselinePoints, Text, TSpan
from ..elements.core import Element
from ..theme.plain import text_family
from ..theme.theme import theme_for
from ..transform.matrix import Point
from ._constants import CENTER, ELLIPSIS, END, TEXT_ALIGN, TEXT_ALIGNS, TOLERANCE
from ._layout import Layout
from ._lengths import edges, user_scale
from ._measure import _text_box

if TYPE_CHECKING:
    from ...types import Child, PaintLike

__all__ = ["TextBlock"]

STYLE = ("font-family", "font-size", "font-weight", "font-style", "letter-spacing", "word-spacing",
         "font-variation-settings", "font-optical-sizing", "font-kerning",
         "font-variant-ligatures")
"""The computed properties a wrapped line's width depends on (the key of its cached width)."""
ANCHORS = {TEXT_ALIGN: None, CENTER: "middle", END: "end"}
SHARES = {TEXT_ALIGN: 0.0, CENTER: 0.5, END: 1.0}
DIGITS = 6
CACHE_LIMIT = 4096
_WIDTHS: dict[tuple[tuple[object, ...], str], float] = {}


def _width(style: tuple[object, ...], line: str) -> float:
    """Advance width of *line* set in *style* (the computed values of :data:`STYLE`), laid out for real."""
    key = (style, line)
    known = _WIDTHS.get(key)
    if known is None:
        if len(_WIDTHS) > CACHE_LIMIT:
            _WIDTHS.clear()
        probe = Text(line)
        for name, value in zip(STYLE, style, strict=True):
            if value is not None:
                probe.set(name, value)
        box = _text_box(probe)
        known = _WIDTHS[key] = 0.0 if box is None else box.width
    return known


@component("text_block")
class TextBlock(Layout, BaselinePoints):
    """Text that breaks into lines to fit the width it is given, as real ``<text>`` with ``<tspan>`` lines.

    Words wrap at spaces to the block's `width`, its `max_width`, or the width a stack gives it
    (a :class:`VStack` with a width, a crowded :class:`HStack`); newlines always
    break. Lines are measured with the font that renders them. Font settings (``font_size``,
    ``font_family``, ...) go on the block and the text inherits them; the text color is
    `text_fill`, since `fill` and `stroke` paint the block's box as on every layout. See
    :class:`Layout` for `padding`, the size options and the box parameters.

    Parameters
    ----------
    text : str
        The words; ``"\\n"`` starts a new line.
    max_lines : int, optional
        Most lines to show; the last one shown ends in `ellipsis` when words are left over.
        Defaults to None (no limit).
    ellipsis : str, optional
        Mark ending text cut short by `max_lines`; ``""`` cuts without one. Defaults to ``"…"``.
    line_height : float, optional
        Distance between baselines as a multiple of the font size. Defaults to None, the theme's
        ``text.line_height`` dimension (1.2 in ``default``).
    align : {"start", "center", "end"}, optional
        Placement of each line across the block; ``"left"`` and ``"right"`` say ``"start"`` and ``"end"``.
        Defaults to ``"start"``.
    text_fill, text_stroke : str, Color or paint, optional
        Paint of the text itself (its ``fill`` and ``stroke``). Defaults to None (inherited).
    **kwargs
        `padding`, `width`, `min_width`, `max_width`, the box parameters, ... and ``<g>`` attributes.

    Notes
    -----
    A word longer than the width stays whole on its own line. In a crowded :class:`HStack` a
    text block narrows down to its longest word before the row overflows.
    ``baseline_left``, ``baseline_center`` and ``baseline_right`` sit on the first line's
    baseline, so a block lines up with plain text by its baseline.

    Examples
    --------
    >>> import svgwriter as svg
    >>> note = svg.TextBlock("one two three four five six", width=60, font_size=12)
    >>> len(note.lines) > 1, note.bbox.width
    (True, 60.0)
    >>> column = svg.VStack(svg.TextBlock("a rather long caption under a picture", font_size=10),
    ...                     width=80)
    >>> column[0].bbox.width <= 80
    True
    >>> card = svg.TextBlock("Note", text_fill="#57534e", fill="#f5f5f4", padding=6, corner_radius=4)
    >>> str(card.text_fill), str(card.box.fill)
    ('#57534e', '#f5f5f4')
    """

    wraps: ClassVar[bool] = True
    _takes_children: ClassVar[bool] = False
    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "text": ("text_content", None), "max_lines": ("max_lines", None), "ellipsis": ("ellipsis", ELLIPSIS),
        "line_height": ("_line_height", None), "align": ("text_align", TEXT_ALIGN),
        "text_fill": ("text_fill", None), "text_stroke": ("text_stroke", None)}
    """Layouts may narrow a text block to fit; it wraps its lines."""
    _drawn: tuple[object, ...] | None = None
    _line_boxes: ClassVar[bool] = True
    _line_width = staticmethod(_width)
    """Advance width of a line in a style key (shared with exporters laying out text the same way)."""

    def __init__(
        self,
        text: str,
        *,
        max_lines: int | None = None,
        ellipsis: str = ELLIPSIS,
        line_height: float | None = None,
        align: Literal["start", "center", "middle", "end", "left", "right"] = TEXT_ALIGN,
        text_fill: PaintLike = None,
        text_stroke: PaintLike = None,
        **kwargs: Any,
    ) -> None:
        self.text_content = text
        self.max_lines = max_lines
        self.ellipsis = ellipsis
        self.line_height = line_height
        self.text_align = align
        children: tuple[Child, ...] = (Text(),)
        super().__init__(*children, **kwargs)
        self._text_paint("fill", text_fill)
        self._text_paint("stroke", text_stroke)

    def _text_paint(self, name: str, value: PaintLike) -> None:
        """Set the paint the text inherits (on the line ``<text>``, so the box shorthands stay apart)."""
        text = self._text()
        if text is None:
            return
        if value is None:
            text.attributes.pop(name, None)
        else:
            text.set(name, value)

    @property
    def text_fill(self) -> Any:
        """Fill of the text, or None to inherit it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> block = svg.TextBlock("Hi", text_fill="navy")
        >>> block.text_fill = "teal"
        >>> str(block.text_fill)
        'teal'
        """
        text = self._text()
        return None if text is None else text.get("fill")

    @text_fill.setter
    def text_fill(self, value: PaintLike) -> None:
        self._text_paint("fill", value)

    @property
    def text_stroke(self) -> Any:
        """Stroke of the text, or None to inherit it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.TextBlock("Hi", text_stroke="white").text_stroke)
        'white'
        """
        text = self._text()
        return None if text is None else text.get("stroke")

    @text_stroke.setter
    def text_stroke(self, value: PaintLike) -> None:
        self._text_paint("stroke", value)

    @property
    def text_content(self) -> str:
        """The words, before wrapping.

        Examples
        --------
        >>> import svgwriter as svg
        >>> note = svg.TextBlock("hi")
        >>> note.text_content = "hello there"
        >>> note.lines
        ['hello there']
        """
        return self._words

    @text_content.setter
    def text_content(self, value: str) -> None:
        self._words = str(value)

    @property
    def max_lines(self) -> int | None:
        """Most lines to show, or None for no limit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> note = svg.TextBlock("a b c d e f g h", width=20, max_lines=2)
        >>> len(note.lines)
        2
        """
        return self._max_lines

    @max_lines.setter
    def max_lines(self, value: int | None) -> None:
        if value is not None and value < 1:
            raise ValueError(f"max_lines is at least 1, got {value}")
        self._max_lines = None if value is None else int(value)

    @property
    def ellipsis(self) -> str:
        """Mark ending text cut short by :attr:`max_lines`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.TextBlock("a b c d", width=10, max_lines=1, ellipsis="...").lines[0].endswith("...")
        True
        """
        return self._ellipsis

    @ellipsis.setter
    def ellipsis(self, value: str) -> None:
        self._ellipsis = str(value)

    @property
    def line_height(self) -> float:
        """Distance between baselines as a multiple of the font size; set to None for the theme's
        ``text.line_height``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> note = svg.TextBlock("a\\nb", font_size=10, line_height=2)
        >>> note.bbox.height
        40.0
        >>> note.line_height = None
        >>> note.line_height
        1.2
        """
        if self._line_height is None:
            return float(theme_for(self).dimensions["text.line_height"])
        return self._line_height

    @line_height.setter
    def line_height(self, value: float | None) -> None:
        if value is not None and not value > 0:
            raise ValueError(f"line_height must be positive, got {value}")
        self._line_height = None if value is None else float(value)

    @property
    def text_align(self) -> str:
        """Placement of each line across the block (the `align` argument): start, center or end.

        Examples
        --------
        >>> import svgwriter as svg
        >>> note = svg.TextBlock("centered", width=100, align="center")
        >>> svg.ops.settle(note)
        >>> note.text_align, note.slots[0].get("text-anchor")
        ('center', 'middle')
        """
        return self._text_align

    @text_align.setter
    def text_align(self, value: str) -> None:
        self._text_align = side_choice(value, 0, TEXT_ALIGNS, type(self).__name__)

    @property
    def lines(self) -> list[str]:
        """The lines as laid out now (a new list).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.TextBlock("first\\nsecond").lines
        ['first', 'second']
        """
        self.settle()
        text = self._text()
        return [] if text is None else [child.text_content for child in text.children
                                        if isinstance(child, TSpan)]

    def _baseline_point(self) -> Point:
        """Start of the first line's baseline in the block's own coordinates."""
        self.settle()
        text = self._text()
        if text is None:
            return Point(0.0, 0.0)
        return text.matrix.map(*text._baseline_point())

    def _text(self) -> Text | None:
        return next((child for child in self.slots if isinstance(child, Text)), None)

    def _style(self, text: Element) -> tuple[object, ...]:
        return tuple(text_family(text) if name == "font-family" else text.computed(name) for name in STYLE)

    def _narrowest(self, axis: int) -> float:
        """The least outer size along *axis* the block can wrap to (its longest word across, its height down)."""
        if axis == 1:
            return self._local_bbox().height
        text = self._text()
        if text is None:
            return 0.0
        style = self._style(text)
        longest = max((_width(style, word) for word in self._words.split()), default=0.0)
        return longest + edges(self._padding, user_scale(self)).horizontal

    def _wrap(self, width: float | None, style: tuple[object, ...]) -> list[str]:
        lines: list[str] = []
        for paragraph in self._words.split("\n"):
            words = paragraph.split()
            if width is None:
                lines.append(" ".join(words))
                continue
            current = ""
            for word in words:
                candidate = f"{current} {word}" if current else word
                if not current or _width(style, candidate) <= width + TOLERANCE:
                    current = candidate
                else:
                    lines.append(current)
                    current = word
            lines.append(current)
        if self._max_lines is not None and len(lines) > self._max_lines:
            lines = lines[:self._max_lines]
            last = lines[-1]
            mark = self._ellipsis
            if mark:
                while last and width is not None and _width(style, last + mark) > width + TOLERANCE:
                    last = last[:-1].rstrip()
                lines[-1] = last + mark
        return lines

    def arrange(self, children: list[Element], width: float | None, height: float | None) -> tuple[float, float]:
        """Place the children in the content box and return its size (see :meth:`Layout.arrange`)."""
        pad = self._pad
        text = self._text()
        if text is None:
            return 0.0, 0.0
        style = self._style(text)
        lines = self._wrap(width, style)
        if lines == [""]:
            lines = []
        size = font_size(text.computed("font-size", DEFAULT_FONT_SIZE))
        font = resolve_font(text_family(text), size,
                            font_weight(text.computed("font-weight", "normal")),
                            str(text.computed("font-style", "")) in ("italic", "oblique"), run_axes(text, size))
        metrics = font.getMetrics()
        ascent, descent = -metrics.fAscent, metrics.fDescent
        step = self.line_height * size
        across = width if width is not None else max((_width(style, line) for line in lines), default=0.0)
        x = round(pad.left + across * SHARES[self._text_align], DIGITS)
        first = pad.top + (step - (ascent + descent)) / 2 + ascent
        drawn = (tuple(lines), x, round(first, DIGITS), round(step, DIGITS), self._text_align)
        if drawn != self._drawn or len(text.children) != len(lines):
            text.clear()
            for index, line in enumerate(lines):
                text.add(TSpan(line, x=x, y=round(first + index * step, DIGITS)))
            anchor = ANCHORS[self._text_align]
            if anchor is None:
                text.attributes.pop("text-anchor", None)
            else:
                text.set("text-anchor", anchor)
            self._drawn = drawn
        return across, step * len(lines)
