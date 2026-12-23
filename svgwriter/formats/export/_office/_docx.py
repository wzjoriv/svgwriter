"""
Word documents out: the drawing as native Word shapes, pictures, text boxes and equations anchored in one paragraph.
"""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, Any, Final

from ...._internal._escape import escape_quoted, escape_text, quote_attribute
from . import require
from ._constants import (
    A_NS,
    ALPHA_SCALE,
    ANGLE_UNIT,
    ASCENT,
    EMU_PER_UNIT,
    EQUATION_ID,
    HALF_POINTS_PER_UNIT,
    LINE_HEIGHT,
    MATH_FONT,
    MC_NS,
    PIC,
    REL,
    TWIPS_PER_UNIT,
    W14_NS,
    W_NS,
    WORD_KERN_ALL,
    WORD_LIGATURES,
    WORD_UNDERLINE,
    WP,
    WPS,
    Z_ORDER_BASE,
)
from ._drawingml import gradient_xml, line_style, srgb_hex
from ._pptx_shapes import geometry_xml
from ._pptx_textbox import kerns, office_family, text_box
from ._stable import stable_zip, stamp_properties

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item
    from ....document import Document
    from ....model.color.color import Color
    from ....types import View3DExport
    from ._layout import Equation

__all__ = ["NAMESPACES", "anchored_drawing", "picture_graphic", "write_docx"]

NAMESPACES: Final = (f'xmlns:w="{W_NS}" xmlns:wp="{WP}" xmlns:a="{A_NS}" xmlns:wps="{WPS}" xmlns:pic="{PIC}" '
                      f'xmlns:r="{REL}" xmlns:mc="{MC_NS}"')


def write_docx(document: Document, *, effect_scale: float | None = None, view3d: View3DExport = "picture") -> bytes:
    """Write the Word file; see :func:`svgwriter.formats.export._office.docx`."""
    word = require("docx")
    from docx.oxml import parse_xml

    from ...._internal._flat._flatten import flatten
    from ...._internal._render._layers import pixel_box
    from .._constants import MODEL_ATTRIBUTE
    from ._layout import split_equations
    from ._model3d import docx_model_run, pictured_models

    pictured, models = pictured_models(document, view3d, effect_scale)
    rest, equations = split_equations(pictured)
    scene = flatten(rest, handled=frozenset({"image"}), text=True, effect_scale=effect_scale)
    out = word.Document()
    drawn = list(scene.painted())
    if not drawn and not scene.texts and equations:
        for equation in equations:
            out.element.body.sectPr.addprevious(parse_xml(f'<w:p xmlns:w="{W_NS}">{_math(equation)}</w:p>'))
    else:
        paragraph = out.add_paragraph()._p
        twips = round(scene.height * TWIPS_PER_UNIT)
        paragraph.append(parse_xml(f'<w:pPr xmlns:w="{W_NS}"><w:spacing w:before="0" w:after="0" '
                                   f'w:line="{twips}" w:lineRule="exact"/></w:pPr>'))
        runs = []
        for item in drawn:
            if isinstance(item, tuple):
                image, matrix = item
                identifier, _ = out.part.get_or_add_image(io.BytesIO(image.encode("png")))
                marked = image.get(MODEL_ATTRIBUTE)
                if marked is None:
                    runs.append(_picture_run(len(runs) + 1, identifier, pixel_box(image, matrix)))
                else:
                    runs.append(docx_model_run(out.part, len(runs) + 1, identifier, pixel_box(image, matrix),
                                               models[int(marked)]))
            else:
                runs.extend(_shape_run(len(runs) + 1, item, parse_xml))
        start = len(runs) + 1
        runs.extend(_text_run(start + number, run) for number, run in enumerate(scene.texts))
        runs.extend(_anchor(EQUATION_ID + number, "Equation", equation.x, equation.y, equation.width, equation.height, 0.0,
                            _equation_shape(equation), equation.alt_text) for number, equation in enumerate(equations))
        for run in runs:
            paragraph.append(parse_xml(run))
    buffer = io.BytesIO()
    stamp_properties(out.core_properties)
    out.save(buffer)
    return stable_zip(buffer.getvalue())


