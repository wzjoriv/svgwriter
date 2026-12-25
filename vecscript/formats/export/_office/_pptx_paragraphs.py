"""
PowerPoint text box contents: the box settings, styled runs and paragraphs, and automatic numbering.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from ._constants import ROMAN_NUMERALS, TEXT_INSETS

if TYPE_CHECKING:
    from ....model.color.color import Color

__all__ = ["BoxSettings", "TextParagraph", "TextRun", "number_label", "plain_paragraphs", "scaled"]


@dataclass(frozen=True)
class BoxSettings:
    """How a PowerPoint text box holds its text; kept on :class:`PptxText` so it survives a round trip.

    Attributes
    ----------
    insets : tuple of float
        Space inside the box, left, top, right and bottom, in user units.
    wrap : bool
        Whether lines wrap at the box width (``wrap="square"``) or run on (``wrap="none"``).
    anchor : {"t", "ctr", "b"}
        Where the text sits in the box height.
    autofit : {"none", "normal", "shape"}
        ``"normal"`` shrinks the text to fit the box, ``"shape"`` grows the box to fit the text.
    font_scale : float or None
        Share of the font sizes used by ``"normal"`` autofit; None measures the text to find it.
    line_reduction : float or None
        Share taken off the line spacing by ``"normal"`` autofit; None goes with `font_scale`.

    Examples
    --------
    >>> from vecscript.formats.export._office._pptx_paragraphs import BoxSettings
    >>> BoxSettings().insets
    (9.6, 4.8, 9.6, 4.8)
    """

    insets: tuple[float, float, float, float] = TEXT_INSETS
    wrap: bool = True
    anchor: str = "t"
    autofit: str = "none"
    font_scale: float | None = None
    line_reduction: float | None = None


@dataclass(frozen=True)
class TextRun:
    """A stretch of text in one font.

    Attributes
    ----------
    text : str
        The characters; ``"\\n"`` is a line break inside the paragraph.
    size : float
        Font size in user units, before any autofit scale.
    family : str or None
        Font family, or None to inherit.
    bold, italic : bool
        Weight and slant.
    fill : Color or None
        Text color, or None to inherit.
    kerning : bool
        Pair kerning on; False for ``font-kerning: none``.
    decorations : tuple of str
        ``"line-through"`` and ``"underline"`` when the run has them, sorted.
    outline : Color or None
        Color of the letters' outline (PowerPoint's text outline), or None for none.
    outline_width : float
        Width of that outline in user units.

    Examples
    --------
    >>> from vecscript.formats.export._office._pptx_paragraphs import TextRun
    >>> TextRun("hi", 24).bold
    False
    """

    text: str
    size: float
    family: str | None = None
    bold: bool = False
    italic: bool = False
    fill: Color | None = None
    kerning: bool = True
    decorations: tuple[str, ...] = ()
    outline: Color | None = None
    outline_width: float = 0.0


@dataclass(frozen=True)
class TextParagraph:
    """A paragraph of runs with its alignment, spacing, indent and bullet.

    Attributes
    ----------
    runs : tuple of TextRun
        The text in reading order.
    align : {"l", "ctr", "r", "just", "dist"}
        Placement of each line across the box.
    line_spacing : float
        Line spacing as a multiple of single spacing.
    line_points : float or None
        Exact distance between baselines in user units; overrides `line_spacing`.
    space_before, space_after : float
        Extra space above and below, in user units.
    level : int
        Outline level, 0 for the top.
    margin : float
        Left edge of the text, in user units from the inset.
    indent : float
        Shift of the first line from `margin` (negative for a hanging bullet).
    bullet : str or None
        A bullet character, or None.
    numbering : str or None
        An automatic numbering scheme (``"arabicPeriod"``, ...), or None.
    start_at : int
        First number of the numbering.
    size : float
        Font size of an empty paragraph, in user units.

    Examples
    --------
    >>> from vecscript.formats.export._office._pptx_paragraphs import TextParagraph, TextRun
    >>> TextParagraph((TextRun("a", 24),)).text
    'a'
    """

    runs: tuple[TextRun, ...] = ()
    align: str = "l"
    line_spacing: float = 1.0
    line_points: float | None = None
    space_before: float = 0.0
    space_after: float = 0.0
    level: int = 0
    margin: float = 0.0
    indent: float = 0.0
    bullet: str | None = None
    numbering: str | None = None
    start_at: int = 1
    size: float = 24.0

    @property
    def text(self) -> str:
        """The paragraph's characters."""
        return "".join(run.text for run in self.runs)


def number_label(scheme: str, value: int) -> str:
    """The label of item *value* in an automatic numbering *scheme*."""
    if scheme.startswith("alphaLc") or scheme.startswith("alphaUc"):
        label = ""
        count = value
        while count > 0:
            count, rest = divmod(count - 1, 26)
            label = chr(ord("a") + rest) + label
    elif scheme.startswith("romanLc") or scheme.startswith("romanUc"):
        label, count = "", value
        for amount, letters in ROMAN_NUMERALS:
            while count >= amount:
                label, count = label + letters, count - amount
    else:
        label = str(value)
    if "Uc" in scheme:
        label = label.upper()
    if scheme.endswith("ParenBoth"):
        return f"({label})"
    if scheme.endswith("ParenR"):
        return f"{label})"
    if scheme.endswith("Plain"):
        return label
    return f"{label}."


def plain_paragraphs(text: str, size: float, *, family: str | None = None, bold: bool = False,
                     italic: bool = False, fill: Color | None = None, align: str = "l",
                     kerning: bool = True) -> tuple[TextParagraph, ...]:
    """Paragraphs of one style, one per line of *text*.

    Parameters
    ----------
    text : str
        The words; ``"\\n"`` starts a new paragraph.
    size : float
        Font size in user units.
    family, bold, italic, fill, kerning, align
        The run style and paragraph alignment.

    Returns
    -------
    tuple of TextParagraph
        The paragraphs.

    Examples
    --------
    >>> from vecscript.formats.export._office._pptx_paragraphs import plain_paragraphs
    >>> [p.text for p in plain_paragraphs("a\\nb", 12)]
    ['a', 'b']
    """
    return tuple(TextParagraph((TextRun(line, size, family, bold, italic, fill, kerning),) if line else (), align=align,
                               size=size) for line in text.split("\n"))


def scaled(paragraph: TextParagraph, factor: float) -> TextParagraph:
    """*paragraph* with every length multiplied by *factor* (for a block drawn scaled on the page).

    Examples
    --------
    >>> from vecscript.formats.export._office._pptx_paragraphs import TextParagraph, TextRun, scaled
    >>> scaled(TextParagraph((TextRun("a", 10),), space_before=2), 2).runs[0].size
    20
    """
    return replace(paragraph, runs=tuple(replace(run, size=run.size * factor, outline_width=run.outline_width * factor)
                                         for run in paragraph.runs),
                   line_points=None if paragraph.line_points is None else paragraph.line_points * factor,
                   space_before=paragraph.space_before * factor, space_after=paragraph.space_after * factor,
                   margin=paragraph.margin * factor, indent=paragraph.indent * factor, size=paragraph.size * factor)

