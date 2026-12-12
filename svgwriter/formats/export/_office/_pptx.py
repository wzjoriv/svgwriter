"""
PowerPoint slides out: DrawingML shapes, pictures, text boxes and equations, written with python-pptx.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from xml.sax.saxutils import escape

from ...._internal._constants import (
    CONNECTION_END,
    CONNECTION_START,
    CONNECTOR_KINDS,
    CONNECTOR_TYPE,
)
from ...._internal._losses import lost
from . import require
from ._constants import (
    A14_NS,
    A_NS,
    ALPHA_SCALE,
    ASCENT,
    BLANK_LAYOUT,
    EMU_PER_POINT,
    EMU_PER_UNIT,
    GENERIC_FONTS,
    KERN_ALL,
    LINE_HEIGHT,
    MARKER_PROPERTIES,
    MATH_FONT,
    MC_NS,
    MOVIE_TYPES,
    P_NS,
    PAGE_SIZE_NS,
    PAGE_SIZE_URI,
    SITE_BOTTOM,
    SITE_LEFT,
    SITE_RIGHT,
    SITE_TOP,
    SLIDE_MAX_EMU,
    SLIDE_MIN_EMU,
)
from ._drawingml import gradient_xml, line_style
from ._stable import stable_zip, stamp_properties

if TYPE_CHECKING:
    from pathlib import Path

    from ...._internal._flat._flatten import Item
    from ....document import Document
    from ....model.color.color import Color
    from ....model.elements.core import Element
    from ....model.pathdata.data import PathData
    from ._layout import Equation, TextBox
    from ._pptx_text import TextParagraph, TextRun


def _a(tag: str) -> str:
    return f"{{{A_NS}}}{tag}"


def _emu_scale(width: float, height: float) -> float:
    """EMU per user unit, adjusted so the slide stays within PowerPoint's size limits."""
    scale = float(EMU_PER_UNIT)
    longest, shortest = max(width, height) * scale, min(width, height) * scale
    if longest > SLIDE_MAX_EMU:
        scale *= SLIDE_MAX_EMU / longest
    elif shortest and shortest < SLIDE_MIN_EMU:
        scale *= min(SLIDE_MIN_EMU / shortest, SLIDE_MAX_EMU / longest)
    return scale


def _slide_size(width: float, height: float, scale: float) -> tuple[int, int]:
    """Slide size in EMU: the page at *scale*, letterboxed up to PowerPoint's minimum and capped at its maximum."""
    def side(extent: float) -> int:
        return min(max(round(extent * scale), SLIDE_MIN_EMU), SLIDE_MAX_EMU)
    return side(width), side(height)


@dataclass(frozen=True)
class _Place:
    """Maps page user units onto a slide: EMU per unit and the offset that centres the page."""

    scale: float
    dx: float = 0.0
    dy: float = 0.0

    def emu(self, x: float, y: float, width: float, height: float) -> tuple[int, int, int, int]:
        return (round((x + self.dx) * self.scale), round((y + self.dy) * self.scale),
                round(width * self.scale), round(height * self.scale))


