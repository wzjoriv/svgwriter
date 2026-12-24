"""
A pure-numpy baseline TIFF encoder and decoder: RGB, RGBA or CMYK pages, deflate-compressed, with resolution, an
optional ICC profile, a name and a description.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

from ._codec_constants import (
    TIFF_ALPHA_UNASSOCIATED,
    TIFF_COMPRESSION_DEFLATE,
    TIFF_ENTRY,
    TIFF_HEADER,
    TIFF_INK_CMYK,
    TIFF_INLINE,
    TIFF_PHOTOMETRIC,
    TIFF_PLANAR_CHUNKY,
    TIFF_RESOLUTION_DENOMINATOR,
    TIFF_TAGS,
    TIFF_TYPES,
    TIFF_UNIT_CENTIMETER,
    TIFF_UNIT_INCH,
)

__all__ = ["TiffPage", "decode_tiff", "decode_tiff_pages", "encode_tiff", "encode_tiff_pages", "is_tiff"]

BITS_PER_SAMPLE = 8
_BYTE_ORDERS = {b"II*\x00": "<", b"MM\x00*": ">"}
_FIELD_FORMATS = {1: "B", 2: "B", 3: "H", 4: "I", 5: "II", 7: "B"}
_COMPRESSION_NONE, _COMPRESSION_PACKBITS, _COMPRESSION_OLD_DEFLATE = 1, 32773, 32946
_PHOTOMETRIC_GRAY = (0, 1)
_CENTIMETERS_PER_INCH = 2.54


class TiffPage(NamedTuple):
    """One page (image) of a TIFF file.

    Parameters
    ----------
    pixels : numpy.ndarray
        ``(H, W, 3)`` RGB, ``(H, W, 4)`` RGBA with straight alpha, or ``(H, W, 4)`` CMYK ink (255 is full
        ink, a fifth channel alpha), ``uint8``.
    space : {"RGB", "CMYK"}, optional
        How to read the channels. Defaults to ``"RGB"``.
    dpi : (float, float), optional
        Horizontal and vertical pixels per inch. Defaults to None, unstated.
    profile : bytes, optional
        The embedded ICC profile (tag 34675). Defaults to None.
    name : str, optional
        The page name (``DocumentName``, tag 269). Defaults to None.
    description : str, optional
        The page description (``ImageDescription``, tag 270). Defaults to None.

    Examples
    --------
    >>> import numpy as np
    >>> TiffPage(np.zeros((1, 1, 3), np.uint8)).space
    'RGB'
    """

    pixels: np.ndarray
    space: str = "RGB"
    dpi: tuple[float, float] | None = None
    profile: bytes | None = None
    name: str | None = None
    description: str | None = None


def encode_tiff(pixels: np.ndarray, space: str = "RGB", *, dpi: float, profile: bytes | None = None) -> bytes:
    """Encode ``uint8`` pixels as a single-strip, deflate-compressed little-endian TIFF.

    Parameters
    ----------
    pixels : numpy.ndarray
        ``(H, W, 3)`` RGB, ``(H, W, 4)`` RGBA with straight alpha, or ``(H, W, 4)`` CMYK ink
        (255 is full ink).
    space : {"RGB", "CMYK"}, optional
        How to read the channels. Defaults to ``"RGB"``.
    dpi : float
        Pixels per inch written as the resolution.
    profile : bytes, optional
        An ICC profile to embed (tag 34675). Defaults to None.

    Returns
    -------
    bytes
        The TIFF file.

    Raises
    ------
    ValueError
        For an unknown space or a channel count it cannot hold.

    See Also
    --------
    encode_tiff_pages : Several pages, with names and descriptions.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._codecs._tiff import encode_tiff
    >>> encode_tiff(np.zeros((2, 3, 4), np.uint8), dpi=96)[:4]
    b'II*\\x00'
    """
    return encode_tiff_pages([TiffPage(pixels, space, (dpi, dpi), profile)])


def encode_tiff_pages(pages: Sequence[TiffPage]) -> bytes:
    """Encode pages as one little-endian TIFF, one deflate-compressed strip and one IFD each, in order.

    Parameters
    ----------
    pages : sequence of TiffPage
        The pages; at least one.

    Returns
    -------
    bytes
        The TIFF file.

    Raises
    ------
    ValueError
        For no pages, an unknown space or a channel count a space cannot hold.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._codecs._tiff import TiffPage, decode_tiff_pages, encode_tiff_pages
    >>> data = encode_tiff_pages([TiffPage(np.zeros((1, 2, 3), np.uint8), name="a"),
    ...                           TiffPage(np.ones((3, 1, 3), np.uint8), dpi=(300, 300))])
    >>> [(page.pixels.shape, page.dpi, page.name) for page in decode_tiff_pages(data)]
    [((1, 2, 3), None, 'a'), ((3, 1, 3), (300.0, 300.0), None)]
    """
    if not pages:
        raise ValueError("a TIFF file needs at least one page")
    out = bytearray(TIFF_HEADER + bytes(TIFF_INLINE))
    link = len(TIFF_HEADER)
    for page in pages:
        fields, strip = _page_fields(page)
        start = len(out) + len(out) % 2
        out += bytes(start - len(out))
        extra_start = start + 2 + TIFF_ENTRY * len(fields) + TIFF_INLINE
        values = [_value(kind, items) for _, kind, items in fields]
        strip_offset = extra_start + sum(len(data) + len(data) % 2 for data in values if len(data) > TIFF_INLINE)
        entries, extra = [], b""
        for (name, kind, _), data in zip(fields, values, strict=True):
            if name == "strip_offsets":
                data = _value(kind, [strip_offset])
            count = len(data) // struct.calcsize(TIFF_TYPES[kind][1]) // (2 if kind == "rational" else 1)
            head = struct.pack("<HHI", TIFF_TAGS[name], TIFF_TYPES[kind][0], count)
            if len(data) > TIFF_INLINE:
                entries.append(head + struct.pack("<I", extra_start + len(extra)))
                extra += data + bytes(len(data) % 2)
            else:
                entries.append(head + data.ljust(TIFF_INLINE, bytes(1)))
        struct.pack_into("<I", out, link, start)
        out += struct.pack("<H", len(entries)) + b"".join(entries)
        link = len(out)
        out += bytes(TIFF_INLINE) + extra + strip
    return bytes(out)


def is_tiff(data: bytes) -> bool:
    """Whether *data* starts like a TIFF file (either byte order)."""
    return bytes(data[:4]) in _BYTE_ORDERS


def decode_tiff(data: bytes) -> tuple[np.ndarray, str, bytes | None]:
    """Decode the first image of a baseline 8-bit TIFF to ``uint8`` pixels, keeping CMYK ink as stored.

    Parameters
    ----------
    data : bytes
        A TIFF file: gray, RGB, RGBA or CMYK, chunky, 8 bits a sample, uncompressed, PackBits or deflate.

    Returns
    -------
    tuple
        ``(pixels, space, profile)``: ``(H, W, 3)`` RGB or ``(H, W, 4)`` CMYK ``uint8`` values with any alpha
        channel last, ``"RGB"`` or ``"CMYK"``, and the embedded ICC profile or None. Gray is spread to RGB.

    Raises
    ------
    ValueError
        If the file is not a TIFF or uses a layout or compression this decoder does not read.

    See Also
    --------
    decode_tiff_pages : Every page, with its resolution, name and description.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._codecs._tiff import decode_tiff, encode_tiff
    >>> pixels = np.arange(24, dtype=np.uint8).reshape(2, 3, 4)
    >>> decoded, space, profile = decode_tiff(encode_tiff(pixels, "CMYK", dpi=96))
    >>> bool((decoded == pixels).all()), space, profile
    (True, 'CMYK', None)
    """
    first = decode_tiff_pages(data, limit=1)[0]
    return first.pixels, first.space, first.profile


def decode_tiff_pages(data: bytes, *, limit: int | None = None) -> list[TiffPage]:
    """Decode the pages of a baseline 8-bit TIFF, following its chain of IFDs.

    Parameters
    ----------
    data : bytes
        A TIFF file whose pages are gray, RGB, RGBA or CMYK, chunky, 8 bits a sample, uncompressed,
        PackBits or deflate.
    limit : int, optional
        Decode at most this many pages. Defaults to None, every page.

    Returns
    -------
    list of TiffPage
        The pages in file order; gray is spread to RGB, and the resolution is in pixels per inch.

    Raises
    ------
    ValueError
        If the file is not a TIFF or a page uses a layout or compression this decoder does not read.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._codecs._tiff import decode_tiff_pages, encode_tiff
    >>> decode_tiff_pages(encode_tiff(np.zeros((2, 2, 3), np.uint8), dpi=150))[0].dpi
    (150.0, 150.0)
    """
    order = _BYTE_ORDERS.get(bytes(data[:4]))
    if order is None:
        raise ValueError("not a TIFF file")
    pages: list[TiffPage] = []
    (offset,) = struct.unpack_from(order + "I", data, 4)
    seen: set[int] = set()
    while offset and offset not in seen and offset + 2 <= len(data) and (limit is None or len(pages) < limit):
        seen.add(offset)
        fields, offset = _fields(data, order, offset)
        pages.append(_page(data, fields))
    if not pages:
        raise ValueError("the TIFF file holds no image")
    return pages


def _value(kind: str, values: list[int] | bytes) -> bytes:
    code_format = TIFF_TYPES[kind][1]
    return values if isinstance(values, bytes) else struct.pack(f"<{len(values)}{code_format}", *values)


def _page_fields(page: TiffPage) -> tuple[list[tuple[str, str, list[int] | bytes]], bytes]:
    """The IFD fields of *page*, sorted by tag, and its compressed strip."""
    pixels, space = page.pixels, page.space
    if space not in TIFF_PHOTOMETRIC:
        raise ValueError(f"TIFF pixels must be RGB or CMYK, got {space!r}")
    rows, columns, samples = pixels.shape
    alpha = samples == len(space) + 1
    if samples != len(space) + alpha:
        raise ValueError(f"{space} TIFF pixels need {len(space)} or {len(space) + 1} channels, got {samples}")
    strip = zlib.compress(np.ascontiguousarray(pixels, dtype=np.uint8).tobytes())
    fields: list[tuple[str, str, list[int] | bytes]] = [
        ("width", "long", [columns]), ("height", "long", [rows]), ("bits", "short", [BITS_PER_SAMPLE] * samples),
        ("compression", "short", [TIFF_COMPRESSION_DEFLATE]), ("photometric", "short", [TIFF_PHOTOMETRIC[space]]),
        ("strip_offsets", "long", [0]), ("samples", "short", [samples]), ("rows_per_strip", "long", [rows]),
        ("strip_bytes", "long", [len(strip)]), ("planar", "short", [TIFF_PLANAR_CHUNKY]),
    ]
    if page.dpi is not None:
        for name, dpi in zip(("x_resolution", "y_resolution"), page.dpi, strict=True):
            fields.append((name, "rational", [round(dpi * TIFF_RESOLUTION_DENOMINATOR), TIFF_RESOLUTION_DENOMINATOR]))
        fields.append(("resolution_unit", "short", [TIFF_UNIT_INCH]))
    for name, text in (("name", page.name), ("description", page.description)):
        if text:
            fields.append((name, "ascii", text.encode("utf-8") + bytes(1)))
    if space == "CMYK":
        fields.append(("ink_set", "short", [TIFF_INK_CMYK]))
    if alpha:
        fields.append(("extra_samples", "short", [TIFF_ALPHA_UNASSOCIATED]))
    if page.profile:
        fields.append(("icc", "undefined", page.profile))
    fields.sort(key=lambda field: TIFF_TAGS[field[0]])
    return fields, strip


def _fields(data: bytes, order: str, offset: int) -> tuple[dict[int, tuple[int, ...]], int]:
    """The entries of the IFD at *offset* by tag, each as its tuple of values, and the next IFD's offset."""
    (count,) = struct.unpack_from(order + "H", data, offset)
    fields = {}
    for index in range(count):
        tag, kind, number, value = struct.unpack_from(order + "HHI4s", data, offset + 2 + TIFF_ENTRY * index)
        code = _FIELD_FORMATS.get(kind)
        if code is None:
            continue
        size = struct.calcsize(order + code) * number
        raw = value if size <= TIFF_INLINE else data[struct.unpack(order + "I", value)[0]:][:size]
        if len(raw) < size:
            continue
        fields[tag] = struct.unpack(order + code * number, raw[:size])
    end = offset + 2 + TIFF_ENTRY * count
    following = struct.unpack_from(order + "I", data, end)[0] if end + TIFF_INLINE <= len(data) else 0
    return fields, following


