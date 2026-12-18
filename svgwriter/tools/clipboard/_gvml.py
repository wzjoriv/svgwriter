"""
Office drawing data for the clipboard (Windows ``Art::GVML ClipFormat``): editable shapes for PowerPoint and Word.

The format is a small Open Packaging zip, the same one Office itself puts on the clipboard::

    [Content_Types].xml
    _rels/.rels                                  -> clipboard/drawings/drawing1.xml (a drawing relationship)
    clipboard/drawings/drawing1.xml              <a:graphic> holding one <lc:lockedCanvas> group of shapes
    clipboard/drawings/_rels/drawing1.xml.rels   -> the theme, and the pictures the shapes show
    clipboard/theme/theme1.xml
    clipboard/media/...

The shapes come from the PowerPoint writer: the slide it writes is moved into the canvas, with the
PresentationML wrappers swapped for their DrawingML twins (``p:sp`` becomes ``a:sp``, a shape's ``p:txBody``
becomes ``a:txSp/a:txBody``), so whatever PowerPoint export can express pastes as the same shapes.
"""

from __future__ import annotations

import io
import posixpath
import re
import zipfile
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ...document import Document

__all__ = ["gvml"]

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
LC = "http://schemas.openxmlformats.org/drawingml/2006/lockedCanvas"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
DRAWING_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing"
THEME_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme"
DRAWING = "clipboard/drawings/drawing1.xml"
THEME = "clipboard/theme/theme1.xml"
HEADER = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
SHAPES = ("sp", "grpSp", "pic", "cxnSp", "graphicFrame")
"""The slide's drawing children (``p:spTree`` also holds its own group properties, which are left behind)."""


def gvml(document: Document) -> bytes:
    """The document as Office clipboard drawing data: a zip whose canvas holds the PowerPoint export's shapes.

    Parameters
    ----------
    document : Document
        The drawing.

    Returns
    -------
    bytes
        The ``Art::GVML ClipFormat`` package.

    Raises
    ------
    OfficeExtraError
        Without python-pptx (``pip install "pysvgwriter[office]"``).

    Examples
    --------
    >>> import io, zipfile
    >>> import svgwriter as svg
    >>> from svgwriter.tools.clipboard._gvml import gvml
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(0, 0, 40, 20, fill="gold")
    >>> package = zipfile.ZipFile(io.BytesIO(gvml(doc)))
    >>> "clipboard/drawings/drawing1.xml" in package.namelist()
    True
    >>> b"<a:sp>" in package.read("clipboard/drawings/drawing1.xml")
    True
    """
    from lxml import etree  # type: ignore[attr-defined]

    deck = zipfile.ZipFile(io.BytesIO(document.export("pptx")))  # type: ignore[arg-type]
    width, height = _slide_size(deck.read("ppt/presentation.xml"))
    slide = etree.fromstring(deck.read("ppt/slides/slide1.xml"))
    tree = slide.find(f"{{{P}}}cSld/{{{P}}}spTree")
    shapes = [child for child in tree if etree.QName(child).localname in SHAPES] if tree is not None else []

    graphic = etree.Element(f"{{{A}}}graphic", nsmap={"a": A})
    data = etree.SubElement(graphic, f"{{{A}}}graphicData", uri=LC)
    canvas = etree.SubElement(data, f"{{{LC}}}lockedCanvas", nsmap={"lc": LC})
    group = etree.SubElement(canvas, f"{{{A}}}nvGrpSpPr")
    etree.SubElement(group, f"{{{A}}}cNvPr", id="0", name="")
    etree.SubElement(group, f"{{{A}}}cNvGrpSpPr")
    frame = etree.SubElement(etree.SubElement(canvas, f"{{{A}}}grpSpPr"), f"{{{A}}}xfrm")
    for tag, x, y in (("off", "x", "y"), ("ext", "cx", "cy"), ("chOff", "x", "y"), ("chExt", "cx", "cy")):
        start = tag in ("off", "chOff")
        etree.SubElement(frame, f"{{{A}}}{tag}", {x: "0" if start else str(width), y: "0" if start else str(height)})
    for shape in shapes:
        canvas.append(_drawingml(shape))

    links, parts = _links(deck, canvas)
    rels = [f'<Relationship Id="{rid}" Type="{kind}" Target="{target}"{mode}/>' for rid, kind, target, mode in links]
    rels.append(f'<Relationship Id="rIdTheme" Type="{THEME_REL}" Target="../theme/theme1.xml"/>')
    types = _content_types(deck.read("[Content_Types].xml"), parts)

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", types)
        package.writestr("_rels/.rels", f'{HEADER}<Relationships xmlns="{RELS}"><Relationship Id="rId1" '
                                        f'Type="{DRAWING_REL}" Target="{DRAWING}"/></Relationships>')
        package.writestr(DRAWING, HEADER.encode() + etree.tostring(graphic, encoding="UTF-8"))
        package.writestr("clipboard/drawings/_rels/drawing1.xml.rels",
                         f'{HEADER}<Relationships xmlns="{RELS}">{"".join(rels)}</Relationships>')
        package.writestr(THEME, deck.read("ppt/theme/theme1.xml"))
        for name, payload in parts.items():
            package.writestr(name, payload)
    return out.getvalue()