def anchored_drawing(number: int, name: str, x: float, y: float, width: float, height: float, graphic: str,
                     uri: str | None, *, angle: float = 0.0, alt_text: str = "") -> str:
    """A floating, unwrapped ``<w:drawing>`` of *graphic* at *x*, *y* (from the paragraph's top left).

    *graphic* is the graphic data's content, where ``{xfrm}`` stands for the frame's transform; *uri* names its
    kind (None for a picture or a Word shape, told apart by the markup).

    Examples
    --------
    >>> drawing = anchored_drawing(1, "Picture", 0, 0, 10, 5, picture_graphic(1, "rId4"), None)
    >>> drawing.startswith("<w:drawing><wp:anchor"), 'cx="95250"' in drawing
    (True, True)
    """
    left, top = round(x * EMU_PER_UNIT), round(y * EMU_PER_UNIT)
    cx, cy = max(round(width * EMU_PER_UNIT), 1), max(round(height * EMU_PER_UNIT), 1)
    rotation = f' rot="{round(angle * ANGLE_UNIT)}"' if angle else ""
    content = graphic.replace("{xfrm}", f'<a:xfrm{rotation}><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>')
    kind = uri if uri is not None else PIC if content.startswith("<pic:") else WPS
    description = f" descr={quote_attribute(alt_text)}" if alt_text else ""
    return (
        f'<w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="{Z_ORDER_BASE + number}" '
        f'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
        f'<wp:positionH relativeFrom="column"><wp:posOffset>{left}</wp:posOffset></wp:positionH>'
        f'<wp:positionV relativeFrom="paragraph"><wp:posOffset>{top}</wp:posOffset></wp:positionV>'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
        f'<wp:docPr id="{number}" name="{name} {number}"{description}/><wp:cNvGraphicFramePr/>'
        f'<a:graphic><a:graphicData uri="{kind}">{content}</a:graphicData></a:graphic></wp:anchor></w:drawing>')


