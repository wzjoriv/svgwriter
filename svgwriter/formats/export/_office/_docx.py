"""
Word documents out: the drawing as native Word shapes, pictures, text boxes and equations anchored in one paragraph.
"""

from __future__ import annotations

import io
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

from ...._internal._escape import escape_quoted, escape_text, quote_attribute
from .._pictures import place_picture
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
from ._drawingml import gradient_xml, line_style, shapes_radial, srgb_hex
from ._fill_rule import even_odd_items
from ._pptx_links import link_of
from ._pptx_shapes import geometry_xml, shading_png
from ._pptx_textbox import kerns, office_family, text_box
from ._stable import stable_zip, stamp_properties
from ._xfrm import alt_texts, describe_package, name_of

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item
    from ....document import Document
    from ....model.color.color import Color
    from ....model.elements.core import Element
    from ....types import View3DExport
    from .._pictures import Picture
    from ._layout import Equation

__all__ = ["NAMESPACES", "anchored_drawing", "picture_graphic", "write_docx"]

NAMESPACES: Final = (f'xmlns:w="{W_NS}" xmlns:wp="{WP}" xmlns:a="{A_NS}" xmlns:wps="{WPS}" xmlns:pic="{PIC}" '
                      f'xmlns:r="{REL}" xmlns:mc="{MC_NS}"')


def write_docx(document: Document, *, effect_scale: float | None = None, view3d: View3DExport = "picture") -> bytes:
    """Write the Word file; see :func:`svgwriter.formats.export._office.docx`."""
    word = require("docx")
    from docx.oxml import parse_xml

    from ...._internal._flat._flatten import flatten
    from ...._internal._flat._text_runs import TextRun
    from .._constants import MODEL_ATTRIBUTE
    from .._fallback import every_text
    from ._layout import split_equations
    from ._model3d import docx_model_run, pictured_models

    pictured, models = pictured_models(document, view3d, effect_scale)
    rest, equations = split_equations(pictured)
    scene = flatten(rest, handled=frozenset({"image"}), text=True, keep_text=every_text, effect_scale=effect_scale)
    out = word.Document()
    drawn = list(scene.painted_with_text())
    if not drawn and equations:
        for equation in equations:
            out.element.body.sectPr.addprevious(parse_xml(f'<w:p xmlns:w="{W_NS}">{_math(equation)}</w:p>'))
    else:
        fit_page(out.sections[0], scene.width, scene.height)
        paragraph = out.add_paragraph()._p
        twips = round(scene.height * TWIPS_PER_UNIT)
        paragraph.append(parse_xml(f'<w:pPr xmlns:w="{W_NS}"><w:spacing w:before="0" w:after="0" '
                                   f'w:line="{twips}" w:lineRule="exact"/></w:pPr>'))
        links = _Links(out.part)
        runs: list[str] = []
        for entry in drawn:
            if isinstance(entry, tuple):
                image, matrix = entry
                placed = place_picture(image, matrix)
                identifier, _ = out.part.get_or_add_image(io.BytesIO(placed.image.encode("png")))
                marked = image.get(MODEL_ATTRIBUTE)
                if marked is None:
                    runs.append(_picture_run(len(runs) + 1, identifier, placed, image, links(link_of(image))))
                else:
                    runs.append(docx_model_run(out.part, len(runs) + 1, identifier, placed, image,
                                               models[int(marked)]))
            elif isinstance(entry, TextRun):
                runs.append(_text_run(len(runs) + 1, entry, links(link_of(entry.source))))
            else:
                for part in even_odd_items(entry):
                    runs.extend(_shape_run(len(runs) + 1, part, parse_xml, out.part, links(entry.link)))
        runs.extend(_anchor(EQUATION_ID + number, "Equation", (equation.x, equation.y, equation.width, equation.height),
                            _equation_shape(equation), alt_text=equation.alt_text)
                    for number, equation in enumerate(equations))
        for run in runs:
            paragraph.append(parse_xml(run))
    describe_package(out.core_properties, document)
    buffer = io.BytesIO()
    stamp_properties(out.core_properties)
    out.save(buffer)
    return stable_zip(buffer.getvalue())


