"""
draw.io encodings: cell styles, compressed diagrams, clipboard text and the diagram inside an SVG or PNG.
"""

from __future__ import annotations

import base64
import html
import re
import struct
import urllib.parse
import zlib
from xml.etree import ElementTree

from ...._internal._magic import PNG_SIGNATURE
from ..._constants import GZIP_WINDOW
from ._constants import ENCODED_MODEL, MXFILE_RE, PNG_KEYWORD, URI_SAFE

__all__ = [
    "clipboard_text", "compress", "decompress", "diagram_models", "encode_uri", "format_style", "holds_diagram", "parse_style",
    "png_with_diagram", "svg_with_diagram",
]

_RAW_WINDOW = -15
_CONTENT_RE = re.compile(r"""\scontent\s*=\s*(["'])(.*?)\1""", re.DOTALL)


def encode_uri(text: str) -> str:
    """*text* as JavaScript's ``encodeURIComponent`` writes it.

    Examples
    --------
    >>> encode_uri("<a b='1'>")
    "%3Ca%20b%3D'1'%3E"
    """
    return urllib.parse.quote(text, safe=URI_SAFE)


def compress(xml: str) -> str:
    """A diagram as draw.io compresses it: URL-encoded, raw-deflated, then base64.

    Examples
    --------
    >>> decompress(compress("<mxGraphModel/>"))
    '<mxGraphModel/>'
    """
    packer = zlib.compressobj(9, zlib.DEFLATED, _RAW_WINDOW)
    data = packer.compress(encode_uri(xml).encode("ascii")) + packer.flush()
    return base64.b64encode(data).decode("ascii")


def decompress(text: str) -> str:
    """The diagram XML of draw.io's compressed form (:func:`compress` undone)."""
    data = base64.b64decode("".join(text.split()))
    try:
        raw = zlib.decompress(data, _RAW_WINDOW)
    except zlib.error:
        raw = zlib.decompress(data, GZIP_WINDOW if data[:2] == b"\x1f\x8b" else zlib.MAX_WBITS)
    return urllib.parse.unquote(raw.decode("utf-8"))


def parse_style(style: str | None) -> dict[str, str]:
    """A cell style as a dict; a leading bare name (``"ellipse;..."``) is kept under its own name with value ``""``.

    Examples
    --------
    >>> parse_style("ellipse;fillColor=#ff0000;html=1;")
    {'ellipse': '', 'fillColor': '#ff0000', 'html': '1'}
    """
    found: dict[str, str] = {}
    for part in (style or "").split(";"):
        if not part.strip():
            continue
        key, sign, value = part.partition("=")
        found[key.strip()] = value.strip() if sign else ""
    return found


def format_style(style: dict[str, object]) -> str:
    """A style dict as draw.io writes it (``key=value;``, bare names first, numbers without trailing zeros).

    Examples
    --------
    >>> format_style({"ellipse": "", "strokeWidth": 2.0, "fillColor": "none"})
    'ellipse;strokeWidth=2;fillColor=none;'
    """
    parts = []
    for key, value in style.items():
        if value == "":
            parts.append(key)
        else:
            parts.append(f"{key}={_number(value) if isinstance(value, float) else value}")
    return "".join(f"{part};" for part in parts)


def _number(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def svg_with_diagram(svg: str, mxfile: str) -> str:
    """The SVG markup *svg* with the diagram *mxfile* in its root's ``content`` attribute, as in a ``.drawio.svg``.

    Examples
    --------
    >>> svg_with_diagram('<svg width="1"/>', "<mxfile/>")
    '<svg content="&lt;mxfile/&gt;" width="1"/>'
    """
    found = re.search(r"<svg\b", svg)
    if found is None:
        raise ValueError("no <svg> root to hold the diagram")
    attribute = f' content="{html.escape(mxfile, quote=True)}"'
    return svg[:found.end()] + attribute + svg[found.end():]


def png_with_diagram(png: bytes, mxfile: str) -> bytes:
    """The PNG *png* with the diagram in a ``tEXt`` chunk named ``mxfile``, as in a ``.drawio.png``."""
    text = PNG_KEYWORD.encode("latin-1") + b"\x00" + encode_uri(mxfile).encode("ascii")
    chunk = struct.pack(">I", len(text)) + b"tEXt" + text + struct.pack(">I", zlib.crc32(b"tEXt" + text))
    end = png.rfind(b"IEND") - 4
    return png[:end] + chunk + png[end:]


def _png_text(data: bytes) -> str | None:
    """The diagram a PNG keeps in an ``mxfile`` or ``mxGraphModel`` text chunk, or None."""
    offset = len(PNG_SIGNATURE)
    while offset + 8 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, offset)
        body = data[offset + 8:offset + 8 + length]
        offset += 12 + length
        if kind not in (b"tEXt", b"zTXt"):
            continue
        keyword, _, value = body.partition(b"\x00")
        if keyword.decode("latin-1") not in (PNG_KEYWORD, "mxGraphModel"):
            continue
        if kind == b"zTXt":
            value = zlib.decompress(value[1:])
        return urllib.parse.unquote(value.decode("latin-1"))
    return None


