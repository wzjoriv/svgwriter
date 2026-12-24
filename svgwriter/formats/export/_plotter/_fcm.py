"""
Brother ScanNCut FCM cut files: the cut and draw lines of a document as the machine's pieces and paths.

The layout follows the format notes of the vectorcraft-scanncut project (FCM-FORMAT.md, MIT), checked
against the reader of the fcmlib library (MPL-2.0); no code of either is used.
"""

from __future__ import annotations

import math
import struct
from typing import TYPE_CHECKING, Literal

from ...._internal._constants import MM_PER_INCH, PX_PER_INCH
from ._constants import (
    FCM_BLOCK,
    FCM_CLOSED_SLOT,
    FCM_CONTENT_ID,
    FCM_CURVE_STEPS,
    FCM_FILE_CUT,
    FCM_GENERATOR,
    FCM_LABEL_SIZE,
    FCM_MAGIC,
    FCM_MATS,
    FCM_NAME_SIZE,
    FCM_RESTRICTIONS,
    FCM_SEAM_ALLOWANCE,
    FCM_TEXT,
    FCM_THUMB_ORIGIN,
    FCM_THUMB_PPM,
    FCM_THUMB_SIZE,
    FCM_THUMB_UNITS,
    FCM_TOOL_CUT,
    FCM_TOOL_DRAW,
    FCM_TOOL_OPEN,
    FCM_UNITS_PER_MM,
    FCM_VERSION,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ....document import Document

__all__ = ["Mat", "Segment", "Subpath", "encode", "to_fcm"]

Mat = Literal["12x12", "12x24"]
Point = tuple[float, float]
Segment = tuple[Point, ...]
"""One segment: ``(end,)`` for a line, ``(control1, control2, end)`` for a cubic curve."""
Subpath = tuple[Point, list[Segment], bool]
"""A start point, its segments and whether it is closed, in 0.01 mm with y down."""


def to_fcm(document: Document, *, mat: Mat | None = None) -> bytes:
    """The cut and draw lines of *document* as a Brother ScanNCut FCM file.

    Parameters
    ----------
    document : Document
        The drawing. Lines on layers with ``operation="cut"`` are cut and those with ``operation="draw"``
        drawn with a pen; without a cut layer every outline is written for the machine to cut or draw, as
        chosen on it. Every element becomes a piece the machine moves as a unit, its subpaths its paths.
    mat : {"12x12", "12x24"}, optional
        The mat the file is laid out for. Defaults to None: the 12 x 12 in mat when the page fits it, else
        the 12 x 24 in one.

    Returns
    -------
    bytes
        The FCM file: the page's top-left corner is the mat's, in 0.01 mm.

    Raises
    ------
    ValueError
        If the page is larger than the mat (or than the largest mat).

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100 * svg.mm, 100 * svg.mm)
    >>> _ = doc.layer("Cut", operation="cut").circle(50, 50, 30)
    >>> data = to_fcm(doc)
    >>> data[:8], int.from_bytes(data[-4:], "little")    # the last point of the circle: back at its start
    (b'#FCM0100', 0)
    """
    from ...._internal._flat._flatten import flatten
    from .._cutter import lines_only, machine_lines

    scene = flatten(lines_only(document))
    lines = machine_lines(scene)
    per_px = FCM_UNITS_PER_MM * MM_PER_INCH / PX_PER_INCH
    size = (round(scene.width * per_px), round(scene.height * per_px))
    mat_id = _mat(size, mat)
    either = FCM_TOOL_CUT | FCM_TOOL_DRAW
    pieces = [(_subpaths(item.data, per_px), FCM_TOOL_CUT if lines.marked else either) for item in lines.cuts]
    pieces += [(_subpaths(item.data, per_px), FCM_TOOL_DRAW) for item in lines.draws]
    pieces = [(subpaths, tool) for subpaths, tool in pieces if subpaths]
    return encode(pieces, size, mat_id)


def encode(pieces: list[tuple[list[Subpath], int]], size: tuple[int, int], mat_id: int = 0) -> bytes:
    """An FCM file of *pieces*, each its subpaths (0.01 mm, y down) and tool flags, on a cut area of *size*.

    Parameters
    ----------
    pieces : list of (list of Subpath, int)
        The pieces in order, each with its tool: ``0x2`` cut, ``0x4`` draw, ``0x6`` either. Open subpaths
        add the open flag themselves.
    size : (int, int)
        The cut area's width and height in 0.01 mm.
    mat_id : int, optional
        ``0`` for the 12 x 12 in mat, ``1`` for the 12 x 24 in one. Defaults to 0.

    Returns
    -------
    bytes
        The file.

    Examples
    --------
    >>> square = ((0.0, 0.0), [((1000.0, 0.0),), ((1000.0, 1000.0),), ((0.0, 1000.0),), ((0.0, 0.0),)], True)
    >>> data = encode([([square], 0x2)], (2000, 2000))
    >>> from svgwriter.formats.export._plotter._fcm_read import parse_fcm
    >>> size, paths = parse_fcm(data)
    >>> size, paths[0].tool, paths[0].segments[1]
    ((2000, 2000), 2, ((1000.0, 1000.0),))
    """
    thumbnail = _thumbnail([subpaths for subpaths, _ in pieces])
    header = bytes(FCM_NAME_SIZE) + b"".join(_text(value) for value in FCM_TEXT) + bytes(FCM_BLOCK)
    header += _u32(len(thumbnail)) + thumbnail + FCM_GENERATOR[0] + _u32(FCM_GENERATOR[1])
    out = bytearray(FCM_MAGIC + FCM_VERSION + _u32(FCM_CONTENT_ID) + _u32(len(header)) + header)
    out += _u32(FCM_FILE_CUT) + _u32(mat_id) + _u32(size[0]) + _u32(size[1]) + _u32(FCM_SEAM_ALLOWANCE)
    encoded = [_piece(subpaths, tool) for subpaths, tool in pieces]
    out += _u32(len(encoded))
    offset = 0
    for data in encoded:
        out += _u32(offset)
        offset += len(data)
    out += _u32(offset) + _u32(len(encoded)) + b"".join(struct.pack("<H", index) for index in range(len(encoded)))
    for data in encoded:
        out += data
    return bytes(out)


def _mat(size: tuple[int, int], mat: Mat | None) -> int:
    """The id of *mat*, or of the smallest mat that holds *size*; raise when it does not fit."""
    names = list(FCM_MATS)
    chosen = [mat] if mat is not None else names
    for name in chosen:
        width, height = FCM_MATS[name]
        if size[0] <= width and size[1] <= height:
            return names.index(name)
    largest = FCM_MATS[chosen[-1]]
    raise ValueError(f"the page ({size[0] / FCM_UNITS_PER_MM:g} x {size[1] / FCM_UNITS_PER_MM:g} mm) is larger than "
                     f"the {chosen[-1]} in mat's cut area ({largest[0] / FCM_UNITS_PER_MM:g} x "
                     f"{largest[1] / FCM_UNITS_PER_MM:g} mm)")


def _subpaths(data: object, scale: float) -> list[Subpath]:
    """*data* (page coordinates) as subpaths of lines and cubic curves in 0.01 mm, closed ones ending on their start."""
    from ...._internal._flat._flatten import to_cubic

    found: list[Subpath] = []
    start: Point | None = None
    segments: list[Segment] = []
    for op, values in to_cubic(data):  # type: ignore[arg-type]
        points = tuple((values[i] * scale, values[i + 1] * scale) for i in range(0, len(values), 2))
        if op == "M":
            if start is not None and segments:
                found.append((start, segments, False))
            start, segments = points[0], []
        elif op in ("L", "C") and start is not None:
            segments.append(points)
        elif op == "Z" and start is not None:
            if segments:
                if _rounded(segments[-1][-1]) != _rounded(start):
                    segments.append((start,))
                found.append((start, segments, True))
            segments = []
    if start is not None and segments:
        found.append((start, segments, _rounded(segments[-1][-1]) == _rounded(start)))
    return found


def _piece(subpaths: list[Subpath], tool: int) -> bytes:
    """One piece: its true bounding box, a transform to that box's center, and its paths around the center."""
    xs: list[float] = []
    ys: list[float] = []
    for point in _extent(subpaths):
        xs.append(point[0])
        ys.append(point[1])
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    cx, cy = (left + right) / 2, (top + bottom) / 2
    out = bytearray(8) + _u32(math.ceil(right - left)) + _u32(math.ceil(bottom - top))
    out += _u32(1) + struct.pack("<6f", 1, 0, 0, 1, cx, cy)
    out += _u32(0) + _u32(0) + _u32(FCM_RESTRICTIONS) + _u32(FCM_LABEL_SIZE) + bytes(FCM_LABEL_SIZE)
    out += _u32(len(subpaths))
    for start, segments, closed in subpaths:
        path = _path(start, segments, closed, tool, (cx, cy))
        out += _u32(len(path)) + path
    return bytes(out)


def _path(start: Point, segments: list[Segment], closed: bool, tool: int, center: Point) -> bytes:
    """One path: its tool, then maximal runs of lines and of cubic curves, points relative to *center*."""
    runs: list[list[Segment]] = []
    for segment in segments:
        if runs and len(runs[-1][0]) == len(segment):
            runs[-1].append(segment)
        else:
            runs.append([segment])
    out = bytearray(_u32(4) + _u32(tool | (0 if closed else FCM_TOOL_OPEN)) + _u32(len(runs)) + _u32(0))
    out += _u32(FCM_CLOSED_SLOT if closed else 0) + _point(start, center)
    for run in runs:
        out += _u32(0 if len(run[0]) == 1 else 1) + _u32(len(run))
        for segment in run:
            for point in segment:
                out += _point(point, center)
    return bytes(out)


def _extent(subpaths: list[Subpath]) -> list[Point]:
    """The points the true bounding box passes through: every end point and the extremes of every curve."""
    found: list[Point] = []
    for start, segments, _ in subpaths:
        current = start
        found.append(current)
        for segment in segments:
            if len(segment) == 3:  # noqa: PLR2004
                found += _extremes(current, *segment)
            current = segment[-1]
            found.append(current)
    return found


def _extremes(p0: Point, p1: Point, p2: Point, p3: Point) -> list[Point]:
    """The points of a cubic curve where x or y turns."""
    found = []
    for axis in (0, 1):
        a = -p0[axis] + 3 * p1[axis] - 3 * p2[axis] + p3[axis]
        b = 2 * (p0[axis] - 2 * p1[axis] + p2[axis])
        c = p1[axis] - p0[axis]
        if abs(a) < 1e-12:  # noqa: PLR2004
            roots = [-c / b] if abs(b) > 1e-12 else []  # noqa: PLR2004
        else:
            disc = b * b - 4 * a * c
            roots = [(-b + sign * math.sqrt(disc)) / (2 * a) for sign in (1, -1)] if disc >= 0 else []
        found += [_cubic_at((p0, p1, p2, p3), t) for t in roots if 0 < t < 1]
    return found


def _cubic_at(points: Sequence[Point], t: float) -> Point:
    p0, p1, p2, p3 = points
    m = 1 - t
    x = m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0]
    y = m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1]
    return (x, y)


