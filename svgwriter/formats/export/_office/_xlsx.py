"""
Excel drawings out and in: the PowerPoint shapes of a drawing moved onto a worksheet, and a worksheet's shapes read back.

PowerPoint slides and Excel worksheets hold the same DrawingML shapes, so the workbook takes the shapes of the
slide :func:`~._pptx.write_pptx` draws, and reading a worksheet moves its shapes onto a slide for the deck reader.
"""

from __future__ import annotations

import io
import posixpath
import zipfile
from typing import TYPE_CHECKING, Any

from ...._internal._constants import PX_PER_PT
from ...._internal._escape import escape_quoted
from ...._internal._messages import count
from . import require
from ._constants import (
    A_NS,
    COLUMN_PADDING,
    DEFAULT_COLUMN_CHARS,
    DEFAULT_ROW_POINTS,
    DIGIT_WIDTH,
    EMU_PER_UNIT,
    P_NS,
    R_NS,
    SHEET_DRAWING,
    XDR_NS,
)
from ._stable import stable_zip, stamp_properties
from ._xfrm import child_text, describe_package

if TYPE_CHECKING:
    from ....document import Document

__all__ = ["read_xlsx", "write_xlsx"]

_PACKAGE_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
_SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_DRAWING_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing"
_IMAGE_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
_CORE_PART = "docProps/core.xml"
_DC_NS = "http://purl.org/dc/elements/1.1/"
_HYPERLINK_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
_DRAWING_CONTENT = "application/vnd.openxmlformats-officedocument.drawing+xml"
_NON_VISUAL = {"nvSpPr": "cNvSpPr", "nvPicPr": "cNvPicPr", "nvCxnSpPr": "cNvCxnSpPr", "nvGrpSpPr": "cNvGrpSpPr",
               "nvGraphicFramePr": "cNvGraphicFramePr"}
"""Non-visual property groups of shapes; a slide's hold a ``nvPr`` a worksheet's lack."""


def write_xlsx(document: Document, *, effect_scale: float | None = None) -> bytes:
    """A workbook whose first sheet holds the drawing as editable shapes, one group anchored at cell A1.

    Parameters
    ----------
    document : Document
        The drawing.
    effect_scale : float, optional
        Pixels per user unit for pictures of elements with filters or masks; None drops the effects.

    Returns
    -------
    bytes
        The ``.xlsx`` file.

    Examples
    --------
    >>> import io, zipfile
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._xlsx import write_xlsx
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(0, 0, 40, 20, fill="teal")
    >>> b"<xdr:sp>" in zipfile.ZipFile(io.BytesIO(write_xlsx(doc))).read("xl/drawings/drawing1.xml")
    True
    """
    from lxml import etree  # type: ignore[attr-defined]

    workbook_module = require("openpyxl")
    from pptx import Presentation

    from ._pptx import write_pptx

    deck = Presentation(io.BytesIO(write_pptx([document], effect_scale=effect_scale, effects=False)))
    slide = deck.slides[0]
    group, media, links = _drawing_group(slide, int(deck.slide_width or 0), int(deck.slide_height or 0), document)
    book = workbook_module.Workbook()
    describe_package(book.properties, document)
    stamp_properties(book.properties)
    buffer = io.BytesIO()
    book.save(buffer)
    width, height = (round(extent * EMU_PER_UNIT) for extent in _page(document))
    anchor = (f'<xdr:wsDr xmlns:xdr="{XDR_NS}" xmlns:a="{A_NS}" xmlns:r="{R_NS}"><xdr:oneCellAnchor><xdr:from>'
              '<xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>0</xdr:row><xdr:rowOff>0</xdr:rowOff>'
              f'</xdr:from><xdr:ext cx="{width}" cy="{height}"/>{etree.tostring(group, encoding="unicode")}'
              "<xdr:clientData/></xdr:oneCellAnchor></xdr:wsDr>")
    return stable_zip(_with_drawing(buffer.getvalue(), anchor.encode(), media, links))


