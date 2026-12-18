"""
PowerPoint text out: text runs, text blocks and equations as editable text boxes.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any
from xml.sax.saxutils import escape

from ._constants import (
    A14_NS,
    A_NS,
    ALPHA_SCALE,
    ASCENT,
    EMU_PER_POINT,
    GENERIC_FONTS,
    KERN_ALL,
    KERN_NONE,
    LINE_HEIGHT,
    MATH_FONT,
    MC_NS,
)
from ._drawingml import _a

if TYPE_CHECKING:
    from ._layout import Equation, TextBox
    from ._pptx_paragraphs import TextParagraph, TextRun
    from ._pptx_shapes import Place


def textbox(slide: Any, run: Any, place: Place) -> Any:
    """One text run as an editable, unwrapped text box whose first baseline sits on the run's baseline."""
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_AUTO_SIZE
    from pptx.util import Pt

    left, top, width, height, angle, size = text_box(run)
    box = slide.shapes.add_textbox(*place.emu(left, top, width, height))
    box.rotation = angle
    frame = box.text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.word_wrap = False
    frame.auto_size = MSO_AUTO_SIZE.NONE
    text_run = frame.paragraphs[0].add_run()
    text_run.text = run.text
    font = text_run.font
    font.size = Pt(size * place.scale / EMU_PER_POINT)
    font.name = office_family(run.family)
    font.bold, font.italic = run.bold, run.italic
    kern = KERN_ALL if run.source is None or kerns(run.source) else KERN_NONE
    text_run._r.get_or_add_rPr().set("kern", kern)  # noqa: SLF001 - python-pptx exposes no kerning
    if run.fill is not None:
        font.color.rgb = RGBColor(*run.fill.uint8[:3])
        if run.opacity < 1:
            fill = font.color._color._xClr  # noqa: SLF001 - python-pptx exposes no text alpha
            alpha = fill.makeelement(_a("alpha"), {"val": str(round(run.opacity * ALPHA_SCALE))})
            fill.append(alpha)
    return box



def kerns(source: Any) -> bool:
    """Whether the text *source* kerns, as measured: its ``font-kerning`` is not ``none``.

    Parameters
    ----------
    source : Element
        The ``<text>`` a run belongs to.

    Returns
    -------
    bool
        False only for ``font-kerning: none``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._pptx_textbox import kerns
    >>> kerns(svg.text("AV")), kerns(svg.text("AV", style="font-kerning: none"))
    (True, False)
    """
    from ...._internal._typography._font_constants import KERNING_OFF
    from ....model.attributes.cascade import computed

    return str(computed(source, "font-kerning", "auto")).strip() != KERNING_OFF

def text_frame(slide: Any, box: TextBox, place: Place) -> Any:
    """A text block as one editable PowerPoint text box with its wrap, insets, anchor, autofit and paragraphs."""
    from pptx.oxml import parse_xml

    shape = slide.shapes.add_textbox(*place.emu(box.x, box.y, box.width, box.height))
    shape.rotation = box.angle
    settings = box.settings
    body = shape.text_frame._txBody  # noqa: SLF001 - the body properties are written whole
    left, top, right, bottom = (round(side * place.scale) for side in settings.insets)
    fit = "<a:noAutofit/>"
    if settings.autofit == "shape":
        fit = "<a:spAutoFit/>"
    elif settings.autofit == "normal":
        font_scale, reduction = box.fitted
        fit = "<a:normAutofit" + (f' fontScale="{round(font_scale * ALPHA_SCALE)}"' if font_scale < 1 else "") + (
            f' lnSpcReduction="{round(reduction * ALPHA_SCALE)}"' if reduction > 0 else "") + "/>"
    properties = parse_xml(
        f'<a:bodyPr xmlns:a="{A_NS}" wrap="{"square" if settings.wrap else "none"}" lIns="{left}" tIns="{top}" '
        f'rIns="{right}" bIns="{bottom}" rtlCol="0" anchor="{settings.anchor}">{fit}</a:bodyPr>')
    body.replace(body.find(_a("bodyPr")), properties)
    for paragraph in body.findall(_a("p")):
        body.remove(paragraph)
    for paragraph in box.paragraphs:
        body.append(parse_xml(_paragraph_xml(paragraph, place.scale)))
    return shape


