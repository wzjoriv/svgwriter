"""
What image files say about themselves beyond their pixels: resolution, title and description, read and written.

PNG keeps all three (``pHYs``, ``tEXt``/``iTXt``), JPEG its resolution (the JFIF header, else EXIF) and BMP its
resolution; TIFF has its own fields (``_tiff``), and other formats state none.
"""

from __future__ import annotations

import struct
import zlib
from typing import NamedTuple

from .._color._icc_constants import (
    JPEG_APP0,
    JPEG_MARKER,
    JPEG_SEGMENT_LENGTH,
    JPEG_SOI,
    JPEG_START_OF_SCAN,
    PNG_CHUNK_OVERHEAD,
)
from .._magic import BMP_MAGIC, PNG_SIGNATURE
from ._codec_constants import (
    BMP_RESOLUTION_OFFSET,
    EXIF_PREFIX,
    EXIF_TAGS,
    INCHES_PER_METER,
    JFIF_DENSITY,
    JFIF_PREFIX,
    PNG_PHYS,
    PNG_PHYS_METER,
    PNG_TEXT_CHUNKS,
    PNG_TEXT_KEYS,
)

__all__ = ["RasterInfo", "exif_fields", "raster_info", "with_raster_info"]

_CENTIMETERS_PER_INCH = 2.54
_UNIT_INCH, _UNIT_CENTIMETER = 1, 2
_EXIF_INCH, _EXIF_CENTIMETER = 2, 3
_EXIF_FORMATS = {3: "H", 4: "I", 5: "II"}


class RasterInfo(NamedTuple):
    """What an image file states besides its pixels.

    Parameters
    ----------
    dpi : (float, float), optional
        Horizontal and vertical pixels per inch. Defaults to None, unstated.
    title : str, optional
        The image's title. Defaults to None.
    description : str, optional
        The image's description. Defaults to None.

    Examples
    --------
    >>> RasterInfo(dpi=(300.0, 300.0)).title is None
    True
    """

    dpi: tuple[float, float] | None = None
    title: str | None = None
    description: str | None = None


def raster_info(data: bytes) -> RasterInfo:
    """The resolution, title and description a PNG, JPEG or BMP file states (nothing for other formats).

    Parameters
    ----------
    data : bytes
        The encoded image.

    Returns
    -------
    RasterInfo
        Its fields are None where the file says nothing.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.ops import encode
    >>> png = with_raster_info(encode(np.ones((1, 1, 4))), RasterInfo((300.0, 300.0), "Logo"))
    >>> info = raster_info(png)
    >>> [round(value) for value in info.dpi], info.title
    ([300, 300], 'Logo')
    """
    if data.startswith(PNG_SIGNATURE):
        return _png_info(data)
    if data.startswith(JPEG_SOI):
        return RasterInfo(_jpeg_dpi(data))
    if data[:2] == BMP_MAGIC and len(data) >= BMP_RESOLUTION_OFFSET + 8:
        across, down = struct.unpack_from("<ii", data, BMP_RESOLUTION_OFFSET)
        if across > 0 and down > 0:
            return RasterInfo(_per_meter(across, down))
    return RasterInfo()


def with_raster_info(data: bytes, info: RasterInfo) -> bytes:
    """*data* stating *info*: a PNG gets ``pHYs`` and text chunks, a JPEG its JFIF density; others unchanged.

    Parameters
    ----------
    data : bytes
        An encoded PNG (or APNG) or JPEG; other formats come back as they are.
    info : RasterInfo
        What to state; None fields leave the file's own.

    Returns
    -------
    bytes
        The file; a PNG's earlier ``pHYs`` or title and description chunks are replaced.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.ops import encode
    >>> jpeg = with_raster_info(encode(np.ones((2, 2, 4)), "jpeg"), RasterInfo((150.0, 150.0)))
    >>> raster_info(jpeg).dpi
    (150.0, 150.0)
    """
    if data.startswith(PNG_SIGNATURE):
        return _png_with(data, info)
    if data.startswith(JPEG_SOI) and info.dpi is not None:
        return _jpeg_with(data, info.dpi)
    return data


