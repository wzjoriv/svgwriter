"""
PowerPoint guides out and in: a drawing's horizontal and vertical guides as the slide's own guides.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any
from xml.sax.saxutils import quoteattr

from ...._internal._losses import lost
from ._constants import (
    A_NS,
    EMU_PER_UNIT,
    GUIDE_DIGITS,
    GUIDE_EMU,
    GUIDE_ORIENT,
    P15_NS,
    P_NS,
    SLIDE_GUIDES_URI,
)

if TYPE_CHECKING:
    from ...._document.guides import Guide
    from ....document import Document
    from ._pptx_shapes import Place

SlideGuide = tuple[str, float, "Guide"]


def page_guides(document: Document) -> list[SlideGuide]:
    """The guides of *document* PowerPoint can hold: orientation, position on the page and the guide.

    Guides at an angle other than horizontal or vertical are reported lost.

    Parameters
    ----------
    document : Document
        The drawing.

    Returns
    -------
    list of (str, float, Guide)
        ``"horz"`` or ``"vert"``, the guide's page y or x, and the guide itself.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._pptx_guides import page_guides
    >>> doc = svg.Document(100, 50)
    >>> doc.guides = [svg.Guide.horizontal(20), svg.Guide.vertical(30)]
    >>> [(orient, position) for orient, position, _ in page_guides(doc)]
    [('horz', 20.0), ('vert', 30.0)]
    """
    from ...._internal._render._rendering import view_matrix
    from ....ops._render import page_size

    found: list[SlideGuide] = []
    angled = 0
    view = view_matrix(document, *page_size(document))
    for guide in document.guides:
        turn = math.radians(guide.angle)
        x, y = view.map(guide.x, guide.y)
        dx, dy = view.a * math.cos(turn) + view.c * math.sin(turn), view.b * math.cos(turn) + view.d * math.sin(turn)
        angle = round(math.degrees(math.atan2(dy, dx))) % 180
        orient = GUIDE_ORIENT.get(angle)
        if orient is None:
            angled += 1
            continue
        found.append((orient, float(y if orient == GUIDE_ORIENT[0] else x), guide))
    lost("slanted guide dropped (PowerPoint guides are horizontal or vertical)",
         "slanted guides dropped (PowerPoint guides are horizontal or vertical)", angled)
    return found


def slide_guides(slide: Any, guides: list[SlideGuide], place: Place) -> None:
    """Write *guides* into the extension list of *slide*, where PowerPoint keeps a slide's guides.

    Examples
    --------
    >>> import io, pptx
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 50)
    >>> doc.guides = [svg.Guide.vertical(50, label="middle", color="#ff0000")]
    >>> slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]
    >>> 'name="middle"' in slide._element.xml and 'orient="vert"' in slide._element.xml
    True
    """
    if not guides:
        return
    from pptx.oxml import parse_xml

    from ....model.color.color import as_color

    entries = []
    for number, (orient, position, guide) in enumerate(guides, start=1):
        offset = place.dy if orient == GUIDE_ORIENT[0] else place.dx
        name = f" name={quoteattr(guide.label)}" if guide.label else ""
        color = ""
        if guide.color is not None:
            red, green, blue, _ = as_color(guide.color).uint8
            color = f'<p15:clr><a:srgbClr val="{red:02X}{green:02X}{blue:02X}"/></p15:clr>'
        entries.append(f'<p15:guide id="{number}"{name} orient="{orient}" '
                       f'pos="{round((position + offset) * place.scale / GUIDE_EMU)}" userDrawn="1">{color}</p15:guide>')
    root = slide._element
    extensions = root.find(f"{{{P_NS}}}extLst")
    if extensions is None:
        extensions = parse_xml(f'<p:extLst xmlns:p="{P_NS}"/>')
        root.append(extensions)
    extensions.append(parse_xml(
        f'<p:ext xmlns:p="{P_NS}" xmlns:a="{A_NS}" uri="{SLIDE_GUIDES_URI}"><p15:sldGuideLst xmlns:p15="{P15_NS}">'
        f'{"".join(entries)}</p15:sldGuideLst></p:ext>'))


def read_slide_guides(slide: Any) -> list[Guide]:
    """The guides kept in the extension list of a slide's ``<p:sld>``, in slide user units.

    Parameters
    ----------
    slide : lxml element
        The slide's root element.

    Returns
    -------
    list of Guide
        Horizontal and vertical guides with their labels and colours, in the order stored.

    Examples
    --------
    >>> import io, pptx
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._pptx_guides import read_slide_guides
    >>> doc = svg.Document(400, 200)
    >>> doc.guides = [svg.Guide.vertical(30, label="edge", color="#ff0000")]
    >>> read_slide_guides(pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]._element)
    [Guide(x=30.0, y=0.0, angle=90.0, label='edge', color='#ff0000', locked=False)]
    """
    from ...._document.guides import Guide

    guides = []
    for extension in slide.iterfind(f"{{{P_NS}}}extLst/{{{P_NS}}}ext"):
        if extension.get("uri") != SLIDE_GUIDES_URI:
            continue
        for entry in extension.iterfind(f"{{{P15_NS}}}sldGuideLst/{{{P15_NS}}}guide"):
            try:
                position = round(int(entry.get("pos", 0)) * GUIDE_EMU / EMU_PER_UNIT, GUIDE_DIGITS)
            except ValueError:
                continue
            value = entry.find(f"{{{P15_NS}}}clr/{{{A_NS}}}srgbClr")
            color = "#" + value.get("val", "").lower() if value is not None and value.get("val") else None
            label = entry.get("name") or None
            if entry.get("orient", GUIDE_ORIENT[0]) == GUIDE_ORIENT[90]:
                guides.append(Guide.vertical(position, label=label, color=color))
            else:
                guides.append(Guide.horizontal(position, label=label, color=color))
    return guides
