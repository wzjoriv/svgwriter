"""
PowerPoint slides in: DrawingML shapes, pictures, text boxes and equations as native elements.
"""

from __future__ import annotations

import io
import math
import weakref
from typing import TYPE_CHECKING, Any

from ...._internal._math._omml_read import omml_to_latex
from ...._internal._messages import count
from . import require
from ._anim_apply import apply_effect
from ._constants import (
    ALPHA_SCALE,
    ASCENT,
    DEFAULT_TEXT_PT,
    EMU_PER_UNIT,
    LINE_HEIGHT,
    M_NS,
    P_NS,
    PAGE_SIZE_NS,
    PAGE_SIZE_URI,
    POINTS_PER_UNIT,
    PPTX_SIZE_SCALE,
    THEME_RELATIONSHIP,
    TITLE_PLACEHOLDERS,
)
from ._drawingml import _a
from ._model3d_read import shape_items
from ._pptx_guides import read_slide_guides
from ._pptx_outline_read import _custom_path, outline
from ._pptx_text_read import read_text_body
from ._pptx_timing_read import read_timing, read_triggers
from ._xfrm import group_matrix, read_names, read_package, shape_matrix, text_angle

if TYPE_CHECKING:
    from ....document import Document


_SCHEMES: weakref.WeakKeyDictionary[Any, dict[str, str]] = weakref.WeakKeyDictionary()
"""Theme color schemes read so far, by slide master part; dropped with the deck."""
_FONTS: weakref.WeakKeyDictionary[Any, dict[str, str]] = weakref.WeakKeyDictionary()
"""Theme font schemes read so far, by slide master part; dropped with the deck."""

def read_pptx(data: bytes, index: int | None) -> Document | list[Document]:
    """Read one slide, or every slide when *index* is None; see :func:`svgwriter.formats.export._office.read_pptx`."""
    presentation_module = require("pptx")
    from ....document import Document

    deck = presentation_module.Presentation(io.BytesIO(data))
    slides = list(deck.slides)
    if index is not None and not -len(slides) <= index < len(slides):
        raise IndexError(f"the deck has {count(len(slides), 'slide')}, not slide {index}")
    docs = []
    page = _page_size(deck)
    inset = _page_inset(deck)
    for slide in slides if index is None else [slides[index]]:
        size = (deck.slide_width / EMU_PER_UNIT, deck.slide_height / EMU_PER_UNIT)
        doc = Document(*(page or size))
        if page is not None:
            doc.root.view_box = (inset[0], inset[1], size[0] - 2 * inset[0], size[1] - 2 * inset[1])
        read_package(doc, deck.core_properties)
        drawn: dict[int, list[Any]] = {}
        _read_shapes(doc, slide.shapes, drawn)
        for spid, effect in read_timing(slide._element, size):
            for element in drawn.get(spid, []):
                apply_effect(element, effect)
        for clicked, spid, effect in read_triggers(slide._element, size):
            sources = drawn.get(clicked, [])
            for element in drawn.get(spid, []) if sources else []:
                _clicked_effect(element, effect, sources[0])
        guides = read_slide_guides(slide._element)
        if guides:
            doc.guides = guides
        docs.append(doc)
    return docs if index is None else docs[0]


def _page_size(deck: Any) -> tuple[float, float] | None:
    """The page size an svgwriter deck was drawn from, if it recorded one; slides may be scaled from it."""
    for extension in deck.part._element.iterfind(f"{{{P_NS}}}extLst/{{{P_NS}}}ext"):
        page = extension.find(f"{{{PAGE_SIZE_NS}}}page")
        if extension.get("uri") == PAGE_SIZE_URI and page is not None:
            try:
                return float(page.get("width")), float(page.get("height"))
            except (TypeError, ValueError):
                return None
    return None


def _page_inset(deck: Any) -> tuple[float, float]:
    """The letterbox margins, in slide units, around the drawing of an svgwriter deck."""
    for extension in deck.part._element.iterfind(f"{{{P_NS}}}extLst/{{{P_NS}}}ext"):
        page = extension.find(f"{{{PAGE_SIZE_NS}}}page")
        if extension.get("uri") == PAGE_SIZE_URI and page is not None:
            try:
                return float(page.get("inset-x", 0)), float(page.get("inset-y", 0))
            except ValueError:
                return 0.0, 0.0
    return 0.0, 0.0


def _clicked_effect(element: Any, effect: Any, source: Any) -> None:
    """Apply *effect* to *element* so it starts when *source* is clicked (``id.click+delay``)."""
    from ....model.elements import EventStart
    from ....model.elements.animation import AnimationElement

    source.ensure_id()
    before = {id(node) for node in element.iter()}
    apply_effect(element, effect)
    for node in element.iter():
        if id(node) not in before and isinstance(node, AnimationElement):
            node.attributes["begin"] = EventStart(source, "click", effect.begin)