def write_pptx(documents: list[Document], *, effect_scale: float | None = None) -> bytes:
    """Write the deck, one slide per document; see :func:`svgwriter.formats.export._office.pptx`."""
    presentation_module = require("pptx")
    from ...._internal._flat._flatten import flatten
    from ...._internal._render._layers import pixel_box
    from ._layout import split_equations, take_text_blocks
    from ._pptx_anim import slide_animations

    animations = [slide_animations(document) for document in documents]
    parts = [split_equations(animated.document) for animated in animations]
    documents = [rest for rest, _ in parts]
    blocks = [take_text_blocks(document) for document in documents]
    scenes = [flatten(document, handled=frozenset({"image"}), text=True, effect_scale=effect_scale) for document in documents]
    width, height = max(scene.width for scene in scenes), max(scene.height for scene in scenes)
    scale = _emu_scale(width, height)
    deck = presentation_module.Presentation()
    deck.slide_width, deck.slide_height = _slide_size(width, height, scale)
    pad_x, pad_y = (deck.slide_width / scale - width) / 2, (deck.slide_height / scale - height) / 2
    _record_page_size(deck, width, height, (pad_x * scale / EMU_PER_UNIT, pad_y * scale / EMU_PER_UNIT))
    dropped: list[str] = []
    for scene, (_, equations), animated, boxes in zip(scenes, parts, animations, blocks, strict=True):
        slide = deck.slides.add_slide(deck.slide_layouts[BLANK_LAYOUT])
        place = _Place(scale, pad_x + (width - scene.width) / 2, pad_y + (height - scene.height) / 2)
        glued: dict[str, Any] = {}
        wires: list[Item] = []
        for item in scene.painted():
            if isinstance(item, tuple):
                image, matrix = item
                box = place.emu(*pixel_box(image, matrix))
                movie = _movie_file(image)
                if movie is not None:
                    picture = slide.shapes.add_movie(str(movie[0]), *box, poster_frame_image=io.BytesIO(
                        image.encode("png")), mime_type=movie[1])
                else:
                    picture = slide.shapes.add_picture(io.BytesIO(image.encode("png")), *box)
                animated.attach(picture, image)
                _glue_targets(glued, picture, image)
            elif _is_wire(item.source):
                wires.append(item)
            else:
                shape = _freeform(slide, item, place)
                animated.attach(shape, item.source)
                _glue_targets(glued, shape, item.source)
        for run in scene.texts:
            shape = _textbox(slide, run, place)
            animated.attach(shape, run.source)
            _glue_targets(glued, shape, run.source)
        for box in boxes:
            shape = _text_frame(slide, box, place)
            animated.attach(shape, box.source)
            _glue_targets(glued, shape, box.source)
        for item in wires:
            animated.attach(_connector(slide, item, place, glued), item.source)
        for equation in equations:
            _equation(slide, equation, place)
        dropped += animated.write(slide, (width, height))
    lost("animation dropped (PowerPoint can't play it)", "animations dropped (PowerPoint can't play them)",
         len(dropped), sorted(set(dropped)))
    buffer = io.BytesIO()
    stamp_properties(deck.core_properties)
    deck.save(buffer)
    return stable_zip(buffer.getvalue())


def _movie_file(image: Element) -> tuple[Path, str] | None:
    """The video file and its media type for a video whose footage is a whole file PowerPoint can play."""
    from ....motion.video import Video

    if not isinstance(image, Video):
        return None
    try:
        footage = image.footage
    except FileNotFoundError:
        return None
    kind = MOVIE_TYPES.get(footage.path.suffix.lower()) if footage.path is not None else None
    if kind is None or footage.path is None or not footage._whole_file():
        return None
    return footage.path, kind


def _record_page_size(deck: Any, width: float, height: float, inset: tuple[float, float] = (0.0, 0.0)) -> None:
    """Note the page size, and the letterbox inset in slide units, so reading back undoes any fit to PowerPoint's slide limits."""
    from pptx.oxml import parse_xml

    root = deck.part._element
    extensions = root.find(f"{{{P_NS}}}extLst")
    if extensions is None:
        extensions = parse_xml(f'<p:extLst xmlns:p="{P_NS}"/>')
        root.append(extensions)
    extensions.append(parse_xml(f'<p:ext xmlns:p="{P_NS}" uri="{PAGE_SIZE_URI}"><s:page xmlns:s="{PAGE_SIZE_NS}" '
                                f'width="{width!r}" height="{height!r}" inset-x="{inset[0]!r}" inset-y="{inset[1]!r}"/></p:ext>'))


def _textbox(slide: Any, run: Any, place: _Place) -> Any:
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
    font.name = _office_family(run.family)
    font.bold, font.italic = run.bold, run.italic
    if run.source is None or _kerns(run.source):
        text_run._r.get_or_add_rPr().set("kern", KERN_ALL)  # noqa: SLF001 - python-pptx exposes no kerning
    if run.fill is not None:
        font.color.rgb = RGBColor(*run.fill.uint8[:3])
        if run.opacity < 1:
            fill = font.color._color._xClr  # noqa: SLF001 - python-pptx exposes no text alpha
            alpha = fill.makeelement(_a("alpha"), {"val": str(round(run.opacity * ALPHA_SCALE))})
            fill.append(alpha)
    return box


def _kerns(source: Any) -> bool:
    """Whether the text *source* kerns, as measured: its ``font-kerning`` is not ``none``."""
    from ...._internal._typography._font_constants import KERNING_OFF
    from ....model.attributes.cascade import computed

    return str(computed(source, "font-kerning", "auto")).strip() != KERNING_OFF