def holds_diagram(png: bytes) -> bool:
    """Whether *png* is a PNG carrying a draw.io diagram in its text chunks, as a ``.drawio.png`` does.

    Examples
    --------
    >>> holds_diagram(png_with_diagram(PNG_SIGNATURE + b"\\0\\0\\0\\0IEND\\0\\0\\0\\0", "<mxfile/>"))
    True
    >>> holds_diagram(PNG_SIGNATURE)
    False
    """
    return png.startswith(PNG_SIGNATURE) and _png_text(png) is not None


def _container_xml(data: bytes) -> str:
    """The ``<mxfile>`` or ``<mxGraphModel>`` markup inside a draw.io file, SVG, PNG or clipboard text."""
    if data.startswith(PNG_SIGNATURE):
        found = _png_text(data)
        if found is None:
            raise ValueError("the PNG holds no draw.io diagram")
        return found
    text = data.decode("utf-8-sig").strip().rstrip("\x00")
    if text.startswith("%3C"):
        text = urllib.parse.unquote(text)
    if MXFILE_RE.search(text[:4096]) and not text.lstrip().startswith(("<mxfile", "<mxGraphModel")):
        content = _CONTENT_RE.search(text)
        assert content is not None
        text = html.unescape(content.group(2)).strip()
        if text.startswith("%3C"):
            text = urllib.parse.unquote(text)
    return text


def diagram_models(data: bytes) -> list[tuple[str, ElementTree.Element]]:
    """Each page of a draw.io diagram: its name and its ``<mxGraphModel>``, compressed pages expanded.

    Parameters
    ----------
    data : bytes
        A ``.drawio`` file, a ``.drawio.svg`` or ``.drawio.png``, a bare ``<mxGraphModel>`` or draw.io's
        URL-encoded clipboard text.

    Returns
    -------
    list of (str, Element)
        The pages in order.

    Raises
    ------
    ValueError
        If the data holds no diagram.

    Examples
    --------
    >>> pages = diagram_models(b'<mxfile><diagram name="One"><mxGraphModel><root/></mxGraphModel></diagram></mxfile>')
    >>> [(name, model.tag) for name, model in pages]
    [('One', 'mxGraphModel')]
    """
    root = ElementTree.fromstring(_container_xml(data))
    if root.tag == "mxGraphModel":
        return [("", root)]
    if root.tag != "mxfile":
        raise ValueError(f"not a draw.io diagram (its root is <{root.tag}>)")
    pages = []
    for diagram in root.iter("diagram"):
        model = diagram.find("mxGraphModel")
        if model is None and (diagram.text or "").strip():
            inner = (diagram.text or "").strip()
            model = ElementTree.fromstring(inner if inner.startswith("<") else decompress(inner))
        if model is not None:
            pages.append((diagram.get("name") or "", model))
    if not pages:
        raise ValueError("the draw.io file has no pages")
    return pages


def clipboard_text(model: str) -> str:
    """A bare ``<mxGraphModel>`` as draw.io's clipboard holds it: URL-encoded, starting ``%3CmxGraphModel%3E``.

    Examples
    --------
    >>> clipboard_text("<mxGraphModel><root/></mxGraphModel>")
    '%3CmxGraphModel%3E%3Croot%2F%3E%3C%2FmxGraphModel%3E'
    """
    encoded = encode_uri(model)
    if not encoded.startswith(ENCODED_MODEL):
        raise ValueError("draw.io pastes an <mxGraphModel> without attributes only")
    return encoded

