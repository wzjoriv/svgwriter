"""
Word documents in: paragraphs, headings, quotes, lists and links as themed text, pictures and shapes in flow or where anchored.
"""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, Any

from .._constants import BODY_SIZE, BULLET, HEADING_SIZES, INDENT_PER_LEVEL, LINE_HEIGHT, MARGIN
from .._text import Figure, Line, stack
from . import require
from ._constants import (
    ALPHA_SCALE,
    AM3D_NS,
    ASCENT,
    EMU_PER_UNIT,
    HALF_POINTS_PER_UNIT,
    HEADING_STYLE_RE,
    HEX_COLOR_RE,
    INLINE_GAP,
    LIST_STYLE,
    M_NS,
    MC_NS,
    NUMBERED_STYLE,
    OFF_VALUES,
    PIC,
    QUOTE_STYLES,
    REL,
    TITLE_STYLE,
    TWIPS_PER_UNIT,
    W14_NS,
    W_NS,
    WORD_LIGATURES,
    WORD_THEME_COLORS,
    WP,
    WPS,
)
from ._drawingml import _a
from ._model3d_read import read_model
from ._pptx_outline_read import _custom_path, outline
from ._pptx_read import read_scheme
from ._xfrm import read_names, read_package, shape_matrix, text_angle

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["read_docx"]


def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _wp(tag: str) -> str:
    return f"{{{WP}}}{tag}"


def read_docx(data: bytes) -> Document:
    """Read the text and drawings of a Word document; see :func:`vecscript.formats.export._office.read_docx`."""
    word = require("docx")
    from ....document import Document

    source = word.Document(io.BytesIO(data))
    addresses = {key: rel.target_ref for key, rel in source.part.rels.items() if rel.is_external}
    reader = _Reader(source.part.related_parts, read_scheme(source.part), addresses)
    flow: list[Line | Figure] = []
    for node in source.element.body:
        if node.tag == _w("p"):
            flow.extend(reader.paragraph(node))
        elif node.tag == _w("tbl"):
            for paragraph in node.iter(_w("p")):
                flow.extend(reader.paragraph(paragraph))
    canvas = _canvas_height(source.element.body)
    if canvas is not None and not any(
            isinstance(block, Figure) or "".join(str(getattr(r, "text_content", r)) for r in block.runs).strip()
            for block in flow):
        doc = Document()
        read_package(doc, source.core_properties)
        for element in reader.floating:
            doc.add(element)
        right = max((box.right for box in (getattr(e, "bbox", None) for e in reader.floating) if box), default=0.0)
        doc.root.set("viewBox", f"0 0 {right} {canvas}")
        doc.root.set("width", right)
        doc.root.set("height", canvas)
        return doc
    doc = Document()
    read_package(doc, source.core_properties)
    group = stack(flow, gap=INLINE_GAP)
    if len(group):
        doc.add(group)
    for element in reader.floating:
        doc.add(element)
    return doc.fit_to_content(padding=MARGIN)


def _canvas_height(body: Any) -> float | None:
    """The height of the drawing paragraph vecscript writes, when it is the only one: exact spacing, anchors only."""
    paragraphs = [node for node in body if node.tag == _w("p")]
    if len(paragraphs) != 1 or next(paragraphs[0].iter(_wp("anchor")), None) is None:
        return None
    spacing = paragraphs[0].find(f"{_w('pPr')}/{_w('spacing')}")
    if spacing is None or spacing.get(_w("lineRule")) != "exact" or not spacing.get(_w("line"), "").isdigit():
        return None
    return int(spacing.get(_w("line"))) / TWIPS_PER_UNIT