def exif_fields(data: bytes) -> dict[int, tuple[int, ...]]:
    """The first IFD of a JPEG's EXIF segment by tag (short, long and rational values), empty without one.

    Parameters
    ----------
    data : bytes
        A JPEG file.

    Returns
    -------
    dict of int to tuple of int
        Tag number to its values; a rational is a ``(numerator, denominator)`` pair.

    Examples
    --------
    >>> exif_fields(b"\\xff\\xd8\\xff\\xd9")
    {}
    """
    for marker, body in _jpeg_segments(data):
        if marker == 0xE1 and body.startswith(EXIF_PREFIX):
            return _tiff_ifd(body[len(EXIF_PREFIX):])
    return {}


def _per_meter(across: float, down: float) -> tuple[float, float]:
    """Pixels per meter as pixels per inch, snapped to the plainest value that stores as the same whole number."""
    return _snapped(across), _snapped(down)


def _snapped(per_meter: float) -> float:
    exact = per_meter / INCHES_PER_METER
    for digits in range(3):
        plain = round(exact, digits)
        if round(plain * INCHES_PER_METER) == round(per_meter):
            return float(plain)
    return exact


def _png_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    chunks, position = [], len(PNG_SIGNATURE)
    while position + PNG_CHUNK_OVERHEAD <= len(data):
        (length,) = struct.unpack_from(">I", data, position)
        chunks.append((data[position + 4:position + 8], data[position + 8:position + 8 + length]))
        position += length + PNG_CHUNK_OVERHEAD
    return chunks


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _png_info(data: bytes) -> RasterInfo:
    dpi, texts = None, {}
    for kind, body in _png_chunks(data):
        if kind == PNG_PHYS and len(body) == 9 and body[8] == PNG_PHYS_METER:
            across, down = struct.unpack(">II", body[:8])
            if across and down:
                dpi = _per_meter(across, down)
        elif kind in PNG_TEXT_CHUNKS:
            key, text = _png_text(kind, body)
            if key in PNG_TEXT_KEYS and text:
                texts.setdefault(PNG_TEXT_KEYS[key], text)
    return RasterInfo(dpi, texts.get("title"), texts.get("description"))


def _png_text(kind: bytes, body: bytes) -> tuple[str, str | None]:
    """The keyword and text of a ``tEXt``, ``zTXt`` or ``iTXt`` chunk (None for text it cannot read)."""
    key, _, rest = body.partition(b"\x00")
    try:
        if kind == b"tEXt":
            return key.decode("latin-1"), rest.decode("latin-1")
        if kind == b"zTXt":
            return key.decode("latin-1"), zlib.decompress(rest[1:]).decode("latin-1")
        compressed, _, rest = rest[0], rest[1], rest[2:]
        _, _, rest = rest.partition(b"\x00")
        _, _, text = rest.partition(b"\x00")
        return key.decode("latin-1"), (zlib.decompress(text) if compressed else text).decode("utf-8")
    except (zlib.error, UnicodeDecodeError, IndexError):
        return key.decode("latin-1", "replace"), None


def _png_with(data: bytes, info: RasterInfo) -> bytes:
    """The PNG with *info* in chunks right after ``IHDR``, replacing the chunks it restates."""
    written = {key for key, value in PNG_TEXT_KEYS.items() if getattr(info, value) is not None}
    added = []
    if info.dpi is not None:
        across, down = (round(value * INCHES_PER_METER) for value in info.dpi)
        added.append(_png_chunk(PNG_PHYS, struct.pack(">IIB", across, down, PNG_PHYS_METER)))
    for key in written:
        text = getattr(info, PNG_TEXT_KEYS[key])
        try:
            added.append(_png_chunk(b"tEXt", key.encode("latin-1") + b"\x00" + text.encode("latin-1")))
        except UnicodeEncodeError:
            added.append(_png_chunk(b"iTXt", key.encode("latin-1") + b"\x00\x00\x00\x00\x00" + text.encode("utf-8")))
    parts, position = [data[:len(PNG_SIGNATURE)]], len(PNG_SIGNATURE)
    while position + PNG_CHUNK_OVERHEAD <= len(data):
        (length,) = struct.unpack_from(">I", data, position)
        kind, end = data[position + 4:position + 8], position + length + PNG_CHUNK_OVERHEAD
        restated = (kind == PNG_PHYS and info.dpi is not None) or (
            kind in PNG_TEXT_CHUNKS and _png_text(kind, data[position + 8:position + 8 + length])[0] in written)
        if not restated:
            parts.append(data[position:end])
        if kind == b"IHDR":
            parts += added
        position = end
    return b"".join(parts)


