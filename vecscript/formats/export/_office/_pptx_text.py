"""
PowerPoint text boxes as wrapping text: the block that lays out styled paragraphs inside the box.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any

from ...._internal._component import component, describe_component, keeps_constructor
from ...._internal._typography._font_constants import KERNING_OFF
from ....model.elements import TSpan
from ....model.layout import TextBlock
from ._constants import (
    ALIGN_SHARES,
    ANCHOR_SHARES,
    ASCENT,
    JUSTIFIED,
    LINE_HEIGHT,
    SHRINK_STEPS,
    TEXT_DIGITS,
    WORD_SPACE_RE,
)
from ._pptx_paragraphs import BoxSettings, TextParagraph, TextRun, number_label, plain_paragraphs
from ._pptx_textbox import ascent_share

__all__ = ["PptxText"]


@dataclass
class _Line:
    pieces: list[tuple[str, TextRun]] = field(default_factory=list)
    width: float = 0.0
    size: float = 0.0


def _style(run: TextRun, scale: float) -> tuple[object, ...]:
    """The measuring key of *run* at *scale* (the values of :data:`vecscript.model.layout._text.STYLE`)."""
    return (run.family, round(run.size * scale, TEXT_DIGITS), "bold" if run.bold else None,
            "italic" if run.italic else None, None, None, None, None, None, None)


def _space(run: TextRun, scale: float) -> float:
    style = _style(run, scale)
    return max(TextBlock._line_width(style, "n n") - 2 * TextBlock._line_width(style, "n"), 0.0)


_DERIVED = frozenset({"text", "padding", "width", "height"})
"""Layout options a box takes from its paragraphs and settings, not saved twice."""

@component("formats.pptx_text")
class PptxText(TextBlock):
    """A PowerPoint text box: styled paragraphs wrapped inside the box, with its PowerPoint settings.

    The block is the box itself (its `width` and `height`, `padding` from the insets); the
    paragraphs wrap at the inner width, sit at the vertical anchor and shrink to fit under
    ``"normal"`` autofit. The settings stay on :attr:`settings` so a PowerPoint export writes the
    same box back.

    Parameters
    ----------
    paragraphs : sequence of TextParagraph
        The text.
    settings : BoxSettings, optional
        The box's insets, wrap, anchor and autofit. Defaults to PowerPoint's defaults.
    width, height : float, optional
        The box size; None fits the text (``"shape"`` autofit leaves `height` None).
    **kwargs
        Other :class:`~vecscript.TextBlock` and ``<g>`` arguments.

    Examples
    --------
    >>> from vecscript.formats.export._office._pptx_paragraphs import plain_paragraphs
    >>> from vecscript.formats.export._office._pptx_text import PptxText
    >>> box = PptxText(plain_paragraphs("one two three four five six", 16), width=80, height=100)
    >>> len(box.lines) > 1, box.bbox.height
    (True, 100.0)
    """

    _laid: tuple[object, ...] | None = None
    _fitted: tuple[float, float] = (1.0, 0.0)

    def __init__(self, paragraphs: tuple[TextParagraph, ...] | list[TextParagraph],
                 settings: BoxSettings | None = None, *, width: float | None = None,
                 height: float | None = None, **kwargs: Any) -> None:
        self.paragraphs = tuple(paragraphs)
        self.settings = settings or BoxSettings()
        left, top, right, bottom = self.settings.insets
        kwargs.setdefault("padding", (top, right, bottom, left))
        super().__init__("\n".join(p.text for p in self.paragraphs), width=width, height=height, **kwargs)

    def to_params(self) -> dict[str, Any] | None:
        """The paragraphs, box settings and size as data (saved in SVG files, so the box opens as itself).

        Returns
        -------
        dict or None
            The parameters; None for a subclass with its own constructor.

        Examples
        --------
        >>> from vecscript.formats.export._office._pptx_paragraphs import plain_paragraphs
        >>> from vecscript.formats.export._office._pptx_text import PptxText
        >>> sorted(PptxText(plain_paragraphs("a", 16), width=50, stroke="red").to_params())
        ['height', 'paragraphs', 'settings', 'stroke', 'width']
        """
        if not keeps_constructor(self):
            return None
        paragraphs = [{**{f.name: getattr(p, f.name) for f in fields(p) if f.name != "runs"},
                       "runs": [asdict(run) | {"fill": run.fill, "outline": run.outline} for run in p.runs]} for p in self.paragraphs]
        options = {key: value for key, value in self._component_options().items() if key not in _DERIVED}
        return {"paragraphs": paragraphs, "settings": asdict(self.settings), **options, "width": self.width,
                "height": self.height}

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> PptxText:
        """Build a box from :meth:`to_params` data.

        Parameters
        ----------
        params : dict
            The saved parameters.

        Returns
        -------
        PptxText
            The box.

        Examples
        --------
        >>> from vecscript.formats.export._office._pptx_paragraphs import plain_paragraphs
        >>> from vecscript.formats.export._office._pptx_text import PptxText
        >>> box = PptxText(plain_paragraphs("a b", 16), width=50)
        >>> PptxText.from_params(box.to_params()).text_content
        'a b'
        """
        paragraphs = []
        for data in params["paragraphs"]:
            runs = tuple(TextRun(**run) for run in data["runs"])
            paragraphs.append(TextParagraph(**{**data, "runs": runs}))
        settings = dict(params["settings"])
        settings["insets"] = tuple(settings["insets"])
        options = {key: value for key, value in params.items() if key not in ("paragraphs", "settings")}
        return cls(paragraphs, BoxSettings(**settings), **options)

    @property
    def paragraphs(self) -> tuple[TextParagraph, ...]:
        """The styled paragraphs.

        Examples
        --------
        >>> from vecscript.formats.export._office._pptx_paragraphs import plain_paragraphs
        >>> from vecscript.formats.export._office._pptx_text import PptxText
        >>> [p.text for p in PptxText(plain_paragraphs("a\\nb", 16)).paragraphs]
        ['a', 'b']
        """
        return self._paragraphs

    @paragraphs.setter
    def paragraphs(self, value: tuple[TextParagraph, ...] | list[TextParagraph]) -> None:
        self._paragraphs = tuple(value)
        self.text_content = "\n".join(p.text for p in self._paragraphs)

    @property
    def settings(self) -> BoxSettings:
        """The PowerPoint box settings: insets, wrap, anchor and autofit.

        Examples
        --------
        >>> from vecscript.formats.export._office._pptx_paragraphs import BoxSettings, plain_paragraphs
        >>> from vecscript.formats.export._office._pptx_text import PptxText
        >>> PptxText(plain_paragraphs("a", 16), BoxSettings(anchor="b")).settings.anchor
        'b'
        """
        return self._settings

    @settings.setter
    def settings(self, value: BoxSettings) -> None:
        self._settings = value

    @property
    def fitted(self) -> tuple[float, float]:
        """The font scale and line spacing reduction the text is drawn with (1 and 0 unless autofit shrinks it).

        Examples
        --------
        >>> from vecscript.formats.export._office._pptx_paragraphs import BoxSettings, plain_paragraphs
        >>> from vecscript.formats.export._office._pptx_text import PptxText
        >>> PptxText(plain_paragraphs("a", 16), BoxSettings(autofit="normal", font_scale=0.5)).fitted
        (0.5, 0.0)
        """
        self.settle()
        return self._fitted

    @property
    def lines(self) -> list[str]:
        """The lines as laid out now, bullets included (a new list)."""
        self.settle()
        text = self._text()
        if text is None:
            return []
        lines: list[str] = []
        baseline = None
        for child in text.children:
            if not isinstance(child, TSpan):
                continue
            if child.get("y") is not None and child.get("y") != baseline:
                baseline = child.get("y")
                lines.append("")
            elif child.get("x") is not None and lines:
                lines[-1] += " "
            if lines:
                lines[-1] += child.text_content
        return [line.strip() for line in lines]

    def _narrowest(self, axis: int) -> float:
        if axis == 1:
            return self._local_bbox().height
        longest = max((TextBlock._line_width(_style(run, 1.0), word) for p in self.paragraphs for run in p.runs
                       for word in run.text.split()), default=0.0)
        left, _, right, _ = self.settings.insets
        return longest + left + right

    def _labels(self) -> list[str | None]:
        """Each paragraph's bullet or number."""
        labels: list[str | None] = []
        counters: dict[int, int] = {}
        for paragraph in self.paragraphs:
            if paragraph.numbering is not None:
                count = counters.get(paragraph.level, paragraph.start_at - 1) + 1
                counters[paragraph.level] = count
                counters = {level: value for level, value in counters.items() if level <= paragraph.level}
                labels.append(number_label(paragraph.numbering, count))
            else:
                counters.pop(paragraph.level, None)
                labels.append(paragraph.bullet)
        return labels

    def _break(self, paragraph: TextParagraph, width: float | None, scale: float) -> list[_Line]:
        """The lines of *paragraph* wrapped at *width* (None runs on)."""
        lines = [_Line()]
        space: tuple[str, TextRun] | None = None
        word: list[tuple[str, TextRun]] = []

        def room() -> float | None:
            if width is None:
                return None
            return max(width - paragraph.margin - (paragraph.indent if len(lines) == 1 else 0.0), 0.0)

        def place() -> None:
            nonlocal space
            if not word:
                return
            line = lines[-1]
            size = sum(TextBlock._line_width(_style(run, scale), text) for text, run in word)
            gap = _space(space[1], scale) if space is not None and line.pieces else 0.0
            limit = room()
            if line.pieces and limit is not None and line.width + gap + size > limit + 0.01:
                lines.append(_Line())
                line, gap = lines[-1], 0.0
            if gap:
                line.pieces.append(space)  # type: ignore[arg-type]
            line.pieces += word
            line.width += gap + size
            line.size = max(line.size, *(run.size * scale for _, run in word))
            word.clear()
            space = None

        for run in paragraph.runs:
            for chunk in WORD_SPACE_RE.split(run.text):
                if not chunk:
                    continue
                if not chunk.isspace():
                    word.append((chunk, run))
                    continue
                place()
                for _ in range(chunk.count("\n")):
                    lines[-1].size = lines[-1].size or run.size * scale
                    lines.append(_Line())
                space = (" ", run)
        place()
        for line in lines:
            line.size = line.size or paragraph.size * scale
        return lines

    def _paragraph_lines(self, width: float | None, scale: float, reduction: float) -> list[tuple[TextParagraph, str | None,
                                                                                         list[_Line], float]]:
        """Every paragraph broken into lines at *scale*, with its label and line step."""
        laid = []
        for paragraph, label in zip(self.paragraphs, self._labels(), strict=True):
            lines = self._break(paragraph, width if self.settings.wrap else None, scale)
            laid.append((paragraph, label, lines, max(paragraph.line_spacing - reduction, 0.1)))
        return laid

    def _extent(self, laid: list[tuple[TextParagraph, str | None, list[_Line], float]], scale: float) -> float:
        total = 0.0
        for index, (paragraph, _, lines, spacing) in enumerate(laid):
            if index:
                total += paragraph.space_before
            for line in lines:
                total += paragraph.line_points if paragraph.line_points is not None else line.size * LINE_HEIGHT * spacing
            if index < len(laid) - 1:
                total += paragraph.space_after
        return total

    def arrange(self, children: list[Any], width: float | None, height: float | None) -> tuple[float, float]:
        """Place the children in the content box and return its size (see :meth:`Layout.arrange`)."""
        pad = self._pad
        text = self._text()
        if text is None:
            return 0.0, 0.0
        settings = self.settings
        steps: tuple[tuple[float, float], ...] = ((1.0, 0.0),)
        if settings.autofit == "normal":
            if settings.font_scale is not None or settings.line_reduction is not None:
                steps = ((settings.font_scale or 1.0, settings.line_reduction or 0.0),)
            elif height is not None:
                steps = SHRINK_STEPS
        for font_scale, reduction in steps:
            laid = self._paragraph_lines(width, font_scale, reduction)
            used = self._extent(laid, font_scale)
            if height is None or used <= height + 0.01:
                break
        self._fitted = (font_scale, reduction)
        across = width if width is not None else max(
            (line.width + p.margin for p, _, lines, _ in laid for line in lines), default=0.0)
        top = pad.top + (max(height - used, 0.0) * ANCHOR_SHARES.get(settings.anchor, 0.0)
                         if height is not None else 0.0)
        key = (repr(laid), round(across, TEXT_DIGITS), round(top, TEXT_DIGITS), round(pad.left, TEXT_DIGITS))
        if key == self._laid and len(text.children):
            return across, used if height is None else height
        text.clear()
        text.attributes.pop("text-anchor", None)
        text.set("xml:space", "preserve")
        y = top
        for index, (paragraph, label, lines, spacing) in enumerate(laid):
            if index:
                y += paragraph.space_before
            for number, line in enumerate(lines):
                step = paragraph.line_points if paragraph.line_points is not None else line.size * LINE_HEIGHT * spacing
                lead = line.pieces[0][1] if line.pieces else (paragraph.runs[0] if paragraph.runs else None)
                below = 1.0 - (ascent_share(lead.family, bold=lead.bold, italic=lead.italic) if lead is not None
                               else ASCENT / LINE_HEIGHT)
                baseline = round(y + step - LINE_HEIGHT * below * line.size, TEXT_DIGITS)
                shift = paragraph.margin + (paragraph.indent if number == 0 else 0.0)
                free = (across - shift - line.width) if width is not None else 0.0
                x = round(pad.left + shift + max(free, 0.0) * ALIGN_SHARES.get(paragraph.align, 0.0), TEXT_DIGITS)
                if number == 0 and label is not None and lead is not None:
                    mark = TSpan(label, x=round(pad.left + paragraph.margin + paragraph.indent, TEXT_DIGITS), y=baseline)
                    _apply(mark, lead, font_scale)
                    text.add(mark)
                    x = max(x, round(pad.left + paragraph.margin, TEXT_DIGITS)) if paragraph.indent < 0 else x + round(
                        TextBlock._line_width(_style(lead, font_scale), label + " "), TEXT_DIGITS)
                spaces = sum(chunk == " " for chunk, _ in line.pieces)
                spread = 0.0
                if (paragraph.align in JUSTIFIED and width is not None and spaces
                        and (paragraph.align == "dist" or number < len(lines) - 1)):
                    spread = max(free - (x - pad.left - shift), 0.0) / spaces
                if spread:
                    for span in _justified(line.pieces, x, baseline, spread, font_scale):
                        text.add(span)
                    y += step
                    continue
                glyphs = sum(len(chunk) for chunk, _ in line.pieces)
                letters = 0.0
                if paragraph.align == "dist" and width is not None and not spaces and glyphs > 1:
                    # A one-word line has no spaces to widen, so distributed alignment spreads its letters.
                    letters = round(max(free - (x - pad.left - shift), 0.0) / (glyphs - 1), TEXT_DIGITS)
                for position, (chunk, run) in enumerate(_merged(line.pieces)):
                    span = TSpan(chunk, x=x, y=baseline) if position == 0 else TSpan(chunk)
                    _apply(span, run, font_scale)
                    if letters:
                        span.set("letter-spacing", letters)
                    text.add(span)
                y += step
            if index < len(laid) - 1:
                y += paragraph.space_after
        self._laid = key
        return across, used if height is None else height