def fit_page(section: Any, width: float, height: float) -> None:
    """Widen and lengthen a Word section's page when the drawing does not fit between its margins.

    The page keeps its size (Letter, as Word starts) when the drawing fits; otherwise the page is
    turned to landscape when the drawing is wider than tall, and grows to the drawing plus the margins.

    Parameters
    ----------
    section : docx.section.Section
        The section the drawing sits in.
    width, height : float
        The drawing's size in user units.

    Examples
    --------
    >>> import docx
    >>> from svgwriter.formats.export._office._docx import fit_page
    >>> section = docx.Document().sections[0]
    >>> fit_page(section, 1200, 300)
    >>> round(section.page_width.inches, 2), section.page_height.inches, section.orientation
    (15.0, 8.5, <WD_ORIENTATION.LANDSCAPE: 1>)
    """
    from docx.enum.section import WD_ORIENT
    from docx.shared import Emu

    need_x = round(width * EMU_PER_UNIT) + section.left_margin + section.right_margin
    need_y = round(height * EMU_PER_UNIT) + section.top_margin + section.bottom_margin
    if need_x <= section.page_width and need_y <= section.page_height:
        return
    base_x, base_y = section.page_width, section.page_height
    if width > height:
        base_x, base_y = base_y, base_x
    section.page_width, section.page_height = Emu(max(need_x, base_x)), Emu(max(need_y, base_y))
    section.orientation = WD_ORIENT.LANDSCAPE if section.page_width > section.page_height else WD_ORIENT.PORTRAIT


def anchored_drawing(number: int, kind: str, box: tuple[float, float, float, float], graphic: str, *,
                     uri: str | None = None, angle: float = 0.0, flips: tuple[bool, bool] = (False, False),
                     source: Element | None = None, link: str | None = None, alt_text: str = "") -> str:
    """A floating, unwrapped ``<w:drawing>`` of *graphic* over *box* (from the paragraph's top left).

    *graphic* is the graphic data's content, where ``{xfrm}`` stands for the frame's transform, turned by
    *angle* and mirrored by *flips*; *uri* names its kind (None for a picture or a Word shape, told apart
    by the markup). The drawing is named, titled and linked from *source*.

    Examples
    --------
    >>> drawing = anchored_drawing(1, "Picture", (0, 0, 10, 5), "<pic:pic>{xfrm}</pic:pic>")
    >>> drawing.startswith("<w:drawing><wp:anchor"), 'cx="95250"' in drawing, 'name="Picture 1"' in drawing
    (True, True, True)
    """
    x, y, width, height = box
    left, top = round(x * EMU_PER_UNIT), round(y * EMU_PER_UNIT)
    cx, cy = max(round(width * EMU_PER_UNIT), 1), max(round(height * EMU_PER_UNIT), 1)
    rotation = f' rot="{round(angle * ANGLE_UNIT)}"' if angle else ""
    rotation += ' flipH="1"' if flips[0] else ""
    rotation += ' flipV="1"' if flips[1] else ""
    content = graphic.replace("{xfrm}", f'<a:xfrm{rotation}><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>')
    kind_uri = uri if uri is not None else PIC if content.startswith("<pic:") else WPS
    title, description = alt_texts(source)
    naming = f' name={quote_attribute(name_of(source) or f"{kind} {number}")}'
    naming += f" descr={quote_attribute(alt_text or description)}" if alt_text or description else ""
    naming += f" title={quote_attribute(title)}" if title else ""
    clicked = f'<a:hlinkClick r:id="{link}"/>' if link else ""
    return (
        f'<w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="{Z_ORDER_BASE + number}" '
        f'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
        f'<wp:positionH relativeFrom="column"><wp:posOffset>{left}</wp:posOffset></wp:positionH>'
        f'<wp:positionV relativeFrom="paragraph"><wp:posOffset>{top}</wp:posOffset></wp:positionV>'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
        f'<wp:docPr id="{number}"{naming}>{clicked}</wp:docPr><wp:cNvGraphicFramePr/>'
        f'<a:graphic><a:graphicData uri="{kind_uri}">{content}</a:graphicData></a:graphic></wp:anchor></w:drawing>')