def _thumbnail(pieces: list[list[Subpath]]) -> bytes:
    """The 1-bit BMP the machine lists the file with: the whole mat, about 3.57 mm a pixel, lines in black."""
    side = FCM_THUMB_SIZE
    stride = (side + 31) // 32 * 4
    used = (side + 7) // 8
    rows = [bytearray(b"\xff" * used + bytes(stride - used)) for _ in range(side)]

    def plot(x: int, y: int) -> None:
        if 0 <= x < side and 0 <= y < side:
            rows[y][x >> 3] &= ~(0x80 >> (x & 7))

    def pixel(point: Point) -> tuple[int, int]:
        return (round(point[0] / FCM_THUMB_UNITS + FCM_THUMB_ORIGIN[0]),
                round(point[1] / FCM_THUMB_UNITS + FCM_THUMB_ORIGIN[1]))

    for subpaths in pieces:
        for start, segments, _ in subpaths:
            current = start
            for segment in segments:
                steps = [segment[0]] if len(segment) == 1 else [
                    _cubic_at((current, *segment), k / FCM_CURVE_STEPS) for k in range(1, FCM_CURVE_STEPS + 1)]
                for point in steps:
                    _line(pixel(current), pixel(point), plot)
                    current = point
    body = b"".join(bytes(row) for row in reversed(rows))
    head = struct.pack("<2sIHHI", b"BM", 62 + len(body), 0, 0, 62)
    info = struct.pack("<IiiHHIIiiII", 40, side, side, 1, 1, 0, 0, FCM_THUMB_PPM, FCM_THUMB_PPM, 2, 2)
    return head + info + b"\x00\x00\x00\xff\xff\xff\xff\xff" + body


def _line(a: tuple[int, int], b: tuple[int, int], plot: object) -> None:
    """Bresenham's line from *a* to *b*, both ends included."""
    (x0, y0), (x1, y1) = a, b
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    error = dx + dy
    while True:
        plot(x0, y0)  # type: ignore[operator]
        if (x0, y0) == (x1, y1):
            return
        twice = 2 * error
        if twice >= dy:
            error += dy
            x0 += sx
        if twice <= dx:
            error += dx
            y0 += sy


def _rounded(point: Point) -> tuple[int, int]:
    return (round(point[0]), round(point[1]))


def _point(point: Point, center: Point) -> bytes:
    return struct.pack("<ii", round(point[0] - center[0]), round(point[1] - center[1]))


def _text(value: str) -> bytes:
    units = value.encode("utf-16-le")
    return bytes([len(units) // 2]) + units


def _u32(value: int) -> bytes:
    return struct.pack("<I", value)