def read_xlsx(data: bytes, *, sheet: int = 0) -> Document:
    """The shapes and pictures drawn on a worksheet, placed by their cell anchors; see
    :func:`svgwriter.formats.export._office.read_xlsx`."""
    from lxml import etree  # type: ignore[attr-defined]

    require("pptx")
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        names = set(package.namelist())
        sheets = _sheet_paths(package)
        if not -len(sheets) <= sheet < len(sheets):
            raise IndexError(f"the workbook has {count(len(sheets), 'sheet')}, not sheet {sheet}")
        path = sheets[sheet]
        worksheet = etree.fromstring(package.read(path))
        grid = _Grid(worksheet)
        drawing = next((target for kind, target in _relations(package, path).values() if kind == _DRAWING_TYPE), None)
        if drawing is None or drawing not in names:
            anchors, parts = etree.Element(f"{{{XDR_NS}}}wsDr"), {}
        else:
            anchors, parts = etree.fromstring(package.read(drawing)), _relations(package, drawing)
        deck = _deck(package, anchors, parts, grid)
    from ._pptx_read import read_pptx

    back = read_pptx(deck, 0)
    assert not isinstance(back, list)
    return back


def _page(document: Document) -> tuple[float, float]:
    from ....ops._render import page_size

    return page_size(document)


def _drawing_group(slide: Any, slide_width: int, slide_height: int, document: Document) -> tuple[Any, dict, dict]:
    """The slide's shapes as one worksheet group sized to the drawing, with the pictures and links they use."""
    from lxml import etree  # type: ignore[attr-defined]

    width, height = (round(extent * EMU_PER_UNIT) for extent in _page(document))
    group = etree.Element(f"{{{XDR_NS}}}grpSp", nsmap={"xdr": XDR_NS, "a": A_NS, "r": R_NS})
    names = etree.SubElement(group, f"{{{XDR_NS}}}nvGrpSpPr")
    etree.SubElement(names, f"{{{XDR_NS}}}cNvPr", {"id": "1", "name": child_text(document.root, "title") or "Drawing"})
    etree.SubElement(names, f"{{{XDR_NS}}}cNvGrpSpPr")
    properties = etree.SubElement(group, f"{{{XDR_NS}}}grpSpPr")
    transform = etree.SubElement(properties, f"{{{A_NS}}}xfrm")
    for tag, values in (("off", ("x", "0", "y", "0")), ("ext", ("cx", str(width), "cy", str(height))),
                        ("chOff", ("x", "0", "y", "0")),
                        ("chExt", ("cx", str(slide_width), "cy", str(slide_height)))):
        etree.SubElement(transform, f"{{{A_NS}}}{tag}", {values[0]: values[1], values[2]: values[3]})
    media: dict[str, tuple[str, bytes]] = {}
    links: dict[str, str] = {}
    for shape in slide.shapes._spTree:  # noqa: SLF001 - the slide's shapes move whole
        if etree.QName(shape).localname in ("sp", "pic", "cxnSp", "grpSp", "graphicFrame"):
            group.append(_retag(shape, P_NS, XDR_NS))
    for node in group.iter():
        for key in (f"{{{R_NS}}}embed", f"{{{R_NS}}}id", f"{{{R_NS}}}link"):
            identifier = node.get(key)
            if identifier is None or identifier not in slide.part.rels:
                continue
            relation = slide.part.rels[identifier]
            if relation.is_external:
                links[identifier] = relation.target_ref
            elif relation.reltype == _IMAGE_TYPE:
                media[identifier] = (posixpath.basename(relation.target_part.partname), relation.target_part.blob)
            else:
                del node.attrib[key]
    return group, media, links