class _Reader:
    """Turns Word paragraphs into lines and figures, collecting anchored items on the side."""

    def __init__(self, parts: Any, scheme: dict[str, str], addresses: dict[str, str] | None = None) -> None:
        self.parts = parts
        self.scheme = scheme
        self.addresses = addresses or {}
        self.floating: list[Element] = []
        self.counters: dict[int, int] = {}

    def paragraph(self, node: Any) -> list[Line | Figure]:
        """The lines and inline figures of one ``<w:p>``."""
        properties = node.find(_w("pPr"))
        style = _value(properties, "pStyle") or ""
        level = _heading_level(style, properties)
        size = HEADING_SIZES[level] if level else BODY_SIZE
        blocks: list[Line | Figure] = []
        marker = "" if level else self._marker(style, properties)
        role = _role(style, level, bool(marker))
        runs: list[object] = [marker] if marker else []
        sizes: list[float] = []
        indent = _list_level(properties) * INDENT_PER_LEVEL if runs else 0.0

        def flush() -> None:
            blocks.append(Line(tuple(runs), max(sizes, default=size), indent, role=role))
            runs.clear()
            sizes.clear()

        for run, run_size in self._pieces(node):
            if isinstance(run, Figure):
                if any(str(getattr(r, "text_content", r)).strip() for r in runs):
                    flush()
                runs.clear()
                blocks.append(run)
            elif run is None:
                flush()
            else:
                runs.append(run)
                sizes.append(run_size or size)
        if runs or not blocks:
            flush()
        return blocks

    def _marker(self, style: str, properties: Any) -> str:
        """The bullet or number that starts a list paragraph, or an empty string."""
        numbered = style.startswith(NUMBERED_STYLE)
        listed = numbered or style.startswith(LIST_STYLE) or (
            properties is not None and properties.find(_w("numPr")) is not None)
        level = _list_level(properties)
        for deeper in [key for key in self.counters if key > level]:
            del self.counters[deeper]
        if not listed:
            self.counters.clear()
            return ""
        if not numbered:
            return BULLET
        self.counters[level] = self.counters.get(level, 0) + 1
        return f"{self.counters[level]}. "

    def _pieces(self, node: Any) -> list[tuple[Any, float | None]]:
        """Styled runs, figures and line breaks (None) of a paragraph, in reading order."""
        pieces: list[tuple[Any, float | None]] = []
        for child in node:
            if child.tag == _w("r"):
                pieces.extend(self._run(child))
            elif child.tag in (f"{{{M_NS}}}oMath", f"{{{M_NS}}}oMathPara"):
                text = "".join(t.text or "" for t in child.iter(f"{{{M_NS}}}t"))
                pieces.append((text, None))
            elif child.tag == _w("hyperlink"):
                linked = [piece for run in child.iter(_w("r")) for piece in self._run(run, link=True)]
                address = self.addresses.get(str(child.get(f"{{{REL}}}id")))
                pieces.extend(_linked(linked, address) if address else linked)
            elif child.tag != _w("pPr"):
                for run in child.iter(_w("r")):
                    pieces.extend(self._run(run))
        return pieces

    def _run(self, run: Any, link: bool = False) -> list[tuple[Any, float | None]]:
        """One ``<w:r>`` as styled text pieces (``link``-role runs inside a hyperlink), breaks and figures."""
        from ....model.elements.text import TSpan

        style, size = _run_style(run.find(_w("rPr")), self.scheme)
        pieces: list[tuple[Any, float | None]] = []
        for child in run:
            text = {_w("t"): child.text or "", _w("tab"): " ", _w("noBreakHyphen"): "-"}.get(child.tag)
            if text is not None:
                piece = TSpan(text, **style) if style or link else text
                pieces.append((piece.as_role("link") if link else piece, size))
            elif child.tag in (_w("br"), _w("cr")):
                pieces.append((None, None))
            elif child.tag in (_w("drawing"), f"{{{MC_NS}}}AlternateContent"):
                drawing = child if child.tag == _w("drawing") else next(child.iter(_w("drawing")), None)
                if drawing is not None:
                    pieces.extend((figure, None) for figure in self._drawing(drawing))
        return pieces

    def _drawing(self, drawing: Any) -> list[Figure]:
        """Inline pictures and shapes as figures; anchored ones go to :attr:`floating`."""
        figures = []
        for holder in drawing:
            width, height = _extent(holder)
            if holder.tag == _wp("anchor"):
                x, y = (_offset(holder, axis) for axis in ("positionH", "positionV"))
                self.floating.extend(_items(holder, self, x, y, width, height))
            elif holder.tag == _wp("inline") and _items(holder, self, 0.0, 0.0, width, height):
                figures.append(Figure(height, lambda top, h=holder, w=width, t=height: _group(
                    _items(h, self, 0.0, top, w, t))))
        return figures


def _group(elements: list[Element]) -> Element:
    from ....model.elements.structure import Group

    return elements[0] if len(elements) == 1 else Group(*elements)


def _value(properties: Any, tag: str) -> str | None:
    found = properties.find(_w(tag)) if properties is not None else None
    return found.get(_w("val")) if found is not None else None


def _role(style: str, level: int, listed: bool) -> str:
    """The theme role of a paragraph: ``title``, ``heading.<level>``, ``list``, ``quote`` or ``body``."""
    if style == TITLE_STYLE:
        return "title"
    if level:
        return f"heading.{level}"
    if listed:
        return "list"
    return "quote" if style in QUOTE_STYLES else "body"