def picture_graphic(number: int, identifier: str, placed: Picture) -> str:
    """The ``<pic:pic>`` showing the package image *identifier* as *placed* (clipped and faded), its frame left
    as ``{xfrm}``.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._pictures import place_picture
    >>> from svgwriter._internal._render._layers import image_matrix
    >>> image = svg.Image(np.zeros((4, 4, 4)), 0, 0, 20, 20)
    >>> picture_graphic(3, "rId9", place_picture(image, image_matrix(image))).startswith('<pic:pic><pic:nvPicPr><pic:cNvPr id="3"')
    True
    """
    outline = placed.local_clip
    width, height = max(round(placed.width * EMU_PER_UNIT), 1), max(round(placed.height * EMU_PER_UNIT), 1)
    geometry = (geometry_xml(outline, 0.0, 0.0, EMU_PER_UNIT, width, height) if outline is not None
                else '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>')
    geometry = geometry.replace(f' xmlns:a="{A_NS}"', "")
    fade = f'<a:alphaModFix amt="{round(placed.opacity * ALPHA_SCALE)}"/>' if placed.opacity < 1 else ""
    return (f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{number}" name="Picture {number}"/><pic:cNvPicPr/>'
            f'</pic:nvPicPr><pic:blipFill><a:blip r:embed="{identifier}">{fade}</a:blip><a:stretch><a:fillRect/>'
            f'</a:stretch></pic:blipFill><pic:spPr>{{xfrm}}{geometry}</pic:spPr></pic:pic>')