def picture_graphic(number: int, identifier: str) -> str:
    """The ``<pic:pic>`` showing the package image *identifier*, its frame left as ``{xfrm}``.

    Examples
    --------
    >>> picture_graphic(3, "rId9").startswith('<pic:pic><pic:nvPicPr><pic:cNvPr id="3"')
    True
    """
    return (f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{number}" name="Picture {number}"/><pic:cNvPicPr/>'
            f'</pic:nvPicPr><pic:blipFill><a:blip r:embed="{identifier}"/><a:stretch><a:fillRect/></a:stretch>'
            f'</pic:blipFill><pic:spPr>{{xfrm}}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            f"</pic:pic>")


def _anchor(number: int, name: str, x: float, y: float, width: float, height: float, angle: float, shape: str,
            alt_text: str = "") -> str:
    """A run holding a floating, unwrapped drawing at *x*, *y* (from the paragraph's top left), with optional alt text."""
    drawing = anchored_drawing(number, name, x, y, width, height, shape, None, angle=angle, alt_text=alt_text)
    if not shape.startswith("<pic:"):
        drawing = f'<mc:AlternateContent><mc:Choice Requires="wps">{drawing}</mc:Choice></mc:AlternateContent>'
    return f"<w:r {NAMESPACES}>{drawing}</w:r>"


def _picture_run(number: int, identifier: str, box: Any) -> str:
    """An anchored picture showing the package image *identifier* over *box*."""
    return _anchor(number, "Picture", box.x, box.y, box.width, box.height, 0.0, picture_graphic(number, identifier))


def _shape_run(number: int, item: Item, parse_xml: Any) -> list[str]:
    """A flattened item as an anchored custom-geometry Word shape, or nothing when it has no area."""
    from lxml import etree  # type: ignore[attr-defined]

    from ....ops import from_skia, to_skia

    data = from_skia(to_skia(item.data))
    box = data.bbox
    if box is None:
        return []
    width, height = max(box.width, 1 / EMU_PER_UNIT), max(box.height, 1 / EMU_PER_UNIT)
    geometry = geometry_xml(data, box.x, box.y, EMU_PER_UNIT, round(width * EMU_PER_UNIT),
                            round(height * EMU_PER_UNIT))
    if item.shading is not None:
        fill = gradient_xml(item.shading, box, item.fill_opacity)
    else:
        fill = _solid_xml(item.fill, item.fill_opacity)
    line = f'<a:ln xmlns:a="{A_NS}"><a:noFill/></a:ln>'
    if item.stroke is not None and item.stroke_width > 0:
        element = parse_xml(f'<a:ln xmlns:a="{A_NS}" w="{round(item.stroke_width * EMU_PER_UNIT)}">'
                            f"{_solid_xml(item.stroke, item.stroke_opacity)}</a:ln>")
        line_style(element, item.stroke_width, item.dashes, item.linecap, item.linejoin, item.miter_limit)
        line = etree.tostring(element, encoding="unicode")
    shape = (f"<wps:wsp><wps:cNvSpPr/><wps:spPr>{{xfrm}}{geometry}{fill}{line}</wps:spPr>"
             f'<wps:bodyPr/></wps:wsp>')
    return [_anchor(number, "Shape", box.x, box.y, width, height, 0.0, shape)]


def _solid_xml(color: Color | None, opacity: float) -> str:
    """``<a:solidFill>`` with alpha, or ``<a:noFill/>``."""
    if color is None or opacity <= 0:
        return f'<a:noFill xmlns:a="{A_NS}"/>'
    alpha = f'<a:alpha val="{round(opacity * ALPHA_SCALE)}"/>' if opacity < 1 else ""
    return (f'<a:solidFill xmlns:a="{A_NS}"><a:srgbClr val="{srgb_hex(color)}">{alpha}'
            f"</a:srgbClr></a:solidFill>")


def _text_run(number: int, run: Any) -> str:
    """One text run as an unwrapped, borderless text box whose first baseline sits on the run's baseline."""
    left, top, width, height, angle, size = text_box(run, ASCENT / LINE_HEIGHT)
    family = escape_quoted(office_family(run.family))
    properties = (f'<w:rFonts w:ascii="{family}" w:hAnsi="{family}" w:cs="{family}"/>'
                  f'{"<w:b/>" if run.bold else ""}{"<w:i/>" if run.italic else ""}'
                  f'{"<w:strike/>" if "line-through" in run.decorations else ""}'
                  f"{WORD_UNDERLINE if 'underline' in run.decorations else ''}")
    if run.fill is not None:
        properties += f'<w:color w:val="{srgb_hex(run.fill)}"/>'
    if run.source is None or kerns(run.source):
        properties += f'<w:kern w:val="{WORD_KERN_ALL}"/>'
    properties += f'<w:sz w:val="{max(round(size * HALF_POINTS_PER_UNIT), 1)}"/>'
    ligatures = word_ligatures(run.ligatures)
    if ligatures is not None:
        properties += f'<w14:ligatures xmlns:w14="{W14_NS}" w14:val="{ligatures}"/>'
    content = (f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="{round(height * TWIPS_PER_UNIT)}" '
               f'w:lineRule="exact"/></w:pPr><w:r><w:rPr>{properties}</w:rPr>'
               f'<w:t xml:space="preserve">{escape_text(run.text)}</w:t></w:r></w:p>')
    return _anchor(number, "Text", left, top, width, height, angle, _text_shape(content, "t"))


def word_ligatures(features: frozenset[str]) -> str | None:
    """The ``w14:ligatures`` value of a run drawing the OpenType ligature *features*, or None for none.

    Parameters
    ----------
    features : frozenset of str
        The features the run turns on (see :attr:`TextRun.ligatures`).

    Returns
    -------
    str or None
        Word's name for the ligature kinds, such as ``"standardContextual"``, or ``"all"``.

    Examples
    --------
    >>> from svgwriter.formats.export._office._docx import word_ligatures
    >>> word_ligatures(frozenset({"liga", "clig", "calt"})), word_ligatures(frozenset())
    ('standardContextual', None)
    """
    kinds = [kind for kind, (tags, _) in WORD_LIGATURES.items() if features & set(tags)]
    if not kinds:
        return None
    if len(kinds) == len(WORD_LIGATURES):
        return "all"
    return kinds[0] + "".join(kind.capitalize() for kind in kinds[1:])


def _text_shape(content: str, anchor: str) -> str:
    """A borderless, unfilled text-box shape holding the paragraphs *content*."""
    return (f'<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr>{{xfrm}}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            f"<a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr><wps:txbx><w:txbxContent>{content}</w:txbxContent>"
            f'</wps:txbx><wps:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" anchor="{anchor}">'
            f"<a:noAutofit/></wps:bodyPr></wps:wsp>")


def _math(equation: Equation) -> str:
    """The ``<m:oMathPara>`` of *equation* in Cambria Math at its drawn size."""
    size = max(round(equation.size * HALF_POINTS_PER_UNIT), 1)
    properties = (f'<w:rPr xmlns:w="{W_NS}"><w:rFonts w:ascii="{MATH_FONT}" w:hAnsi="{MATH_FONT}"/>'
                  f'<w:sz w:val="{size}"/></w:rPr>')
    return equation.omml(properties)


def _equation_shape(equation: Equation) -> str:
    """A text box with *equation* centered in it."""
    content = (f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/><w:jc w:val="center"/></w:pPr>'
               f"{_math(equation)}</w:p>")
    return _text_shape(content, "ctr")
