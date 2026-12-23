"""
PowerPoint slides out: one slide per drawing, its shapes, pictures, text boxes, connectors and equations, written with python-pptx.
"""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, Any

from ...._internal._losses import lost
from ....model.attributes.connectors import drawn_ids
from . import require
from ._constants import (
    BLANK_LAYOUT,
    EMU_PER_UNIT,
    P_NS,
    PAGE_SIZE_NS,
    PAGE_SIZE_URI,
    SLIDE_MAX_EMU,
    SLIDE_MIN_EMU,
)
from ._pptx_connect import connector, glue, is_wire, line_end
from ._pptx_guides import page_guides, slide_guides
from ._pptx_links import SlideLinks, link_of
from ._pptx_shapes import Place, freeform, glue_targets, picture
from ._pptx_textbox import equation_box, text_frame, text_layers, textbox
from ._stable import stable_zip, stamp_properties

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item
    from ....document import Document
    from ....types import View3DExport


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


def write_pptx(documents: list[Document], *, effect_scale: float | None = None, view3d: View3DExport = "picture") -> bytes:
    """Write the deck, one slide per document; see :func:`svgwriter.formats.export._office.pptx`."""
    presentation_module = require("pptx")
    from ...._internal._flat._flatten import flatten
    from .._constants import MODEL_ATTRIBUTE
    from ._layout import split_equations, take_text_blocks
    from ._model3d import pictured_models, pptx_model
    from ._pptx_anim import slide_animations

    slide_of = {str(element.get("id")): index for index, document in reversed(list(enumerate(documents)))
                for element in document.root.iter() if element.get("id")}
    links = SlideLinks(slide_of)
    guides = [page_guides(document) for document in documents]
    pictured = [pictured_models(document, view3d, effect_scale) for document in documents]
    animations = [slide_animations(document) for document, _ in pictured]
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
    for scene, (_, equations), animated, boxes, lines, (_, models) in zip(scenes, parts, animations, blocks, guides,
                                                                         pictured, strict=True):
        slide = deck.slides.add_slide(deck.slide_layouts[BLANK_LAYOUT])
        slide.shapes.turbo_add_enabled = True
        place = Place(scale, pad_x + (width - scene.width) / 2, pad_y + (height - scene.height) / 2)
        drawn = drawn_ids([item[0] if isinstance(item, tuple) else item.source for item in scene.painted()]
                          + [run.source for run in scene.texts] + [box.source for box in boxes])
        glued: dict[str, Any] = {}
        wires: dict[int, tuple[Any, Item]] = {}
        for item in scene.painted():
            if isinstance(item, tuple):
                image, matrix = item
                shape = picture(slide, image, matrix, place)
                marked = image.get(MODEL_ATTRIBUTE)
                if marked is not None:
                    pptx_model(slide, shape, models[int(marked)])
                animated.attach(shape, image)
                links.shape(shape, link_of(image), slide)
                glue_targets(glued, shape, image)
            elif is_wire(item.source, drawn):
                shape = connector(slide, item, place)
                animated.attach(shape, item.source)
                links.shape(shape, item.link, slide)
                wires[id(item.source)] = (shape, item)
            elif not line_end(item, wires):
                shape = freeform(slide, item, place)
                animated.attach(shape, item.source)
                links.shape(shape, item.link, slide)
                glue_targets(glued, shape, item.source)
        for run in scene.texts:
            for layer in text_layers(run):
                shape = textbox(slide, layer, place)
                animated.attach(shape, run.source)
                links.run(shape.text_frame.paragraphs[0].runs[0], link_of(run.source), slide)
            glue_targets(glued, shape, run.source)
        for box in boxes:
            shape = text_frame(slide, box, place)
            animated.attach(shape, box.source)
            links.shape(shape, link_of(box.source), slide)
            glue_targets(glued, shape, box.source)
        for shape, item in wires.values():
            glue(shape, item, glued)
        for equation in equations:
            equation_box(slide, equation, place)
        dropped += animated.write(slide, (width, height))
        slide_guides(slide, lines, place)
    links.finish(deck.slides)
    lost("animation dropped (PowerPoint can't play it)", "animations dropped (PowerPoint can't play them)",
         len(dropped), sorted(set(dropped)))
    buffer = io.BytesIO()
    stamp_properties(deck.core_properties)
    deck.save(buffer)
    return stable_zip(buffer.getvalue())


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