def _retag(element: Any, source: str, target: str) -> Any:
    """A copy of a shape with its *source*-namespace tags in *target*, adding or dropping the slide-only ``nvPr``."""
    from copy import deepcopy

    from lxml import etree  # type: ignore[attr-defined]

    copy = deepcopy(element)
    for node in list(copy.iter()):
        if not isinstance(node.tag, str):
            continue
        name = etree.QName(node)
        if name.namespace != source:
            continue
        if name.localname == "nvPr":
            node.getparent().remove(node)
            continue
        node.tag = f"{{{target}}}{name.localname}"
        if target == P_NS and name.localname in _NON_VISUAL:
            etree.SubElement(node, f"{{{P_NS}}}nvPr")
    etree.cleanup_namespaces(copy)
    return copy


def _with_drawing(workbook: bytes, drawing: bytes, media: dict[str, tuple[str, bytes]], links: dict[str, str]) -> bytes:
    """*workbook* with *drawing* as its first sheet's drawing part, its pictures and links related to it."""
    relations = "".join(
        f'<Relationship Id="{key}" Type="{_IMAGE_TYPE}" Target="../media/{escape_quoted(name)}"/>'
        for key, (name, _) in media.items())
    relations += "".join(f'<Relationship Id="{key}" Type="{_HYPERLINK_TYPE}" Target="{escape_quoted(url)}" '
                         f'TargetMode="External"/>' for key, url in links.items())
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(workbook)) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            content = source.read(info)
            if info.filename == "[Content_Types].xml":
                extensions = {posixpath.splitext(name)[1].lstrip(".").lower() for name, _ in media.values()}
                defaults = "".join(f'<Default Extension="{extension}" ContentType="image/{extension}"/>'
                                   for extension in sorted(extensions) if f'Extension="{extension}"'.encode() not in content)
                content = content.replace(b"</Types>", (defaults + f'<Override PartName="/xl/drawings/drawing1.xml" '
                                                        f'ContentType="{_DRAWING_CONTENT}"/></Types>').encode())
            elif info.filename == SHEET_DRAWING:
                content = content.replace(b"</worksheet>", f'<drawing xmlns:r="{R_NS}" r:id="rIdDrawing1"/>'
                                          f"</worksheet>".encode())
            target.writestr(info, content)
        target.writestr("xl/worksheets/_rels/sheet1.xml.rels",
                        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{_PACKAGE_NS}">'
                        f'<Relationship Id="rIdDrawing1" Type="{_DRAWING_TYPE}" Target="../drawings/drawing1.xml"/>'
                        "</Relationships>")
        target.writestr("xl/drawings/drawing1.xml", b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + drawing)
        target.writestr("xl/drawings/_rels/drawing1.xml.rels",
                        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{_PACKAGE_NS}">'
                        f"{relations}</Relationships>")
        for name, blob in media.values():
            target.writestr(f"xl/media/{name}", blob)
    return out.getvalue()


def _sheet_paths(package: zipfile.ZipFile) -> list[str]:
    """The part names of the workbook's worksheets, in tab order."""
    from lxml import etree  # type: ignore[attr-defined]

    book = etree.fromstring(package.read("xl/workbook.xml"))
    relations = _relations(package, "xl/workbook.xml")
    return [relations[str(entry.get(f"{{{R_NS}}}id"))][1] for entry in book.iter(f"{{{_SHEET_NS}}}sheet")
            if str(entry.get(f"{{{R_NS}}}id")) in relations]


def _relations(package: zipfile.ZipFile, part: str) -> dict[str, tuple[str, str]]:
    """The relationships of *part*: id to type and target (a part name, or an address for external ones)."""
    from lxml import etree  # type: ignore[attr-defined]

    folder, name = posixpath.split(part)
    path = posixpath.join(folder, "_rels", name + ".rels")
    if path not in package.namelist():
        return {}
    found = {}
    for entry in etree.fromstring(package.read(path)):
        target = str(entry.get("Target", ""))
        if entry.get("TargetMode") != "External":
            target = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
        found[str(entry.get("Id"))] = (str(entry.get("Type")), target)
    return found