def _merged(pieces: list[tuple[str, TextRun]]) -> list[tuple[str, TextRun]]:
    """Neighboring pieces in the same run joined into one."""
    merged: list[tuple[str, TextRun]] = []
    for chunk, run in pieces:
        if merged and merged[-1][1] is run:
            merged[-1] = (merged[-1][0] + chunk, run)
        else:
            merged.append((chunk, run))
    return merged


def _justified(pieces: list[tuple[str, TextRun]], x: float, baseline: float, spread: float,
               scale: float) -> list[TSpan]:
    """The words of a justified line, each placed after the one before with *spread* added to every space."""
    spans: list[TSpan] = []
    cursor, placed = x, True
    for chunk, run in pieces:
        if chunk == " ":
            cursor += _space(run, scale) + spread
            placed = True
            continue
        span = TSpan(chunk, x=round(cursor, TEXT_DIGITS), y=baseline) if placed else TSpan(chunk)
        _apply(span, run, scale)
        spans.append(span)
        cursor += TextBlock._line_width(_style(run, scale), chunk)
        placed = False
    return spans


def _apply(span: TSpan, run: TextRun, scale: float) -> None:
    """Give *span* the font of *run* at *scale*."""
    span.set("font-size", round(run.size * scale, TEXT_DIGITS))
    if run.family:
        span.set("font-family", run.family)
    if run.bold:
        span.set("font-weight", "bold")
    if run.italic:
        span.set("font-style", "italic")
    if run.fill is not None:
        span.set("fill", run.fill)
    if not run.kerning:
        span.set("font-kerning", KERNING_OFF)
    if run.decorations:
        span.set("text-decoration", " ".join(run.decorations))
    if run.outline is not None and run.outline_width > 0:
        span.set("stroke", run.outline)
        span.set("stroke-width", round(run.outline_width * scale, TEXT_DIGITS))


describe_component(PptxText, category="office",
                   preview=lambda: PptxText(plain_paragraphs("Text box", 14), width=90, stroke="#94a3b8"))