def _heading_level(style: str, properties: Any) -> int:
    """1-6 for a title or heading paragraph, 0 otherwise."""
    if style == TITLE_STYLE:
        return 1
    match = HEADING_STYLE_RE.match(style)
    outline = _value(properties, "outlineLvl")
    level = int(match.group(1)) if match else int(outline) + 1 if outline is not None else 0
    return min(level, max(HEADING_SIZES))


def _list_level(properties: Any) -> int:
    numbering = properties.find(_w("numPr")) if properties is not None else None
    level = _value(numbering, "ilvl") if numbering is not None else None
    return int(level) if level is not None else 0


def _on(properties: Any, tag: str) -> bool:
    found = properties.find(_w(tag))
    return found is not None and found.get(_w("val"), "1") not in OFF_VALUES


def _run_style(properties: Any, scheme: dict[str, str] | None = None) -> tuple[dict[str, Any], float | None]:
    """A run's bold, italic, underline, strike, size, color and font as tspan attributes, plus its size."""
    if properties is None:
        return {}, None
    style: dict[str, Any] = {}
    if _on(properties, "b"):
        style["font_weight"] = "bold"
    if _on(properties, "i"):
        style["font_style"] = "italic"
    decorations = [name for tag, name in (("u", "underline"), ("strike", "line-through")) if _on(properties, tag)]
    if decorations:
        style["text_decoration"] = " ".join(decorations)
    half_points = _value(properties, "sz")
    size = int(half_points) / HALF_POINTS_PER_UNIT if half_points else None
    if size is not None:
        style["font_size"] = size
    color = _color(properties.find(_w("color")), scheme or {})
    if color:
        style["fill"] = color
    fonts = properties.find(_w("rFonts"))
    family = fonts.get(_w("ascii")) if fonts is not None else None
    if family:
        style["font_family"] = family
    ligatures = _ligatures(properties)
    if ligatures is not None:
        style["font_variant_ligatures"] = ligatures
    style.update(_text_outline(properties))
    return style, size


def _ligatures(properties: Any) -> str | None:
    """A run's ``w14:ligatures`` as ``font-variant-ligatures``: ``"normal"``, keywords, or None for none."""
    found = properties.find(f"{{{W14_NS}}}ligatures")
    value = found.get(f"{{{W14_NS}}}val", "none") if found is not None else "none"
    if value == "none":
        return None
    kinds = list(WORD_LIGATURES) if value == "all" else [
        kind for kind in WORD_LIGATURES if kind.lower() in value.lower()]
    if kinds == ["standard", "contextual"]:
        return "normal"
    return " ".join(keyword if kind in kinds else f"no-{keyword}" for kind, (_, keyword) in WORD_LIGATURES.items())


def _extent(holder: Any) -> tuple[float, float]:
    extent = holder.find(_wp("extent"))
    if extent is None:
        return 0.0, 0.0
    return int(extent.get("cx", 0)) / EMU_PER_UNIT, int(extent.get("cy", 0)) / EMU_PER_UNIT


def _offset(anchor: Any, axis: str) -> float:
    position = anchor.find(_wp(axis))
    offset = position.find(_wp("posOffset")) if position is not None else None
    return int(offset.text) / EMU_PER_UNIT if offset is not None and offset.text else 0.0


def _items(holder: Any, reader: _Reader, x: float, y: float, width: float, height: float) -> list[Element]:
    """The 3D model, picture, shape and text-box text of one drawing at the given box, turned, named and linked
    as Word drew it."""
    from ....model.elements.structure import A

    parts = reader.parts
    graphic = next(holder.iter(f"{{{PIC}}}pic", f"{{{WPS}}}wsp"), None)
    model = read_model(holder, lambda target: parts[target].blob if target in parts else None, x, y, width, height)
    shape = model or _picture(holder, parts, x, y, width, height) or _shape(holder, reader.scheme, x, y, width, height)
    if model is None and shape is not None and graphic is not None:
        placement = shape_matrix(graphic, x, y, width, height)
        if placement is not None:
            shape.transform = placement
    found = [shape]
    content = next(holder.iter(_w("txbxContent")), None)
    if content is not None:
        reader = _Reader(reader.parts, reader.scheme, reader.addresses)
        lines = [block for node in content.iter(_w("p")) for block in reader.paragraph(node)]
        text = stack(lines)
        if len(text):
            first = next(block for block in lines if isinstance(block, Line))
            text.translate(x, y + first.size * (ASCENT - LINE_HEIGHT))
            angle = text_angle(graphic) if graphic is not None else 0.0
            if angle:
                text.rotate(angle, about=(x + width / 2, y + height / 2))
            found.append(text)
    found = [element for element in found if element is not None]
    if found:
        read_names(found[0], holder)
    clicked = next(holder.iter(_a("hlinkClick")), None)
    address = reader.addresses.get(str(clicked.get(f"{{{REL}}}id"))) if clicked is not None else None
    return [A(element, href=address) for element in found] if address else found


