"""
The LaTeX groups and text blocks that Office exports write as native equations and text boxes, placed on the page.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from ...._internal._constants import ASCIIMATH_SOURCE, LATEX_SOURCE, MATH_SIZE, MATHML_SOURCE
from ...._internal._tree import ancestors
from ._constants import LINE_HEIGHT

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["Equation", "TextBox", "split_equations", "take_text_blocks"]

BOLD_WEIGHT = 600
"""Weights from which a plain text block is written bold."""


@dataclass(frozen=True)
class Equation:
    """An equation group to write as an Office equation, placed on the page.

    Attributes
    ----------
    source : str
        The LaTeX or MathML math, known to convert to Office math.
    x, y, width, height : float
        The group's box on the page, in user units.
    size : float
        Font size on the page, in user units.
    mathml : bool
        Whether *source* is MathML rather than LaTeX. Defaults to False.
    label : str
        The alternative text (the group's ``aria-label``); defaults to *source*.

    Examples
    --------
    >>> from svgwriter.formats.export._office._layout import Equation
    >>> Equation("x", 0, 0, 10, 10, 12).size
    12
    >>> "<m:r>" in Equation("<math><mi>x</mi></math>", 0, 0, 1, 1, 12, mathml=True).omml()
    True
    """

    source: str
    x: float
    y: float
    width: float
    height: float
    size: float
    mathml: bool = False
    label: str = ""

    @property
    def alt_text(self) -> str:
        """The text read out for the equation: :attr:`label`, else :attr:`source`."""
        return self.label or self.source

    def omml(self, run_properties: str = "") -> str:
        """The ``<m:oMathPara>`` of the equation; see :func:`~svgwriter._internal._math._omml.latex_to_omml`."""
        from ...._internal._math._omml import latex_to_omml, mathml_to_omml

        return (mathml_to_omml if self.mathml else latex_to_omml)(self.source, run_properties)


def split_equations(document: Document) -> tuple[Document, list[Equation]]:
    """A copy of *document* without the LaTeX groups that convert to Office math, and those equations.

    Groups made by :mod:`svgwriter.math` carry their source; each one whose
    source converts is taken out of the copy and returned as an
    :class:`Equation`. Groups that do not convert stay in the copy as outlines.

    Parameters
    ----------
    document : Document
        The drawing; it is not changed.

    Returns
    -------
    tuple of (Document, list of Equation)
        The remaining drawing and the equations in document order.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._layout import split_equations
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.add(svg.latex("x^2", engine="mathtext")).place(20, 20)
    >>> rest, found = split_equations(doc)
    >>> len(rest), [e.source for e in found]
    (0, ['x^2'])
    """
    from ...._internal._render._rendering import page_box
    from ....document import Document
    copy = Document(root=document.root.clone(), theme=document.theme)
    equations: list[Equation] = []
    for group in [element for element in copy.root.iter() if _source(element) is not None]:
        if any(_source(ancestor) is not None for ancestor in ancestors(group)):
            continue
        source = str(_source(group))
        box, scale = page_box(copy, group)
        if box is None or group.parent is None:
            continue
        if group.get(ASCIIMATH_SOURCE) is not None:
            from ...._internal._math._asciimath import asciimath_to_mathml

            source = asciimath_to_mathml(source)
        equation = Equation(source, box.x, box.y, box.width, box.height, float(group.get(MATH_SIZE) or 0) * scale,
                            mathml=group.get(LATEX_SOURCE) is None, label=str(group.get("aria-label") or ""))
        try:
            equation.omml()
        except (ValueError, ImportError):
            continue
        equations.append(equation)
        group.parent.remove(group)
    return copy, equations


@dataclass(frozen=True)
class TextBox:
    """A text block to write as a native PowerPoint text box, placed on the page.

    Attributes
    ----------
    paragraphs : tuple of TextParagraph
        The styled text, lengths in page units.
    settings : BoxSettings
        Insets (in page units), wrap, anchor and autofit.
    fitted : tuple of float
        The font scale and line spacing reduction the block was drawn with.
    x, y, width, height : float
        The box before rotation, in page units.
    angle : float
        Rotation about the box center, in degrees.
    source : Element
        The block, for animations tied to it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._layout import take_text_blocks
    >>> doc = svg.Document(200, 100)
    >>> _ = doc.add(svg.TextBlock("one two three", width=80, font_size=12)).translate(10, 20)
    >>> box = take_text_blocks(doc)[0]
    >>> (box.x, box.y, box.width, box.settings.wrap)
    (10.0, 20.0, 80.0, True)
    """

    paragraphs: tuple[Any, ...]
    settings: Any
    fitted: tuple[float, float]
    x: float
    y: float
    width: float
    height: float
    angle: float
    source: Element


def take_text_blocks(document: Document) -> list[TextBox]:
    """The text blocks of *document* as :class:`TextBox` placements, their text hidden in *document*.

    Every :class:`~svgwriter.TextBlock` (and PowerPoint text read back as one) becomes a box;
    its lines are hidden with ``display="none"`` so a flattened copy draws only its background.
    Call it on a copy.

    Parameters
    ----------
    document : Document
        A copy of the drawing; its text blocks' text is hidden.

    Returns
    -------
    list of TextBox
        The boxes in document order.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._layout import take_text_blocks
    >>> doc = svg.Document(200, 100)
    >>> _ = doc.add(svg.TextBlock("a\\nb", font_size=10))
    >>> [p.text for p in take_text_blocks(doc)[0].paragraphs]
    ['a', 'b']
    """
    from ....model.layout import TextBlock

    boxes = []
    with document._prepared():
        for block in [element for element in document.root.iter() if isinstance(element, TextBlock)]:
            text = block._text()
            if text is None or text.get("display") == "none" or not block.text_content.strip():
                continue
            box = _text_box(document, block)
            if box is not None:
                boxes.append(box)
                text.set("display", "none")
    return boxes


def _text_box(document: Document, block: Any) -> TextBox | None:
    """The page placement and PowerPoint settings of one text block."""
    from ...._internal._render._layers import ancestry
    from ...._internal._render._rendering import view_matrix
    from ....ops._render import page_size
    from ._pptx_paragraphs import scaled
    from ._pptx_text import PptxText

    local = block.local_bbox
    width, height = page_size(document)
    matrix = view_matrix(document, width, height) @ ancestry(block, document.root)[0]
    stretch = math.sqrt(abs(matrix.determinant))
    if stretch <= 0 or local.width <= 0:
        return None
    if isinstance(block, PptxText):
        paragraphs, settings, fitted = block.paragraphs, block.settings, block.fitted
    else:
        paragraphs, settings = _plain_block(block)
        fitted = (1.0, 0.0)
    settings = replace(settings, insets=tuple(side * stretch for side in settings.insets))
    center = matrix.map(local.x + local.width / 2, local.y + local.height / 2)
    box_width, box_height = local.width * stretch, local.height * stretch
    return TextBox(tuple(scaled(paragraph, stretch) for paragraph in paragraphs), settings, fitted,
                   center.x - box_width / 2, center.y - box_height / 2, box_width, box_height,
                   math.degrees(math.atan2(matrix.b, matrix.a)), block)


def _plain_block(block: Any) -> tuple[tuple[Any, ...], Any]:
    """The paragraphs and settings of a plain :class:`~svgwriter.TextBlock`, from its computed font."""
    from ...._internal._constants import DEFAULT_FONT_SIZE
    from ...._internal._typography._font_constants import KERNING_OFF
    from ...._internal._typography._fonts import font_size, font_weight
    from ....model.color.color import Color
    from ._pptx_paragraphs import BoxSettings, plain_paragraphs

    text = block._text()
    size = font_size(text.computed("font-size", DEFAULT_FONT_SIZE))
    family = text.computed("font-family")
    try:
        fill = Color.from_string(str(text.computed("fill", "black")))
    except (ValueError, TypeError):
        fill = None
    words = block.text_content
    if block.max_lines is not None:
        words = "\n".join(block.lines)
    pad = block._edges()
    paragraphs = plain_paragraphs(words, size, family=None if family is None else str(family),
                                  bold=font_weight(text.computed("font-weight", "normal")) >= BOLD_WEIGHT,
                                  italic=str(text.computed("font-style", "")) in ("italic", "oblique"), fill=fill,
                                  align={"center": "ctr", "end": "r"}.get(block.text_align, "l"),
                                  kerning=str(text.computed("font-kerning", "auto")).strip() != KERNING_OFF)
    outline = _outline(text)
    if outline is not None:
        paragraphs = tuple(replace(paragraph, runs=tuple(replace(run, outline=outline[0], outline_width=outline[1])
                                                         for run in paragraph.runs)) for paragraph in paragraphs)
    spacing = block.line_height / LINE_HEIGHT
    if spacing != 1.0:
        paragraphs = tuple(replace(paragraph, line_spacing=spacing) for paragraph in paragraphs)
    return paragraphs, BoxSettings((pad.left, pad.top, pad.right, pad.bottom))


def _outline(text: Element) -> tuple[Any, float] | None:
    """The stroke color and width of a block's text, or None when it is not outlined."""
    from ....model.color.color import Color

    width = float(str(text.computed("stroke-width", 1.0) or 0.0))
    paint = str(text.computed("stroke", "none")).strip()
    if paint in ("none", "") or width <= 0:
        return None
    try:
        return Color.from_string(paint), width
    except (ValueError, TypeError):
        return None


def _source(element: Element) -> object:
    """The LaTeX, MathML or AsciiMath source an equation group keeps, or None."""
    return next((found for key in (LATEX_SOURCE, MATHML_SOURCE, ASCIIMATH_SOURCE)
                 if (found := element.get(key)) is not None), None)