def _read_shapes(parent: Any, shapes: Any, drawn: dict[int, list[Any]]) -> None:
    """Add a slide's or a group's *shapes* to *parent* in drawing order, 3D models as Model3D elements."""
    for shape, model in shape_items(shapes):
        if model is None:
            _read_shape(parent, shape, drawn)
        else:
            drawn.setdefault(shape, []).append(parent.add(model))


def _read_shape(parent: Any, shape: Any, drawn: dict[int, list[Any]]) -> None:
    """Add *shape* (recursing into groups) to *parent* as native elements, listed in *drawn* by shape id."""
    from ....model.elements.structure import A, Group, Image, Pixels

    left, top = (shape.left or 0) / EMU_PER_UNIT, (shape.top or 0) / EMU_PER_UNIT
    width, height = (shape.width or 0) / EMU_PER_UNIT, (shape.height or 0) / EMU_PER_UNIT
    if shape.shape_type is not None and shape.shape_type == require("pptx.enum.shapes").MSO_SHAPE_TYPE.GROUP:
        group = parent.add(Group())
        placement = group_matrix(shape._element)
        if placement is not None:
            group.transform = placement
        read_names(group, shape._element)
        drawn.setdefault(shape.shape_id, []).append(group)
        _read_shapes(group, shape.shapes, drawn)
        return
    element: Any = None
    if hasattr(shape, "image"):
        pixels = Pixels.decode(shape.image.blob)
        element = Image(pixels.rgba(), left, top, width, height, preserve_aspect_ratio="none")
        _clip_picture(element, shape, left, top, width, height)
        fade = shape._element.find(f".//{_a('blip')}/{_a('alphaModFix')}")
        if fade is not None:
            element.set("opacity", int(fade.get("amt", ALPHA_SCALE)) / ALPHA_SCALE)
    else:
        element = _outline(shape, left, top, width, height)
    if element is not None:
        placement = shape_matrix(shape._element, left, top, width, height)
        if placement is not None:
            element.transform = placement
        read_names(element, shape._element)
        address = _link(shape)
        parent.add(A(element, href=address) if address else element)
        drawn.setdefault(shape.shape_id, []).append(element)
    text = _text(shape, left, top)
    if text is not None:
        angle = text_angle(shape._element)
        if angle:
            text.rotate(angle, about=(left + width / 2, top + height / 2))
        if element is None and shape.text_frame.text.strip():
            read_names(text, shape._element)
        label = None if element is not None else _run_link(shape)
        parent.add(A(text, href=label) if label else text)
        drawn.setdefault(shape.shape_id, []).append(text)


def _clip_picture(image: Any, shape: Any, left: float, top: float, width: float, height: float) -> None:
    """Clip *image* to the custom geometry of its picture *shape*, when it has one."""
    from ....model.elements.shapes import Path

    properties = getattr(shape._element, "spPr", None)
    geometry = properties.find(_a("custGeom")) if properties is not None else None
    data = _custom_path(geometry, left, top, width, height) if geometry is not None else None
    if data is not None:
        image.clip(Path(data[0] if isinstance(data, list) else data))


def _link(shape: Any) -> str | None:
    """The hyperlink a click on *shape* follows, or None."""
    try:
        return shape.click_action.hyperlink.address
    except (AttributeError, KeyError, ValueError):
        return None


def _run_link(shape: Any) -> str | None:
    """The hyperlink of the first text run of *shape* that has one, or the shape's own link."""
    if not getattr(shape, "has_text_frame", False):
        return _link(shape)
    for paragraph in shape.text_frame.paragraphs:
        for run in paragraph.runs:
            if run.hyperlink.address:
                return run.hyperlink.address
    return _link(shape)


def _outline(shape: Any, left: float, top: float, width: float, height: float) -> Any:
    """A preset or custom shape as a ``<path>`` with its fill and outline, or None."""
    properties = getattr(shape._element, "spPr", None)
    if properties is None:
        return None
    style = shape._element.find(f"{{{P_NS}}}style")
    return outline(properties, left, top, width, height, scheme=_scheme(shape), style=style)


def _scheme(shape: Any) -> dict[str, str]:
    """The theme color scheme of the slide holding *shape* (``accent1``, ``dk1``, ...) as ``#rrggbb``."""
    master = _master(shape)
    if master is None:
        return {}
    cached = _SCHEMES.get(master)
    if cached is None:
        cached = _SCHEMES[master] = read_scheme(master)
    return cached


def _fonts(shape: Any) -> dict[str, str]:
    """The theme fonts of the slide holding *shape*, by reference (``+mj-lt``, ``+mn-lt``, ...)."""
    master = _master(shape)
    if master is None:
        return {}
    cached = _FONTS.get(master)
    if cached is None:
        cached = _FONTS[master] = read_theme_fonts(master)
    return cached


def _master(shape: Any) -> Any:
    """The slide master part of the slide holding *shape*, or None."""
    try:
        return shape.part.slide.slide_layout.slide_master.part
    except AttributeError:
        return None