def _slide_size(presentation: bytes) -> tuple[int, int]:
    found = re.search(rb'<p:sldSz[^>]*\bcx="(\d+)"[^>]*\bcy="(\d+)"', presentation)
    return (int(found.group(1)), int(found.group(2))) if found else (0, 0)


def _drawingml(shape: Any) -> Any:
    """*shape* (and everything in it) with PresentationML wrappers turned into DrawingML ones."""
    from lxml import etree  # type: ignore[attr-defined]

    for element in list(shape.iter(f"{{{P}}}*")):
        name = etree.QName(element).localname
        if name == "nvPr":
            element.getparent().remove(element)
        elif name == "txBody":
            holder = etree.Element(f"{{{A}}}txSp")
            element.addprevious(holder)
            holder.append(element)
            element.tag = f"{{{A}}}txBody"
            etree.SubElement(holder, f"{{{A}}}useSpRect")
        else:
            element.tag = f"{{{A}}}{name}"
    etree.cleanup_namespaces(shape)
    return shape


def _links(deck: zipfile.ZipFile, canvas: Any) -> tuple[list[tuple[str, str, str, str]], dict[str, bytes]]:
    """The slide relationships the shapes use (pictures, links), and the media parts they need copied."""
    from lxml import etree  # type: ignore[attr-defined]

    used = {value for element in canvas.iter() for key, value in element.attrib.items() if key.startswith(f"{{{R}}}")}
    try:
        slide_rels = etree.fromstring(deck.read("ppt/slides/_rels/slide1.xml.rels"))
    except KeyError:
        return [], {}
    links: list[tuple[str, str, str, str]] = []
    parts: dict[str, bytes] = {}
    for rel in slide_rels:
        rid, kind, target = rel.get("Id"), rel.get("Type"), rel.get("Target")
        if rid not in used:
            continue
        if rel.get("TargetMode") == "External":
            links.append((rid, kind, target, ' TargetMode="External"'))
            continue
        source = posixpath.normpath(posixpath.join("ppt/slides", target))
        name = f"clipboard/media/{posixpath.basename(source)}"
        parts[name] = deck.read(source)
        links.append((rid, kind, f"../media/{posixpath.basename(source)}", ""))
    return links, parts


def _content_types(deck_types: bytes, parts: dict[str, bytes]) -> str:
    """``[Content_Types].xml``: the deck's defaults for the media extensions used, and the two XML parts."""
    defaults = dict(re.findall(rb'<Default Extension="([^"]+)" ContentType="([^"]+)"', deck_types))
    extensions = {"rels", "xml"} | {posixpath.splitext(name)[1][1:].lower() for name in parts}
    entries = [f'<Default Extension="{ext}" ContentType="{defaults[ext.encode()].decode()}"/>'
               for ext in sorted(extensions) if ext.encode() in defaults]
    entries += [f'<Override PartName="/{DRAWING}" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>',
                f'<Override PartName="/{THEME}" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>']
    return f'{HEADER}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{"".join(entries)}</Types>'
