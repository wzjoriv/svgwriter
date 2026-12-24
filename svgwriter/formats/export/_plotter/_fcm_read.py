"""
Reading Brother ScanNCut FCM files back into documents: each piece's paths on a cut or draw layer.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ...._internal._constants import CUT_LINE_MM
from ._constants import (
    FCM_FILE_PRINT_AND_CUT,
    FCM_MAGICS,
    FCM_TOOL_CUT,
    FCM_TOOL_DRAW,
    FCM_TOOL_OPEN,
    FCM_UNITS_PER_MM,
    MM_PER_USER_UNIT,
)

if TYPE_CHECKING:
    from ....document import Document

__all__ = ["FcmPath", "parse_fcm", "read_fcm"]

Point = tuple[float, float]


@dataclass(frozen=True)
class FcmPath:
    """One path of an FCM file, placed on the mat.

    Attributes
    ----------
    piece : int
        The index of the piece it belongs to.
    tool : int
        Its tool flags (``0x1`` open, ``0x2`` cut, ``0x4`` draw, ...).
    start : (float, float)
        Its start point in 0.01 mm, y down.
    segments : tuple
        Its segments in order: ``(end,)`` for a line, ``(control1, control2, end)`` for a cubic curve.
    """

    piece: int
    tool: int
    start: Point
    segments: tuple[tuple[Point, ...], ...]

    @property
    def closed(self) -> bool:
        """Whether the path is closed (its open flag is clear)."""
        return not self.tool & FCM_TOOL_OPEN


def parse_fcm(data: bytes) -> tuple[tuple[int, int], list[FcmPath]]:
    """The cut area (0.01 mm) and every path of an FCM file, pieces in order.

    Parameters
    ----------
    data : bytes
        The file.

    Returns
    -------
    ((int, int), list of FcmPath)
        The cut area's width and height, and the paths with each piece's transform applied.

    Raises
    ------
    ValueError
        If *data* is not an FCM file or ends early.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._plotter._fcm_read import parse_fcm
    >>> doc = svg.Document(50 * svg.mm, 50 * svg.mm)
    >>> _ = doc.layer("Cut", operation="cut").rect(10, 10, 20, 20)
    >>> size, paths = parse_fcm(doc.export("fcm"))
    >>> size, paths[0].tool, paths[0].start
    ((5000, 5000), 2, (1000.0, 1000.0))
    """
    if data[:4] not in FCM_MAGICS:
        raise ValueError("not an FCM file: it does not start with #FCM or #VCM")
    reader = _Reader(data)
    try:
        return _parse(reader)
    except struct.error as error:
        raise ValueError(f"the FCM file ends early or is damaged ({error})") from None


def read_fcm(data: bytes, *, unit_mm: float = MM_PER_USER_UNIT) -> Document:
    """An FCM file as a document the size of its cut area: cut paths on a ``Cut`` layer
    (``operation="cut"``), draw-only paths on a ``Draw`` layer (``operation="draw"``).

    Parameters
    ----------
    data : bytes
        The file.
    unit_mm : float, optional
        Millimeters per user unit of the document made; the default is a CSS pixel (1/96 in), and
        ``1`` gives a document in millimeters.

    Returns
    -------
    Document
        One stroked path per piece, its subpaths the piece's paths; paths for other tools (emboss, foil,
        rhinestones) on the document itself.

    Raises
    ------
    ValueError
        If *data* is not an FCM file or is damaged.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._plotter._fcm_read import read_fcm
    >>> doc = svg.Document(50 * svg.mm, 50 * svg.mm)
    >>> _ = doc.layer("Cut", operation="cut").rect(10, 10, 20, 20)
    >>> back = read_fcm(doc.export("fcm"), unit_mm=1)
    >>> str(back.width), back.layers["Cut"].operation, back.layers["Cut"][0].bbox
    ('50mm', 'cut', BBox(x=10.0, y=10.0, width=20.0, height=20.0))
    """
    from ....document import Document
    from ....model.elements import Path
    from ....model.elements.structure import Layer
    from ....model.units.lengths import Length

    if unit_mm <= 0:
        raise ValueError(f"unit_mm must be positive, not {unit_mm!r}")
    (width, height), paths = parse_fcm(data)
    scale = 1 / (FCM_UNITS_PER_MM * unit_mm)
    size = (width * scale, height * scale)
    doc = Document(*(Length(side, "mm") for side in size)) if unit_mm == 1 else Document(*size)
    layers: dict[str, Layer] = {}
    pieces: dict[tuple[int, str | None], Path] = {}
    for path in paths:
        operation = "cut" if path.tool & FCM_TOOL_CUT else "draw" if path.tool & FCM_TOOL_DRAW else None
        key = (path.piece, operation)
        if key not in pieces:
            holder = doc.root if operation is None else layers.get(operation) or layers.setdefault(
                operation, doc.add(Layer(label=operation.title(), operation=operation)))  # type: ignore[arg-type]
            pieces[key] = holder.add(Path(fill="none", stroke="black", stroke_width=CUT_LINE_MM / unit_mm))
        _draw(pieces[key], path, scale)
    return doc


def _draw(target: object, path: FcmPath, scale: float) -> None:
    """Add *path* to the ``Path`` *target*, its 0.01 mm units times *scale*."""
    target.move_to(path.start[0] * scale, path.start[1] * scale)  # type: ignore[attr-defined]
    for segment in path.segments:
        points = [(x * scale, y * scale) for x, y in segment]
        if len(points) == 1:
            target.line_to(*points[0])  # type: ignore[attr-defined]
        else:
            target.curve_to(*points[0], *points[1], *points[2])  # type: ignore[attr-defined]
    if path.closed:
        target.close()  # type: ignore[attr-defined]


def _parse(reader: _Reader) -> tuple[tuple[int, int], list[FcmPath]]:
    reader.skip(8)
    reader.u32()
    header_end = reader.u32() + reader.at
    reader.at = header_end
    file_type, _mat = reader.u32(), reader.u32()
    size = (reader.u32(), reader.u32())
    reader.u32()
    if file_type == FCM_FILE_PRINT_AND_CUT:
        reader.u32()
        reader.skip(8 * reader.u32())
    count = reader.u32()
    offsets = [reader.u32() for _ in range(count)]
    reader.u32()
    reader.skip(2 * reader.u32())
    base = reader.at
    paths: list[FcmPath] = []
    for index, offset in enumerate(offsets):
        reader.at = base + offset
        paths += _piece(reader, index)
    return size, paths


def _piece(reader: _Reader, index: int) -> list[FcmPath]:
    reader.skip(16)
    transform = struct.unpack("<6f", reader.take(24)) if reader.u32() else (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    reader.skip(12)
    reader.skip(reader.u32())
    found = []
    for _ in range(reader.u32()):
        end = reader.u32() + reader.at
        found.append(_path(reader, index, transform))
        reader.at = end
    return found


def _path(reader: _Reader, index: int, transform: tuple[float, ...]) -> FcmPath:
    tool = int.from_bytes(reader.take(reader.u32()), "little")
    runs, _stones, _diameter = reader.u32(), reader.u32(), reader.u32()
    a, b, c, d, e, f = transform

    def placed(point: tuple[int, int]) -> Point:
        x, y = point
        return (a * x + c * y + e, b * x + d * y + f)

    start: Point = (0.0, 0.0)
    segments: list[tuple[Point, ...]] = []
    if runs:
        start = placed(reader.point())
        for _ in range(runs):
            kind, count = reader.u32(), reader.u32()
            size = 1 if kind == 0 else 3
            for _ in range(count):
                segments.append(tuple(placed(reader.point()) for _ in range(size)))
    return FcmPath(index, tool, start, tuple(segments))


class _Reader:
    """Little-endian reads from a byte string, past the magic and version."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.at = 0

    def take(self, count: int) -> bytes:
        if self.at + count > len(self.data):
            raise struct.error(f"needs {count} bytes at offset {self.at}")
        chunk = self.data[self.at:self.at + count]
        self.at += count
        return chunk

    def skip(self, count: int) -> None:
        self.take(count)

    def u32(self) -> int:
        return int(struct.unpack("<I", self.take(4))[0])

    def point(self) -> tuple[int, int]:
        x, y = struct.unpack("<ii", self.take(8))
        return (x, y)