def _jpeg_segments(data: bytes) -> list[tuple[int, bytes]]:
    """The marker and body of each segment before the image data."""
    segments, position = [], len(JPEG_SOI)
    while position + JPEG_SEGMENT_LENGTH + 2 <= len(data) and data[position] == JPEG_MARKER:
        marker = data[position + 1]
        if marker == JPEG_START_OF_SCAN:
            break
        (length,) = struct.unpack_from(">H", data, position + 2)
        segments.append((marker, data[position + 4:position + 2 + length]))
        position += 2 + length
    return segments


def _jpeg_dpi(data: bytes) -> tuple[float, float] | None:
    for marker, body in _jpeg_segments(data):
        if marker == JPEG_APP0 and body.startswith(JFIF_PREFIX) and len(body) >= JFIF_DENSITY + 5:
            unit, across, down = struct.unpack_from(">BHH", body, JFIF_DENSITY)
            if unit in (_UNIT_INCH, _UNIT_CENTIMETER) and across and down:
                per = _CENTIMETERS_PER_INCH if unit == _UNIT_CENTIMETER else 1.0
                return across * per, down * per
            break
    fields = exif_fields(data)
    unit = fields.get(EXIF_TAGS["resolution_unit"], (_EXIF_INCH,))[0]
    across, down = fields.get(EXIF_TAGS["x_resolution"]), fields.get(EXIF_TAGS["y_resolution"])
    if across is None or down is None or unit not in (_EXIF_INCH, _EXIF_CENTIMETER) or not (across[1] and down[1]):
        return None
    per = _CENTIMETERS_PER_INCH if unit == _EXIF_CENTIMETER else 1.0
    return (across[0] / across[1] * per, down[0] / down[1] * per) if across[0] and down[0] else None


def _jpeg_with(data: bytes, dpi: tuple[float, float]) -> bytes:
    """The JPEG with its JFIF header stating *dpi* in dots per inch (a header added when it has none)."""
    density = struct.pack(">BHH", _UNIT_INCH, *(min(round(value), 0xFFFF) for value in dpi))
    position = len(JPEG_SOI)
    if data[position + 1:position + 2] == bytes([JPEG_APP0]) and data[position + 4:].startswith(JFIF_PREFIX):
        start = position + 4 + JFIF_DENSITY
        return data[:start] + density + data[start + len(density):]
    body = JFIF_PREFIX + b"\x01\x02" + density + b"\x00\x00"
    return data[:position] + bytes([JPEG_MARKER, JPEG_APP0]) + struct.pack(">H", len(body) + 2) + body + data[position:]


def _tiff_ifd(tiff: bytes) -> dict[int, tuple[int, ...]]:
    """The first IFD of TIFF-structured bytes (as in EXIF) by tag, for short, long and rational values."""
    order = {b"II": "<", b"MM": ">"}.get(tiff[:2])
    if order is None or len(tiff) < 8:
        return {}
    try:
        (offset,) = struct.unpack_from(order + "I", tiff, 4)
        (count,) = struct.unpack_from(order + "H", tiff, offset)
        fields = {}
        for index in range(count):
            tag, kind, number, value = struct.unpack_from(order + "HHI4s", tiff, offset + 2 + 12 * index)
            code = _EXIF_FORMATS.get(kind)
            if code is None or number != 1:
                continue
            size = struct.calcsize(order + code)
            raw = value if size <= 4 else tiff[struct.unpack(order + "I", value)[0]:][:size]
            fields[tag] = struct.unpack(order + code, raw[:size])
        return fields
    except struct.error:
        return {}