def _theme(master: Any) -> Any:
    """The theme related to a slide master or document part, parsed, or None."""
    from lxml import etree  # type: ignore[attr-defined]

    try:
        return etree.fromstring(master.part_related_by(THEME_RELATIONSHIP).blob)
    except (KeyError, ValueError, etree.XMLSyntaxError):
        return None


def read_theme_fonts(master: Any) -> dict[str, str]:
    """The font scheme of the theme related to a slide master, by the reference text uses for each font.

    Parameters
    ----------
    master : Part
        A slide master (or document) part with a theme relationship.

    Returns
    -------
    dict of str to str
        Typefaces by reference: ``+mj-lt``, ``+mj-ea`` and ``+mj-cs`` for the heading (major) fonts,
        ``+mn-lt``, ``+mn-ea`` and ``+mn-cs`` for the body (minor) fonts; empty slots are left out.

    Examples
    --------
    >>> import io, pptx
    >>> from svgwriter.formats.export._office._pptx_read import read_theme_fonts
    >>> deck = pptx.Presentation()
    >>> sorted(read_theme_fonts(deck.slide_masters[0].part))[:2]
    ['+mj-lt', '+mn-lt']
    """
    theme = _theme(master)
    fonts: dict[str, str] = {}
    if theme is None:
        return fonts
    for group, prefix in (("majorFont", "+mj"), ("minorFont", "+mn")):
        found = next(theme.iter(_a(group)), None)
        for script, suffix in (("latin", "lt"), ("ea", "ea"), ("cs", "cs")):
            face = found.find(_a(script)) if found is not None else None
            if face is not None and face.get("typeface"):
                fonts[f"{prefix}-{suffix}"] = str(face.get("typeface"))
    return fonts


def read_scheme(master: Any) -> dict[str, str]:
    """The color scheme of the theme related to a slide master or document part, by slot, as ``#rrggbb``."""
    from lxml import etree  # type: ignore[attr-defined]

    theme = _theme(master)
    if theme is None:
        return {}
    colors = {}
    for entry in theme.iter(_a("clrScheme")):
        for slot in entry:
            value = slot.find(_a("srgbClr"))
            system = slot.find(_a("sysClr"))
            code = value.get("val") if value is not None else system.get("lastClr") if system is not None else None
            if code:
                colors[etree.QName(slot).localname] = "#" + code
        break
    return colors


def _text(shape: Any, left: float, top: float) -> Any:
    """A text box as a :class:`PptxText` wrapping its paragraphs inside the box, an equation, or None."""
    from ....model.elements.structure import Group

    if not getattr(shape, "has_text_frame", False) or not (
            shape.text_frame.text.strip() or _math_text(shape.text_frame._txBody)):
        return None
    frame = shape.text_frame
    if not frame.text.strip():
        return _equation(shape, left, top, Group())
    return read_text_body(frame._txBody, left, top, (shape.width or 0) / EMU_PER_UNIT,  # noqa: SLF001
                          (shape.height or 0) / EMU_PER_UNIT, _scheme(shape), _fonts(shape), heading=_title(shape))


def _title(shape: Any) -> bool:
    """Whether *shape* is a title placeholder, whose text is set in the theme's heading font."""
    found = shape.element.find(f".//{{{P_NS}}}ph")
    return found is not None and found.get("type") in TITLE_PLACEHOLDERS


def _equation(shape: Any, left: float, top: float, group: Any) -> Any:
    """An equation box typeset again as math, at the equation's own size and centered in the box.

    Equations that do not typeset (no math engine, unknown structure) come back as their characters.
    """
    from ...._internal._constants import MATH_SIZE
    from ....library.math import latex
    from ....model.elements.text import Text

    body = shape.text_frame._txBody  # noqa: SLF001 - equations are not exposed by python-pptx
    sizes = [int(node.get("sz")) for node in body.iter(_a("rPr")) if node.get("sz")]
    size_units = (sizes[0] / PPTX_SIZE_SCALE if sizes else DEFAULT_TEXT_PT) / POINTS_PER_UNIT
    center_x = left + shape.width / EMU_PER_UNIT / 2
    center_y = top + shape.height / EMU_PER_UNIT / 2
    try:
        formula = latex(omml_to_latex(body), display=True)
        scale = size_units / float(formula.get(MATH_SIZE) or size_units)
    except Exception:  # noqa: BLE001 - any typesetting failure falls back to the plain characters
        group.add(Text(_math_text(body), x=center_x, y=center_y + size_units * (ASCENT - LINE_HEIGHT / 2),
                       font_size=math.floor(size_units * 100) / 100, text_anchor="middle"))
        return group
    return formula.scale(scale).place(center_x, center_y)


def _math_text(element: Any) -> str:
    """The characters of the Office equations under *element*, in reading order, without their layout."""
    return "".join(node.text or "" for node in element.iter(f"{{{M_NS}}}t"))