def _text_frame(slide: Any, box: TextBox, place: _Place) -> Any:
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
        inner += f'<a:latin typeface="{escape(_office_family(run.family), {chr(34): "&quot;"})}"/>'
    properties = f'<a:rPr lang="en-US" sz="{points(run.size)}"{flags} kern="{KERN_ALL}" dirty="0">{inner}</a:rPr>'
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
    >>> from svgwriter.formats.export._office._pptx import text_box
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


def _equation(slide: Any, equation: Equation, place: _Place) -> None:
    """An editable PowerPoint equation centred in the box of the LaTeX group it replaces."""
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    from pptx.oxml import parse_xml

    from ._omml import latex_to_omml

    size = round(equation.size * place.scale / EMU_PER_POINT * 100)
    box = slide.shapes.add_textbox(*place.emu(equation.x, equation.y, equation.width, equation.height))
    box.name = "Equation"
    frame = box.text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.word_wrap = False
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    properties = f'<a:rPr xmlns:a="{A_NS}" lang="en-US" sz="{size}"><a:latin typeface="{MATH_FONT}"/></a:rPr>'
    math = latex_to_omml(equation.source, properties)
    paragraph._p.append(parse_xml(
        f'<mc:AlternateContent xmlns:mc="{MC_NS}" xmlns:a14="{A14_NS}"><mc:Choice Requires="a14"><a14:m>{math}'
        f'</a14:m></mc:Choice><mc:Fallback><a:r xmlns:a="{A_NS}"><a:rPr lang="en-US" sz="{size}"/>'
        f"<a:t>{escape(equation.source)}</a:t></a:r></mc:Fallback></mc:AlternateContent>"))


def _office_family(family: str) -> str:
    """The first concrete font of a CSS family list, with generic names mapped to common Office fonts."""
    first = family.split(",")[0].strip().strip("'\"")
    return GENERIC_FONTS.get(first.lower(), first)


def _freeform(slide: Any, item: Item, place: _Place) -> Any:
    """One flattened item as a custom-geometry shape with its paints; None when it has no extent."""
    shapes_module = require("pptx.enum.shapes")
    oxml = require("pptx.oxml")
    from ....ops import from_skia, to_skia

    data = from_skia(to_skia(item.data))
    box = data.bbox
    if box is None:
        return None
    scale = place.scale
    left, top, _, _ = place.emu(box.x, box.y, 0, 0)
    width, height = max(box.width * scale, 1.0), max(box.height * scale, 1.0)
    shape = slide.shapes.add_shape(shapes_module.MSO_SHAPE.RECTANGLE, left, top, round(width), round(height))
    element = shape._element
    style = element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
    if style is not None:
        element.remove(style)
    properties = element.spPr
    preset = properties.find(_a("prstGeom"))
    geometry = oxml.parse_xml(_geometry_xml(data, box.x, box.y, scale, round(width), round(height)))
    properties.replace(preset, geometry)
    _paint(shape.fill, item.fill, item.fill_opacity)
    solid = properties.find(_a("solidFill"))
    if item.shading is not None and solid is not None:
        properties.replace(solid, oxml.parse_xml(gradient_xml(item.shading, box, item.fill_opacity)))
    if item.stroke is None or item.stroke_width <= 0:
        shape.line.fill.background()
    else:
        _paint(shape.line.fill, item.stroke, item.stroke_opacity)
        shape.line.width = round(item.stroke_width * scale)
        line_style(properties.find(_a("ln")), item.stroke_width, item.dashes, item.linecap, item.linejoin,
                   item.miter_limit)
    if item.link:
        shape.click_action.hyperlink.address = item.link
    return shape


def _glue_targets(glued: dict[str, Any], shape: Any, source: Any) -> None:
    """Remember *shape* as the first drawn shape of *source* and of each ancestor with an id."""
    node = source
    while shape is not None and node is not None:
        name = node.attributes.get("id")
        if name is not None:
            glued.setdefault(str(name), shape)
        node = node.parent


def _is_wire(source: Element | None) -> bool:
    """Whether *source* is a connector PowerPoint can draw natively: two ends and no markers."""
    if source is None or CONNECTOR_TYPE not in source.attributes:
        return False
    if not (CONNECTION_START in source.attributes and CONNECTION_END in source.attributes):
        return False
    return not any(source.get(name) not in (None, "none") for name in MARKER_PROPERTIES)