class _Grid:
    """Column and row edges of a worksheet in EMU, from its column widths and row heights."""

    def __init__(self, worksheet: Any) -> None:
        defaults = worksheet.find(f"{{{_SHEET_NS}}}sheetFormatPr")
        chars = float(defaults.get("defaultColWidth", 0) or 0) if defaults is not None else 0.0
        self.column = _column_emu(chars or DEFAULT_COLUMN_CHARS)
        points = float(defaults.get("defaultRowHeight", DEFAULT_ROW_POINTS)) if defaults is not None else DEFAULT_ROW_POINTS
        self.row = round(points * PX_PER_PT * EMU_PER_UNIT)
        self.columns: dict[int, int] = {}
        for entry in worksheet.iter(f"{{{_SHEET_NS}}}col"):
            for index in range(int(entry.get("min", 1)) - 1, min(int(entry.get("max", 1)), 16384)):
                self.columns[index] = _column_emu(float(entry.get("width", DEFAULT_COLUMN_CHARS)))
        self.rows = {int(entry.get("r", 1)) - 1: round(float(entry.get("ht")) * PX_PER_PT * EMU_PER_UNIT)
                     for entry in worksheet.iter(f"{{{_SHEET_NS}}}row") if entry.get("ht")}

    def x(self, column: int, offset: int) -> int:
        return sum(self.columns.get(index, self.column) for index in range(column)) + offset

    def y(self, row: int, offset: int) -> int:
        return sum(self.rows.get(index, self.row) for index in range(row)) + offset


def _column_emu(chars: float) -> int:
    """A column *chars* characters wide in EMU, as Excel draws it with its default font."""
    return round(int(chars * DIGIT_WIDTH + COLUMN_PADDING) * EMU_PER_UNIT)