def _page(data: bytes, fields: dict[int, tuple[int, ...]]) -> TiffPage:
    """The page an IFD's *fields* describe."""
    tags = TIFF_TAGS
    columns, rows = fields[tags["width"]][0], fields[tags["height"]][0]
    samples = fields.get(tags["samples"], (1,))[0]
    compression = fields.get(tags["compression"], (_COMPRESSION_NONE,))[0]
    photometric = fields.get(tags["photometric"], (TIFF_PHOTOMETRIC["RGB"],))[0]
    bits = set(fields.get(tags["bits"], (BITS_PER_SAMPLE,)))
    if bits != {BITS_PER_SAMPLE} or fields.get(tags["planar"], (TIFF_PLANAR_CHUNKY,))[0] != TIFF_PLANAR_CHUNKY:
        raise ValueError("only chunky 8-bit TIFF images can be read")
    strips = []
    for offset, size in zip(fields[tags["strip_offsets"]], fields[tags["strip_bytes"]], strict=True):
        strip = bytes(data[offset:offset + size])
        if compression in (TIFF_COMPRESSION_DEFLATE, _COMPRESSION_OLD_DEFLATE):
            strip = zlib.decompress(strip)
        elif compression == _COMPRESSION_PACKBITS:
            strip = _unpack_bits(strip)
        elif compression != _COMPRESSION_NONE:
            raise ValueError(f"TIFF compression {compression} cannot be read")
        strips.append(strip)
    pixels = np.frombuffer(b"".join(strips), np.uint8)[:rows * columns * samples].reshape(rows, columns, samples)
    icc = fields.get(tags["icc"])
    details = {"dpi": _resolution(fields), "profile": bytes(icc) if icc else None,
               "name": _text(fields.get(tags["name"])), "description": _text(fields.get(tags["description"]))}
    if photometric == TIFF_PHOTOMETRIC["CMYK"]:
        return TiffPage(np.ascontiguousarray(pixels[..., :5]), "CMYK", **details)
    if photometric in _PHOTOMETRIC_GRAY:
        gray = pixels[..., :1] if photometric else 255 - pixels[..., :1]
        rest = pixels[..., 1:2]
        return TiffPage(np.concatenate([np.repeat(gray, 3, axis=2), rest], axis=2), "RGB", **details)
    return TiffPage(np.ascontiguousarray(pixels[..., :4]), "RGB", **details)