def _connector(slide: Any, item: Item, place: _Place, glued: dict[str, Any]) -> Any:
    """A connector glued to the shapes drawn for its ends; a freeform when an end was not drawn."""
    shapes_module = require("pptx.enum.shapes")
    from ....ops import to_skia

    source = item.source
    assert source is not None
    ends = [glued.get(str(source.attributes[name]).lstrip("#")) for name in (CONNECTION_START, CONNECTION_END)]
    outline = to_skia(item.data)
    if ends[0] is None or ends[1] is None or outline.countPoints() < 2:
        return _freeform(slide, item, place)
    first, last = outline.getPoint(0), outline.getPoint(outline.countPoints() - 1)
    x1, y1, _, _ = place.emu(first.x(), first.y(), 0, 0)
    x2, y2, _, _ = place.emu(last.x(), last.y(), 0, 0)
    elbow = source.attributes[CONNECTOR_TYPE] == CONNECTOR_KINDS["elbow"]
    kind = shapes_module.MSO_CONNECTOR.ELBOW if elbow else shapes_module.MSO_CONNECTOR.STRAIGHT
    connector = slide.shapes.add_connector(kind, x1, y1, x2, y2)
    dx, dy = x2 - x1, y2 - y1
    sites = (SITE_RIGHT, SITE_LEFT) if dx >= 0 else (SITE_LEFT, SITE_RIGHT)
    if abs(dy) > abs(dx):
        sites = (SITE_BOTTOM, SITE_TOP) if dy >= 0 else (SITE_TOP, SITE_BOTTOM)
    connector.begin_connect(ends[0], sites[0])
    connector.end_connect(ends[1], sites[1])
    element = connector._element
    style = element.find(f"{{{P_NS}}}style")
    if style is not None:
        element.remove(style)
    if item.stroke is None or item.stroke_width <= 0:
        connector.line.fill.background()
    else:
        _paint(connector.line.fill, item.stroke, item.stroke_opacity)
        connector.line.width = round(item.stroke_width * place.scale)
        line_style(element.spPr.find(_a("ln")), item.stroke_width, item.dashes, item.linecap, item.linejoin,
                   item.miter_limit)
    return connector


def _geometry_xml(data: PathData, x0: float, y0: float, scale: float, width: int, height: int) -> str:
    """``<a:custGeom>`` with the path in shape-local EMU."""
    from ....model.pathdata.commands import ClosePath, CurveTo, LineTo, MoveTo, QuadTo

    def point(x: float, y: float) -> str:
        return f'<a:pt x="{round((x - x0) * scale)}" y="{round((y - y0) * scale)}"/>'

    parts = []
    for command in data:
        if isinstance(command, MoveTo):
            parts.append(f"<a:moveTo>{point(command.x, command.y)}</a:moveTo>")
        elif isinstance(command, LineTo):
            parts.append(f"<a:lnTo>{point(command.x, command.y)}</a:lnTo>")
        elif isinstance(command, QuadTo):
            parts.append(f"<a:quadBezTo>{point(command.x1, command.y1)}{point(command.x, command.y)}</a:quadBezTo>")
        elif isinstance(command, CurveTo):
            parts.append(f"<a:cubicBezTo>{point(command.x1, command.y1)}{point(command.x2, command.y2)}"
                         f"{point(command.x, command.y)}</a:cubicBezTo>")
        elif isinstance(command, ClosePath):
            parts.append("<a:close/>")
    return (f'<a:custGeom xmlns:a="{A_NS}"><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
            f'<a:rect l="0" t="0" r="r" b="b"/><a:pathLst><a:path w="{width}" h="{height}">'
            f'{"".join(parts)}</a:path></a:pathLst></a:custGeom>')


def _paint(fill: Any, color: Color | None, opacity: float) -> None:
    """A solid fill (with alpha) or none."""
    dml = require("pptx.dml.color")
    if color is None or opacity <= 0:
        fill.background()
        return
    fill.solid()
    red, green, blue, _ = color.uint8
    fill.fore_color.rgb = dml.RGBColor(red, green, blue)
    if opacity < 1:
        solid = fill._xPr.find(_a("solidFill")) if hasattr(fill, "_xPr") else None
        target = solid.find(_a("srgbClr")) if solid is not None else None
        if target is not None:
            alpha = target.makeelement(_a("alpha"), {"val": str(round(opacity * ALPHA_SCALE))})
            target.append(alpha)