class _Links:
    """External hyperlink relationships of a Word document part, made once per address."""

    def __init__(self, part: Any) -> None:
        self.part = part
        self.made: dict[str, str] = {}

    def __call__(self, address: str | None) -> str | None:
        """The relationship id for *address*, or None for no link."""
        if not address:
            return None
        if address not in self.made:
            from docx.opc.constants import RELATIONSHIP_TYPE

            self.made[address] = self.part.relate_to(address, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
        return self.made[address]


def _anchor(number: int, kind: str, box: tuple[float, float, float, float], shape: str, *, angle: float = 0.0,
            flips: tuple[bool, bool] = (False, False), source: Element | None = None, link: str | None = None,
            alt_text: str = "") -> str:
    """A run holding a floating, unwrapped drawing over *box* (see :func:`anchored_drawing`)."""
    drawing = anchored_drawing(number, kind, box, shape, angle=angle, flips=flips, source=source, link=link,
                               alt_text=alt_text)
    if not shape.startswith("<pic:"):
        drawing = f'<mc:AlternateContent><mc:Choice Requires="wps">{drawing}</mc:Choice></mc:AlternateContent>'
    return f"<w:r {NAMESPACES}>{drawing}</w:r>"


def _picture_run(number: int, identifier: str, placed: Picture, source: Element | None, link: str | None) -> str:
    """An anchored picture showing the package image *identifier* as *placed*: turned, mirrored, clipped and faded."""
    return _anchor(number, "Picture", (placed.x, placed.y, placed.width, placed.height),
                   picture_graphic(number, identifier, placed), angle=placed.angle,
                   flips=(placed.flip_x, placed.flip_y), source=source, link=link)


def _shape_run(number: int, item: Item, parse_xml: Any, part: Any, link: str | None = None) -> list[str]:
    """A flattened item as an anchored custom-geometry Word shape, or nothing when it has no area.

    A gradient DrawingML cannot shape (a radial one with a focal point, or stretched into an ellipse) is
    painted into a picture cut to the outline, with the outline's line as a shape over it.
    """
    from lxml import etree  # type: ignore[attr-defined]

    from ....ops import from_skia, to_skia

    data = from_skia(to_skia(item.data))
    box = data.bbox
    if box is None:
        return []
    width, height = max(box.width, 1 / EMU_PER_UNIT), max(box.height, 1 / EMU_PER_UNIT)
    geometry = geometry_xml(data, box.x, box.y, EMU_PER_UNIT, round(width * EMU_PER_UNIT),
                            round(height * EMU_PER_UNIT))
    if item.shading is not None and shapes_radial(item.shading):
        fill = gradient_xml(item.shading, box, item.fill_opacity)
    elif item.shading is not None:
        from ....model.elements.structure import Image, Pixels
        from .._pictures import Picture

        png = shading_png(item.shading, box, item.fill_opacity)
        identifier, _ = part.get_or_add_image(io.BytesIO(png))
        painted = Picture(Image(Pixels.decode(png).rgba()), box.x, box.y, width, height, clip=data)
        runs = [_picture_run(number, identifier, painted, item.source, link)]
        if item.stroke is None or item.stroke_width <= 0:
            return runs
        return runs + _shape_run(number + 1, replace(item, fill=None, shading=None), parse_xml, part, link)
    else:
        fill = _solid_xml(item.fill, item.fill_opacity)
    line = f'<a:ln xmlns:a="{A_NS}"><a:noFill/></a:ln>'
    if item.stroke is not None and item.stroke_width > 0:
        paint = (gradient_xml(item.stroke_shading, box, item.stroke_opacity)
                 if item.stroke_shading is not None and shapes_radial(item.stroke_shading)
                 else _solid_xml(item.stroke, item.stroke_opacity))
        element = parse_xml(f'<a:ln xmlns:a="{A_NS}" w="{round(item.stroke_width * EMU_PER_UNIT)}">{paint}</a:ln>')
        line_style(element, item.stroke_width, item.dashes, item.linecap, item.linejoin, item.miter_limit,
                   item.dash_offset)
        line = etree.tostring(element, encoding="unicode")
    shape = (f"<wps:wsp><wps:cNvSpPr/><wps:spPr>{{xfrm}}{geometry}{fill}{line}</wps:spPr>"
             f'<wps:bodyPr/></wps:wsp>')
    return [_anchor(number, "Shape", (box.x, box.y, width, height), shape, source=item.source, link=link)]


def _solid_xml(color: Color | None, opacity: float) -> str:
    """``<a:solidFill>`` with alpha, or ``<a:noFill/>``."""
    if color is None or opacity <= 0:
        return f'<a:noFill xmlns:a="{A_NS}"/>'
    alpha = f'<a:alpha val="{round(opacity * ALPHA_SCALE)}"/>' if opacity < 1 else ""
    return (f'<a:solidFill xmlns:a="{A_NS}"><a:srgbClr val="{srgb_hex(color)}">{alpha}'
            f"</a:srgbClr></a:solidFill>")


def _text_run(number: int, run: Any, link: str | None = None) -> str:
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
    if run.stroke is not None and run.stroke_width > 0:
        alpha = (f'<w14:alpha w14:val="{round((1 - run.stroke_opacity) * ALPHA_SCALE)}"/>'
                 if run.stroke_opacity < 1 else "")
        properties += (f'<w14:textOutline xmlns:w14="{W14_NS}" w14:w="{round(run.stroke_width * EMU_PER_UNIT)}">'
                       f'<w14:solidFill><w14:srgbClr w14:val="{srgb_hex(run.stroke)}">{alpha}</w14:srgbClr>'
                       f"</w14:solidFill></w14:textOutline>")
    ligatures = word_ligatures(run.ligatures)
    if ligatures is not None:
        properties += f'<w14:ligatures xmlns:w14="{W14_NS}" w14:val="{ligatures}"/>'
    content = (f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="{round(height * TWIPS_PER_UNIT)}" '
               f'w:lineRule="exact"/></w:pPr><w:r><w:rPr>{properties}</w:rPr>'
               f'<w:t xml:space="preserve">{escape_text(run.text)}</w:t></w:r></w:p>')
    return _anchor(number, "Text", (left, top, width, height), _text_shape(content, "t"), angle=angle,
                   source=run.source, link=link)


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