def _picture(holder: Any, parts: Any, x: float, y: float, width: float, height: float) -> Any:
    """An ``<image>`` for a picture whose bytes are in the package, clipped to its outline and faded, or None."""
    from ....model.elements.shapes import Path
    from ....model.elements.structure import Image, Pixels

    blip = next(holder.iter(_a("blip"), f"{{{AM3D_NS}}}blip"), None)
    target = blip.get(f"{{{REL}}}embed") if blip is not None else None
    if blip is None or target is None or target not in parts:
        return None
    try:
        pixels = Pixels.decode(parts[target].blob)
    except ValueError:
        return None
    image = Image(pixels.rgba(), x, y, width, height, preserve_aspect_ratio="none")
    geometry = next(holder.iter(f"{{{PIC}}}spPr"), None)
    custom = geometry.find(_a("custGeom")) if geometry is not None else None
    data = _custom_path(custom, x, y, width, height) if custom is not None else None
    if data is not None:
        image.clip(Path(data[0] if isinstance(data, list) else data))
    fade = blip.find(_a("alphaModFix"))
    if fade is not None:
        image.set("opacity", int(fade.get("amt", ALPHA_SCALE)) / ALPHA_SCALE)
    return image


def _shape(holder: Any, scheme: dict[str, str], x: float, y: float, width: float, height: float) -> Any:
    """A ``<path>`` for a Word shape (preset or custom geometry) with its fill and outline, or None.

    Theme colors come from *scheme*, for the shape's own fills and for its ``<wps:style>`` references.
    """
    properties = next(holder.iter(f"{{{WPS}}}spPr"), None)
    if properties is None:
        return None
    return outline(properties, x, y, width, height, scheme=scheme, style=next(holder.iter(f"{{{WPS}}}style"), None))


def _color(node: Any, scheme: dict[str, str]) -> str | None:
    """A run's ``<w:color>`` as ``#rrggbb``: its theme color (with ``themeTint`` and ``themeShade``) or its value."""
    if node is None:
        return None
    slot = node.get(_w("themeColor"))
    code = scheme.get(WORD_THEME_COLORS.get(slot or "", slot or ""))
    if code is None:
        value = node.get(_w("val"), "")
        return f"#{value.lower()}" if HEX_COLOR_RE.fullmatch(value) else None
    channels = [int(code[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    shade, tint = node.get(_w("themeShade")), node.get(_w("themeTint"))
    if shade:
        channels = [channel * int(shade, 16) / 255 for channel in channels]
    if tint:
        share = int(tint, 16) / 255
        channels = [channel * share + (1 - share) for channel in channels]
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in channels)


def _linked(pieces: list[tuple[Any, float | None]], address: str) -> list[tuple[Any, float | None]]:
    """The text pieces of a hyperlink wrapped in one ``<a>`` to *address*; breaks and figures stay as they are."""
    from ....model.elements.structure import A

    out: list[tuple[Any, float | None]] = []
    for piece, size in pieces:
        if piece is not None and getattr(piece, "tag", None) == "tspan":
            out.append((A(piece, href=address), size))
        else:
            out.append((piece, size))
    return out


def _text_outline(properties: Any) -> dict[str, Any]:
    """A run's ``w14:textOutline`` in a solid color as ``stroke`` and ``stroke_width`` (and its opacity), else nothing."""
    outline = properties.find(f"{{{W14_NS}}}textOutline")
    color = outline.find(f"{{{W14_NS}}}solidFill/{{{W14_NS}}}srgbClr") if outline is not None else None
    value = str(color.get(f"{{{W14_NS}}}val", "")) if color is not None else ""
    if outline is None or color is None or not HEX_COLOR_RE.fullmatch(value):
        return {}
    style: dict[str, Any] = {"stroke": f"#{value.lower()}",
                             "stroke_width": int(outline.get(f"{{{W14_NS}}}w", EMU_PER_UNIT)) / EMU_PER_UNIT}
    alpha = color.find(f"{{{W14_NS}}}alpha")
    if alpha is not None:
        style["stroke_opacity"] = 1 - int(alpha.get(f"{{{W14_NS}}}val", 0)) / ALPHA_SCALE
    return style
