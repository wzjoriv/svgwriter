"""
CNC, plotter and cutter formats: DXF, HPGL, G-code and Brother ScanNCut FCM, out and in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._constants import (
    DXF_COMMENT_CODE,
    GCODE_MODES,
    GCODE_RE,
    HPGL_RE,
    PRIORITY_BINARY,
    PRIORITY_DIAGRAM,
    PRIORITY_MARKUP,
)
from ..._format import Format
from ..._sniff import code_lines, text_head
from .._constants import (
    CNC_MODULE,
    CNC_READ_MODULE,
    DXF_READ_MODULE,
    DXF_WRITE_MODULE,
    FCM_MODULE,
    FCM_READ_MODULE,
)
from ._constants import FCM_MAGICS, FCM_MATS

if TYPE_CHECKING:
    from ....document import Document


def dxf(document: Document, **options: Any) -> str:
    """AutoCAD DXF R12 polylines in mm (``tolerance``, ``unit_mm``).

    Parameters
    ----------
    document : Document
        The document to convert.
    **options
        ``tolerance`` and ``unit_mm``, as for :func:`~svgwriter.formats.export._plotter._dxf_write.to_dxf`.

    Returns
    -------
    str
        DXF text.

    See Also
    --------
    read_dxf : Read DXF back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> "POLYLINE" in doc.export("dxf")
    True
    """
    from ._dxf_write import to_dxf

    return to_dxf(document, **options)


def hpgl(document: Document, **options: Any) -> str:
    """HPGL for pen plotters and vinyl cutters, one pen per color (``tolerance``, ``unit_mm``).

    Parameters
    ----------
    document : Document
        The document to convert.
    **options
        ``tolerance`` and ``unit_mm``, as for :func:`~svgwriter.formats.export._plotter._cnc.to_hpgl`.

    Returns
    -------
    str
        HPGL text.

    See Also
    --------
    read_hpgl : Read HPGL back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> doc.export("hpgl").startswith("IN;")
    True
    """
    from ._cnc import to_hpgl

    return to_hpgl(document, **options)


def gcode(document: Document, **options: Any) -> str:
    """G-code toolpaths for CNC mills and lasers (``feed``, ``mode``, ``cut_z``, ``tolerance``, ...).

    Parameters
    ----------
    document : Document
        The document to convert.
    **options
        Keyword options of :func:`~svgwriter.formats.export._plotter._cnc.to_gcode`.

    Returns
    -------
    str
        G-code text.

    See Also
    --------
    read_gcode : Read G-code back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> doc.export("gcode", mode="laser").startswith("G21")
    True
    """
    from ._cnc import to_gcode

    return to_gcode(document, **options)


def read_dxf(data: bytes, **options: Any) -> Document:
    """DXF drawings: lines, arcs, polylines, splines, fills, text and blocks, on their layers.

    Parameters
    ----------
    data : bytes
        The DXF text, UTF-8 encoded.
    **options
        ``unit_mm``, as for :func:`~svgwriter.formats.export._plotter._dxf_read.read_dxf`.

    Returns
    -------
    Document
        A document with a path or text per entity.

    See Also
    --------
    dxf : Write DXF.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> data = doc.export("dxf").encode()
    >>> len(svg.formats.reader(".dxf").read(data)) > 0
    True
    """
    from ._dxf_read import read_dxf as read

    return read(data.decode("utf-8", "replace"), **options)


def read_hpgl(data: bytes, **options: Any) -> Document:
    """HPGL pen moves as stroked paths, colored by pen.

    Parameters
    ----------
    data : bytes
        The HPGL text, ASCII encoded.
    **options
        ``unit_mm``, as for :func:`~svgwriter.formats.export._plotter._cnc_read.read_hpgl`.

    Returns
    -------
    Document
        A document with one stroked path per pen-down run.

    See Also
    --------
    hpgl : Write HPGL.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> data = doc.export("hpgl").encode()
    >>> len(svg.formats.reader(".hpgl").read(data)) > 0
    True
    """
    from ._cnc_read import read_hpgl as read

    return read(data.decode("ascii", "replace"), **options)


def read_gcode(data: bytes, **options: Any) -> Document:
    """G-code cutting moves as stroked paths.

    Parameters
    ----------
    data : bytes
        The G-code text, ASCII encoded.
    **options
        ``unit_mm``, as for :func:`~svgwriter.formats.export._plotter._cnc_read.read_gcode`.

    Returns
    -------
    Document
        A document with one stroked path per cutting run.

    See Also
    --------
    gcode : Write G-code.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> data = doc.export("gcode").encode()
    >>> len(svg.formats.reader(".gcode").read(data)) > 0
    True
    """
    from ._cnc_read import read_gcode as read

    return read(data.decode("ascii", "replace"), **options)


def fcm(document: Document, **options: Any) -> bytes:
    """Brother ScanNCut FCM cut file: the cut and draw lines, each element a piece (``mat``).

    Parameters
    ----------
    document : Document
        The drawing; lines on ``svg.Layer(operation="cut")`` layers are cut and on ``operation="draw"``
        ones drawn, every outline when there is no cut layer.
    **options
        ``mat``, as for :func:`~svgwriter.formats.export._plotter._fcm.to_fcm`.

    Returns
    -------
    bytes
        The FCM file.

    See Also
    --------
    read_fcm : Read FCM back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100 * svg.mm, 100 * svg.mm)
    >>> _ = doc.layer("Cut", operation="cut").circle(50, 50, 30)
    >>> doc.export("fcm")[:8]
    b'#FCM0100'
    """
    from ._fcm import to_fcm

    return to_fcm(document, **options)


def read_fcm(data: bytes, **options: Any) -> Document:
    """FCM pieces as stroked paths on ``Cut`` and ``Draw`` layers.

    Parameters
    ----------
    data : bytes
        The FCM file.
    **options
        ``unit_mm``: millimeters per user unit (a CSS pixel by default, ``1`` for millimeters).

    Returns
    -------
    Document
        A document the size of the file's cut area.

    See Also
    --------
    fcm : Write FCM.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100 * svg.mm, 100 * svg.mm)
    >>> _ = doc.layer("Cut", operation="cut").circle(50, 50, 30)
    >>> back = svg.formats.reader(".fcm").read(doc.export("fcm"), unit_mm=1)
    >>> back.layers["Cut"].operation, round(back.layers["Cut"][0].bbox.width, 2)
    ('cut', 60.0)
    """
    from ._fcm_read import read_fcm as read

    return read(data, **options)


class DxfFormat(Format, name="dxf", mime="image/vnd.dxf", mimes=("application/dxf",), extensions=(".dxf",), binary=False, priority=PRIORITY_MARKUP,
                write_options=(f"{DXF_WRITE_MODULE}:to_dxf",), read_options=(f"{DXF_READ_MODULE}:read_dxf",)):
    def write(self, document: Document, **options: Any) -> str:
        """AutoCAD DXF R12 polylines in mm (``tolerance``, ``unit_mm``)."""
        return dxf(document, **options)

    def read(self, data: bytes, **options: Any) -> Document:
        """DXF drawings: lines, arcs, polylines, splines, fills, text and blocks, on their layers."""
        return read_dxf(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """Group code ``0`` then ``SECTION``, after any ``999`` comments."""
        text = text_head(data)
        if text is None:
            return False
        lines = [line.strip() for line in text.splitlines()]
        while len(lines) >= 2 and lines[0] == DXF_COMMENT_CODE:
            lines = lines[2:]
        return lines[:2] == ["0", "SECTION"]


class HpglFormat(Format, name="hpgl", mime="application/vnd.hp-hpgl", extensions=(".hpgl", ".plt"), binary=False, priority=PRIORITY_DIAGRAM,
                 write_options=(f"{CNC_MODULE}:to_hpgl",), read_options=(f"{CNC_READ_MODULE}:read_hpgl",)):
    def write(self, document: Document, **options: Any) -> str:
        """HPGL for pen plotters and vinyl cutters, one pen per color (``tolerance``, ``unit_mm``)."""
        return hpgl(document, **options)

    def read(self, data: bytes, **options: Any) -> Document:
        """HPGL pen moves as stroked paths, colored by pen."""
        return read_hpgl(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """An ``IN;`` (or ``DF;``) start, or three two-letter commands in a row."""
        text = text_head(data)
        return text is not None and HPGL_RE.match(text.lstrip()) is not None


class GcodeFormat(Format, name="gcode", mime="text/x-gcode", extensions=(".gcode", ".nc", ".ngc"), binary=False,
                  priority=PRIORITY_DIAGRAM, write_options=(f"{CNC_MODULE}:to_gcode",),
                  read_options=(f"{CNC_READ_MODULE}:read_gcode",), limits={"mode": GCODE_MODES}):
    def write(self, document: Document, **options: Any) -> str:
        """G-code toolpaths for CNC mills and lasers (``feed``, ``mode``, ``cut_z``, ``tolerance``, ...)."""
        return gcode(document, **options)

    def read(self, data: bytes, **options: Any) -> Document:
        """G-code cutting moves as stroked paths."""
        return read_gcode(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """A ``G`` or ``M`` word (``G21``, ``N10 G0``) opening the first line that is not a comment."""
        text = text_head(data)
        lines = code_lines(text, ("(", ";", "%")) if text is not None else []
        return bool(lines) and GCODE_RE.match(lines[0]) is not None


class FcmFormat(Format, name="fcm", mime="application/x-fcm", extensions=(".fcm",), priority=PRIORITY_BINARY,
                write_options=(f"{FCM_MODULE}:to_fcm",), read_options=(f"{FCM_READ_MODULE}:read_fcm",),
                limits={"mat": tuple(FCM_MATS)}):
    def write(self, document: Document, **options: Any) -> bytes:
        """Brother ScanNCut FCM cut file: the cut and draw lines, each element a piece (``mat``)."""
        return fcm(document, **options)

    def read(self, data: bytes, **options: Any) -> Document:
        """FCM pieces as stroked paths on ``Cut`` and ``Draw`` layers (``unit_mm``)."""
        return read_fcm(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """``#FCM`` (cut file) or ``#VCM`` (print and cut) at the start."""
        return data[:4] in FCM_MAGICS
