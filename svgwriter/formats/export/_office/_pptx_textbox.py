"""
PowerPoint text out: text runs, text blocks and equations as editable text boxes.
"""

from __future__ import annotations

import math
import struct
import warnings
from dataclasses import replace
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from ...._internal._escape import escape_quoted, escape_text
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
    OS2_TABLE,
    SHARE_CACHE,
    STRIKE_SINGLE,
    THEME_BODY_TYPEFACE,
    UNDERLINE_SINGLE,
    WIN_METRICS,
)
from ._drawingml import _a, srgb_hex

if TYPE_CHECKING:
    from ...._internal._flat._text_runs import TextRun as PlacedRun
    from ._layout import Equation, TextBox
    from ._pptx_paragraphs import TextParagraph, TextRun
    from ._pptx_shapes import Place


def text_layers(run: PlacedRun) -> list[PlacedRun]:
    """*run* as the runs to draw back to front: an outline-only copy under a fill-only one when its stroke goes first.

    PowerPoint always draws a text outline over its fill, so ``paint-order: stroke`` takes two text boxes.

    Parameters
    ----------
    run : TextRun
        A flattened text run.

    Returns
    -------
    list of TextRun
        *run* alone, or its outline and its fill.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._text_runs import text_runs
    >>> from svgwriter.formats.export._office._pptx_textbox import text_layers
    >>> doc = svg.Document(60, 20)
    >>> _ = doc.text("a", x=0, y=15, fill="gold", stroke="navy", attributes={"paint-order": "stroke"})
    >>> [(layer.fill, layer.stroke) for layer in text_layers(text_runs(doc)[0])]
    [(None, Color('navy')), (Color('gold'), None)]
    """
    if not run.stroke_first or run.fill is None or run.stroke is None or run.stroke_width <= 0:
        return [run]
    return [replace(run, fill=None), replace(run, stroke=None, stroke_width=0.0, stroke_first=False)]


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
    if "underline" in run.decorations:
        font.underline = True
    if "line-through" in run.decorations:
        text_run._r.get_or_add_rPr().set("strike", STRIKE_SINGLE)  # noqa: SLF001 - python-pptx exposes no strike
    kern = KERN_ALL if run.source is None or kerns(run.source) else KERN_NONE
    text_run._r.get_or_add_rPr().set("kern", kern)  # noqa: SLF001 - python-pptx exposes no kerning
    end = text_run._r.makeelement(_a("endParaRPr"), {"lang": "en-US", "sz": str(round(font.size.pt * 100))})  # noqa: SLF001
    end.append(end.makeelement(_a("latin"), {"typeface": font.name}))
    text_run._r.getparent().append(end)  # noqa: SLF001 - an end mark in the run's font keeps the line one font tall
    if run.fill is not None:
        font.color.rgb = RGBColor(*run.fill.uint8[:3])
        if run.opacity < 1:
            fill = font.color._color._xClr  # noqa: SLF001 - python-pptx exposes no text alpha
            alpha = fill.makeelement(_a("alpha"), {"val": str(round(run.opacity * ALPHA_SCALE))})
            fill.append(alpha)
    if run.fill is None:
        text_run._r.get_or_add_rPr().insert(0, text_run._r.makeelement(_a("noFill"), {}))  # noqa: SLF001
    if run.stroke is not None and run.stroke_width > 0:
        _outline(text_run._r.get_or_add_rPr(), run, place.scale)  # noqa: SLF001 - python-pptx exposes no text outline
    return box


def _outline(properties: Any, run: Any, scale: float) -> None:
    """Give the run properties *properties* an ``<a:ln>`` in the stroke of *run*, before any fill as the schema orders."""
    line = properties.makeelement(_a("ln"), {"w": str(round(run.stroke_width * scale))})
    fill = line.makeelement(_a("solidFill"), {})
    color = fill.makeelement(_a("srgbClr"), {"val": srgb_hex(run.stroke)})
    if run.stroke_opacity < 1:
        color.append(color.makeelement(_a("alpha"), {"val": str(round(run.stroke_opacity * ALPHA_SCALE))}))
    fill.append(color)
    line.append(fill)
    properties.insert(0, line)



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
        inner += f'<a:buChar char="{escape_quoted(paragraph.bullet)}"/>'
    elif paragraph.numbering is not None:
        start = f' startAt="{paragraph.start_at}"' if paragraph.start_at != 1 else ""
        inner += f'<a:buAutoNum type="{paragraph.numbering}"{start}/>'
    else:
        inner += "<a:buNone/>"
    runs = "".join(_run_xml(run, points, scale) for run in paragraph.runs)
    last = next((run.family for run in reversed(paragraph.runs) if run.family), None)
    typeface = f'<a:latin typeface="{escape_quoted(office_family(last))}"/>' if last else ""
    end = f'<a:endParaRPr lang="en-US" sz="{points(paragraph.size)}" dirty="0">{typeface}</a:endParaRPr>'
    return f'<a:p xmlns:a="{A_NS}"><a:pPr{attributes}>{inner}</a:pPr>{runs}{end}</a:p>'