def _paragraph_xml(paragraph: TextParagraph, scale: float) -> str:
    """One ``<a:p>`` with its alignment, indent, spacing, bullet and runs (lengths in page units at *scale* EMU each)."""
    def points(length: float) -> int:
        return round(length * scale / EMU_PER_POINT * 100)

    attributes = f' marL="{round(paragraph.margin * scale)}" indent="{round(paragraph.indent * scale)}"'
    if paragraph.level:
        attributes += f' lvl="{paragraph.level}"'
    attributes += f' algn="{paragraph.align}"'
    inner = ""
    if paragraph.line_points is not None:
        inner += f'<a:lnSpc><a:spcPts val="{points(paragraph.line_points)}"/></a:lnSpc>'
    elif paragraph.line_spacing != 1.0:
        inner += f'<a:lnSpc><a:spcPct val="{round(paragraph.line_spacing * ALPHA_SCALE)}"/></a:lnSpc>'
    if paragraph.space_before:
        inner += f'<a:spcBef><a:spcPts val="{points(paragraph.space_before)}"/></a:spcBef>'
    if paragraph.space_after:
        inner += f'<a:spcAft><a:spcPts val="{points(paragraph.space_after)}"/></a:spcAft>'
    if paragraph.bullet is not None:
        inner += f'<a:buChar char="{escape(paragraph.bullet, {chr(34): "&quot;"})}"/>'
    elif paragraph.numbering is not None:
        start = f' startAt="{paragraph.start_at}"' if paragraph.start_at != 1 else ""
        inner += f'<a:buAutoNum type="{paragraph.numbering}"{start}/>'
    else:
        inner += "<a:buNone/>"
    runs = "".join(_run_xml(run, points) for run in paragraph.runs)
    end = f'<a:endParaRPr lang="en-US" sz="{points(paragraph.size)}" dirty="0"/>'
    return f'<a:p xmlns:a="{A_NS}"><a:pPr{attributes}>{inner}</a:pPr>{runs}{end}</a:p>'


def _run_xml(run: TextRun, points: Any) -> str:
    """One ``<a:r>`` (or ``<a:br>`` for a line break) with its font."""
    tag = "br" if run.text == "\n" else "r"
    flags = (' b="1"' if run.bold else "") + (' i="1"' if run.italic else "")
    inner = ""
    if run.fill is not None:
        red, green, blue, _ = run.fill.uint8
        alpha = f'<a:alpha val="{round(run.fill.a * ALPHA_SCALE)}"/>' if run.fill.a < 1 else ""
        inner += f'<a:solidFill><a:srgbClr val="{red:02X}{green:02X}{blue:02X}">{alpha}</a:srgbClr></a:solidFill>'
    if run.family:
        inner += f'<a:latin typeface="{escape(office_family(run.family), {chr(34): "&quot;"})}"/>'
    properties = f'<a:rPr lang="en-US" sz="{points(run.size)}"{flags} kern="{KERN_ALL if run.kerning else KERN_NONE}" dirty="0">{inner}</a:rPr>'
    if tag == "br":
        return f"<a:br>{properties}</a:br>"
    return f"<a:r>{properties}<a:t>{escape(run.text)}</a:t></a:r>"


def text_box(run: Any) -> tuple[float, float, float, float, float, float]:
    """The unrotated box of a text run whose first baseline sits on the run's baseline, turned about its centre.

    Parameters
    ----------
    run : TextRun
        A run from a flattened scene.

    Returns
    -------
    tuple of float
        Left, top, width and height of the box before rotation, the rotation
        in degrees and the font size, all in page user units.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> from svgwriter.formats.export._office._pptx_textbox import text_box
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.text("Hi", x=10, y=30, font_size=20)
    >>> left, top, width, height, angle, size = text_box(flatten(doc, text=True).texts[0])
    >>> (left, round(top, 1), angle, size)
    (10.0, 12.0, 0.0, 20.0)
    """
    matrix = run.matrix
    stretch = math.sqrt(abs(matrix.determinant))
    size = run.size * stretch
    angle = math.degrees(math.atan2(matrix.b, matrix.a))
    width, height = max(run.width * stretch, 1.0), size * LINE_HEIGHT
    turn = math.radians(angle)
    top = -size * ASCENT
    centre_x = matrix.e + math.cos(turn) * width / 2 - math.sin(turn) * (top + height / 2)
    centre_y = matrix.f + math.sin(turn) * width / 2 + math.cos(turn) * (top + height / 2)
    return centre_x - width / 2, centre_y - height / 2, width, height, angle, size


def equation_box(slide: Any, equation: Equation, place: Place) -> None:
    """An editable PowerPoint equation centred in the box of the equation group it replaces, its source as alt text."""
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    from pptx.oxml import parse_xml

    size = round(equation.size * place.scale / EMU_PER_POINT * 100)
    box = slide.shapes.add_textbox(*place.emu(equation.x, equation.y, equation.width, equation.height))
    box.name = "Equation"
    box._element.nvSpPr.cNvPr.set("descr", equation.alt_text)  # noqa: SLF001 - alt text is not exposed by python-pptx
    frame = box.text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.word_wrap = False
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    properties = f'<a:rPr xmlns:a="{A_NS}" lang="en-US" sz="{size}"><a:latin typeface="{MATH_FONT}"/></a:rPr>'
    math = equation.omml(properties)
    paragraph._p.append(parse_xml(
        f'<mc:AlternateContent xmlns:mc="{MC_NS}" xmlns:a14="{A14_NS}"><mc:Choice Requires="a14"><a14:m>{math}'
        f'</a14:m></mc:Choice><mc:Fallback><a:r xmlns:a="{A_NS}"><a:rPr lang="en-US" sz="{size}"/>'
        f"<a:t>{escape(equation.alt_text)}</a:t></a:r></mc:Fallback></mc:AlternateContent>"))


def office_family(family: str) -> str:
    """The first concrete font of a CSS family list, with generic names mapped to common Office fonts."""
    first = family.split(",")[0].strip().strip("'\"")
    return GENERIC_FONTS.get(first.lower(), first)