def _deck(package: zipfile.ZipFile, anchors: Any, parts: dict[str, tuple[str, str]], grid: _Grid) -> bytes:
    """A one-slide deck holding each anchored shape of a worksheet drawing, placed in its anchor's box."""
    from lxml import etree  # type: ignore[attr-defined]
    from pptx import Presentation
    from pptx.opc.constants import RELATIONSHIP_TYPE

    deck = Presentation()
    deck.core_properties.title, deck.core_properties.comments = _book_texts(package)
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    tree = slide.shapes._spTree  # noqa: SLF001 - shapes move in whole
    right = bottom = 0
    for anchor in anchors:
        box = _anchor_box(anchor, grid)
        shape = next((child for child in anchor if etree.QName(child).localname in
                      ("sp", "pic", "cxnSp", "grpSp", "graphicFrame")), None)
        if box is None or shape is None:
            continue
        moved = _retag(shape, XDR_NS, P_NS)
        for node in moved.iter():
            for key in (f"{{{R_NS}}}embed", f"{{{R_NS}}}id"):
                identifier = node.get(key)
                if identifier is None or identifier not in parts:
                    continue
                kind, target = parts[identifier]
                if kind == _IMAGE_TYPE and target in package.namelist():
                    node.set(key, slide.part.get_or_add_image_part(io.BytesIO(package.read(target)))[1])
                elif kind == _HYPERLINK_TYPE:
                    node.set(key, slide.part.relate_to(target, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
        tree.append(_placed(moved, box))
        right, bottom = max(right, box[0] + box[2]), max(bottom, box[1] + box[3])
    size = deck.part._element.find(f"{{{P_NS}}}sldSz")  # noqa: SLF001 - a sheet may be smaller than any slide
    size.set("cx", str(max(right, 1)))
    size.set("cy", str(max(bottom, 1)))
    buffer = io.BytesIO()
    deck.save(buffer)
    return buffer.getvalue()


def _book_texts(package: zipfile.ZipFile) -> tuple[str, str]:
    """The title and description of a workbook's core properties, empty when it has none."""
    from lxml import etree  # type: ignore[attr-defined]

    if _CORE_PART not in package.namelist():
        return "", ""
    core = etree.fromstring(package.read(_CORE_PART))
    return (core.findtext(f"{{{_DC_NS}}}title") or "", core.findtext(f"{{{_DC_NS}}}description") or "")


def _anchor_box(anchor: Any, grid: _Grid) -> tuple[int, int, int, int] | None:
    """The left, top, width and height in EMU of a worksheet anchor (absolute, one-cell or two-cell)."""
    def cell(node: Any) -> tuple[int, int]:
        values = {child.tag.rsplit("}", 1)[-1]: int(child.text or 0) for child in node}
        return (grid.x(values.get("col", 0), values.get("colOff", 0)),
                grid.y(values.get("row", 0), values.get("rowOff", 0)))

    kind = anchor.tag.rsplit("}", 1)[-1]
    start = anchor.find(f"{{{XDR_NS}}}from")
    size = anchor.find(f"{{{XDR_NS}}}ext")
    if kind == "absoluteAnchor":
        position = anchor.find(f"{{{XDR_NS}}}pos")
        if position is None or size is None:
            return None
        return int(position.get("x", 0)), int(position.get("y", 0)), int(size.get("cx", 0)), int(size.get("cy", 0))
    if start is None:
        return None
    left, top = cell(start)
    if kind == "oneCellAnchor":
        return None if size is None else (left, top, int(size.get("cx", 0)), int(size.get("cy", 0)))
    end = anchor.find(f"{{{XDR_NS}}}to")
    if end is None:
        return None
    right, bottom = cell(end)
    return left, top, right - left, bottom - top


def _placed(shape: Any, box: tuple[int, int, int, int]) -> Any:
    """*shape* inside a group that maps its own box onto the anchor's *box*, as Excel places it by the anchor."""
    from lxml import etree  # type: ignore[attr-defined]

    properties = next((child for child in shape if etree.QName(child).localname in ("spPr", "grpSpPr")), None)
    transform = properties.find(f"{{{A_NS}}}xfrm") if properties is not None else None
    offset = transform.find(f"{{{A_NS}}}off") if transform is not None else None
    extent = transform.find(f"{{{A_NS}}}ext") if transform is not None else None
    if offset is None or extent is None:
        if properties is None:
            return shape
        if transform is None:
            transform = etree.Element(f"{{{A_NS}}}xfrm")
            properties.insert(0, transform)
        for tag, keys, values in (("off", ("x", "y"), box[:2]), ("ext", ("cx", "cy"), box[2:])):
            node = transform.find(f"{{{A_NS}}}{tag}")
            if node is None:
                node = etree.SubElement(transform, f"{{{A_NS}}}{tag}")
            node.set(keys[0], str(values[0]))
            node.set(keys[1], str(values[1]))
        return shape
    own = int(offset.get("x", 0)), int(offset.get("y", 0)), int(extent.get("cx", 0)), int(extent.get("cy", 0))
    if own == box:
        return shape
    group = etree.Element(f"{{{P_NS}}}grpSp", nsmap={"p": P_NS, "a": A_NS})
    names = etree.SubElement(group, f"{{{P_NS}}}nvGrpSpPr")
    etree.SubElement(names, f"{{{P_NS}}}cNvPr", {"id": "0", "name": "Anchor 0"})
    etree.SubElement(names, f"{{{P_NS}}}cNvGrpSpPr")
    etree.SubElement(names, f"{{{P_NS}}}nvPr")
    properties = etree.SubElement(group, f"{{{P_NS}}}grpSpPr")
    frame = etree.SubElement(properties, f"{{{A_NS}}}xfrm")
    for tag, (x, y) in (("off", box[:2]), ("ext", box[2:]), ("chOff", own[:2]), ("chExt", own[2:])):
        keys = ("x", "y") if tag.endswith("Off") or tag == "off" else ("cx", "cy")
        etree.SubElement(frame, f"{{{A_NS}}}{tag}", {keys[0]: str(x), keys[1]: str(y)})
    group.append(shape)
    return group