def _run_xml(run: TextRun, points: Any, scale: float) -> str:
    """One ``<a:r>`` (or ``<a:br>`` for a line break) with its font."""
    tag = "br" if run.text == "\n" else "r"
    flags = (' b="1"' if run.bold else "") + (' i="1"' if run.italic else "")
    flags += (f' u="{UNDERLINE_SINGLE}"' if "underline" in run.decorations else "") + (
        f' strike="{STRIKE_SINGLE}"' if "line-through" in run.decorations else "")
    inner = ""
    if run.outline is not None and run.outline_width > 0:
        alpha = f'<a:alpha val="{round(run.outline.a * ALPHA_SCALE)}"/>' if run.outline.a < 1 else ""
        inner += (f'<a:ln w="{round(run.outline_width * scale)}"><a:solidFill><a:srgbClr val="{srgb_hex(run.outline)}">'
                  f"{alpha}</a:srgbClr></a:solidFill></a:ln>")
    if run.fill is not None:
        alpha = f'<a:alpha val="{round(run.fill.a * ALPHA_SCALE)}"/>' if run.fill.a < 1 else ""
        inner += f'<a:solidFill><a:srgbClr val="{srgb_hex(run.fill)}">{alpha}</a:srgbClr></a:solidFill>'
    if run.family:
        inner += f'<a:latin typeface="{escape_quoted(office_family(run.family))}"/>'
    properties = f'<a:rPr lang="en-US" sz="{points(run.size)}"{flags} kern="{KERN_ALL if run.kerning else KERN_NONE}" dirty="0">{inner}</a:rPr>'
    if tag == "br":
        return f"<a:br>{properties}</a:br>"
    return f"<a:r>{properties}<a:t>{escape_text(run.text)}</a:t></a:r>"


def text_box(run: Any, share: float | None = None) -> tuple[float, float, float, float, float, float]:
    """The unrotated box of a text run whose first baseline sits on the run's baseline, turned about its center.

    Parameters
    ----------
    run : TextRun
        A run from a flattened scene.
    share : float, optional
        Share of the line above the baseline; None for where PowerPoint puts it (:func:`ascent_share`).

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
    (10.0, 10.6, 0.0, 20.0)
    """
    matrix = run.matrix
    stretch = math.sqrt(abs(matrix.determinant))
    size = run.size * stretch
    angle = math.degrees(math.atan2(matrix.b, matrix.a))
    width, height = max(run.width * stretch, 1.0), size * LINE_HEIGHT
    turn = math.radians(angle)
    top = -height * (ascent_share(run.family, bold=run.bold, italic=run.italic) if share is None else share)
    center_x = matrix.e + math.cos(turn) * width / 2 - math.sin(turn) * (top + height / 2)
    center_y = matrix.f + math.sin(turn) * width / 2 + math.cos(turn) * (top + height / 2)
    return center_x - width / 2, center_y - height / 2, width, height, angle, size


def equation_box(slide: Any, equation: Equation, place: Place) -> None:
    """An editable PowerPoint equation centered in the box of the equation group it replaces, its source as alt text."""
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
        f"<a:t>{escape_text(equation.alt_text)}</a:t></a:r></mc:Fallback></mc:AlternateContent>"))


@lru_cache(maxsize=SHARE_CACHE)
def ascent_share(family: str | None, *, bold: bool = False, italic: bool = False) -> float:
    """The share of a line above the baseline where PowerPoint puts it, from the font's Windows ascent and descent.

    PowerPoint sets a single-spaced line 1.2 font sizes tall and splits it at the baseline in the
    ratio of ``usWinAscent`` to ``usWinDescent``, so the first baseline of a top-anchored box sits
    this share of the line below the box's top inset.

    Parameters
    ----------
    family : str or None
        A CSS family list; None for the theme's body typeface.
    bold, italic : bool
        The face of the family.

    Returns
    -------
    float
        Ascent over ascent plus descent; ``ASCENT / LINE_HEIGHT`` when the font has no ``OS/2`` table.

    Examples
    --------
    >>> from svgwriter.formats.export._office._pptx_textbox import ascent_share
    >>> 0.5 < ascent_share("Arial") < 1
    True
    """
    from ...._internal._typography._font_match import axis_tag
    from ...._internal._typography._fonts import resolve_font

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        font = resolve_font(office_family(family) if family else THEME_BODY_TYPEFACE, 1.0,
                            "bold" if bold else "normal", italic)
    table = font.getTypeface().getTableData(axis_tag(OS2_TABLE))
    data = bytes(table) if table is not None else b""
    if len(data) < WIN_METRICS.stop:
        return ASCENT / LINE_HEIGHT
    ascent, descent = struct.unpack(">HH", data[WIN_METRICS])
    return ascent / (ascent + descent) if ascent + descent else ASCENT / LINE_HEIGHT


def office_family(family: str) -> str:
    """The first concrete font of a CSS family list, with generic names mapped to common Office fonts."""
    first = family.split(",")[0].strip().strip("'\"")
    return GENERIC_FONTS.get(first.lower(), first)