def _resolution(fields: dict[int, tuple[int, ...]]) -> tuple[float, float] | None:
    """Pixels per inch from the resolution fields, or None when the file states none or no unit."""
    tags = TIFF_TAGS
    unit = fields.get(tags["resolution_unit"], (TIFF_UNIT_INCH,))[0]
    across, down = fields.get(tags["x_resolution"]), fields.get(tags["y_resolution"])
    if across is None or unit not in (TIFF_UNIT_INCH, TIFF_UNIT_CENTIMETER) or not across[1] or not across[0]:
        return None
    per = _CENTIMETERS_PER_INCH if unit == TIFF_UNIT_CENTIMETER else 1.0
    horizontal = across[0] / across[1] * per
    vertical = down[0] / down[1] * per if down is not None and down[0] and down[1] else horizontal
    return horizontal, vertical


def _text(values: tuple[int, ...] | None) -> str | None:
    """An ASCII field as text, without its terminating NUL; None when absent or empty."""
    if not values:
        return None
    text = bytes(values).split(b"\x00", 1)[0].decode("utf-8", "replace")
    return text or None


def _unpack_bits(strip: bytes) -> bytes:
    """A PackBits run-length strip expanded."""
    out, index = bytearray(), 0
    while index < len(strip):
        head = strip[index] - 256 if strip[index] > 127 else strip[index]
        index += 1
        if head >= 0:
            out += strip[index:index + head + 1]
            index += head + 1
        elif head != -128:
            out += strip[index:index + 1] * (1 - head)
            index += 1
    return bytes(out)
