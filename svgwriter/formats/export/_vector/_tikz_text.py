"""
TikZ text: which texts LaTeX typesets, and the ``\\node`` each run becomes.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ...._internal._constants import GENERIC_FAMILIES
from ...._internal._numbers import format_number
from ._constants import (
    ANGLE_EPSILON,
    LATEX_SPECIALS,
    LATEX_TEXT,
    LINE_SPREAD,
    MONOSPACE_WORDS,
    SERIF_WORDS,
    TIKZ_FONT_COMMENT,
    TIKZ_FONT_PRECISION,
    TIKZ_PRECISION,
)

if TYPE_CHECKING:
    from ...._internal._flat._text_runs import TextRun
    from ....model.color.color import Color

__all__ = ["text_node", "tikz_number", "typeset"]


def typeset(text: Any) -> bool:
    """Whether LaTeX typesets *text* as it looks, so it stays a ``\\node``; other text is drawn as its outlines.

    It does when the renderer would draw it as real glyphs (plain colors, no decoration, filter or mask),
    nothing in it is stroked (LaTeX fills glyphs only) and every character is one LaTeX sets with its
    standard fonts (Latin letters, the common punctuation and symbols), so the file compiles with any engine.
    Emoji do not count: they are drawn as shapes beside the node, whose runs leave them out.

    Parameters
    ----------
    text : Text
        A ``<text>`` element of the render tree (styles resolved).

    Returns
    -------
    bool
        True to write it as a node.

    Examples
    --------
    >>> import svgwriter as svg
    >>> typeset(svg.Text("Café", fill="red")), typeset(svg.Text("日本")), typeset(svg.Text("a", stroke="red"))
    (True, False, False)
    """
    from ...._internal._render._rendering import native_text
    from ....model.attributes.cascade import computed

    if not _latex_text(text) or not native_text(text):
        return False
    return all(str(computed(part, "stroke", "none", [])) == "none" for part in (text, *text.iter()))


def tikz_number(value: float) -> str:
    """*value* written for TikZ, rounded to the precision its coordinates use.

    Parameters
    ----------
    value : float
        The number.

    Returns
    -------
    str
        The shortest form, without a trailing ``.0``.

    Examples
    --------
    >>> tikz_number(2.0), tikz_number(0.1 + 0.2)
    ('2', '0.3')
    """
    return format_number(value, TIKZ_PRECISION)


def text_node(run: TextRun, color: Callable[[Color], str], tex_pt: float) -> str:
    """A text run as a ``\\node`` anchored at its baseline start, sized, colored and turned like the SVG.

    LaTeX picks the family by kind (serif, sans or monospace); a named font is kept in a trailing comment.

    Parameters
    ----------
    run : TextRun
        The run, with a fill.
    color : callable
        The xcolor name of a color.
    tex_pt : float
        User units per TeX point.

    Returns
    -------
    str
        One line of TikZ.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._text_runs import text_runs
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.text("Hi", x=2, y=15, font_size=10)
    >>> text_node(text_runs(doc)[0], lambda c: "black", 1.0).split("] at ")[1]
    '(2,15) {Hi};% font-family: Helvetica'
    """
    matrix = run.matrix
    size = run.size * math.sqrt(abs(matrix.determinant)) / tex_pt
    angle = math.degrees(math.atan2(matrix.b, matrix.a))
    exact = format_number(size, TIKZ_FONT_PRECISION)
    leading = format_number(float(exact) * LINE_SPREAD, TIKZ_FONT_PRECISION)
    font = f"\\fontsize{{{exact}}}{{{leading}}}\\selectfont"
    font += _family(run.family)
    font += "\\bfseries" if run.bold else ""
    font += "\\itshape" if run.italic else ""
    options = ["anchor=base west", "inner sep=0pt", "outer sep=0pt", f"font={font}"]
    if run.fill is not None:
        options.append(f"text={color(run.fill)}")
    if run.opacity < 1:
        options.append(f"text opacity={tikz_number(run.opacity)}")
    if abs(angle) > ANGLE_EPSILON:
        options.append(f"rotate={tikz_number(-angle)}")
    named = _named_family(run.family)
    comment = f"% {TIKZ_FONT_COMMENT}{named}" if named else ""
    return f"  \\node[{', '.join(options)}] at ({tikz_number(matrix.e)},{tikz_number(matrix.f)}) {{{_escape(run.text)}}};{comment}"


def _latex_text(text: Any) -> bool:
    """Whether LaTeX sets every character of *text* outside its emoji."""
    if all(_latex_char(char) for char in text.text_content):
        return True
    skip = 0
    for box in text.glyph_boxes():
        if skip:
            skip -= 1
        elif box.color is not None:
            skip = len(box.color.text) - 1
        elif not _latex_char(box.char):
            return False
    return True


def _latex_char(char: str) -> bool:
    code = ord(char)
    return any(low <= code <= high for low, high in LATEX_TEXT) or char in "\n\t"


def _escape(text: str) -> str:
    return "".join(LATEX_SPECIALS.get(char, char) for char in text)


def _family(family: str) -> str:
    """The LaTeX family switch for a CSS family list: monospace, serif, else sans-serif."""
    names = family.lower()
    if any(word in names for word in MONOSPACE_WORDS):
        return r"\ttfamily"
    if any(word in names for word in SERIF_WORDS) or ("serif" in names and "sans" not in names):
        return r"\rmfamily"
    return r"\sffamily"


def _named_family(family: str) -> str | None:
    """The first font name of a CSS family list, or None when it starts with a generic family."""
    first = family.split(",")[0].strip().strip("'\"")
    return first if first and first.lower() not in GENERIC_FAMILIES else None
