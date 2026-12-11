"""
A pure-numpy baseline TIFF encoder and decoder: RGB, RGBA or CMYK, deflate-compressed, with an optional ICC profile.
"""

from __future__ import annotations

import struct
import zlib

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
    TIFF_UNIT_INCH,
)

__all__ = ["decode_tiff", "encode_tiff", "is_tiff"]

BITS_PER_SAMPLE = 8
_BYTE_ORDERS = {b"II*\x00": "<", b"MM\x00*": ">"}
_FIELD_FORMATS = {1: "B", 3: "H", 4: "I", 5: "II", 7: "B"}
_COMPRESSION_NONE, _COMPRESSION_PACKBITS, _COMPRESSION_OLD_DEFLATE = 1, 32773, 32946
_PHOTOMETRIC_GRAY = (0, 1)


def _value(kind: str, values: list[int] | bytes) -> bytes:
    code_format = TIFF_TYPES[kind][1]
    return values if isinstance(values, bytes) else struct.pack(f"<{len(values)}{code_format}", *values)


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

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._codecs._tiff import encode_tiff
    >>> encode_tiff(np.zeros((2, 3, 4), np.uint8), dpi=96)[:4]
    b'II*\\x00'
    """
    if space not in TIFF_PHOTOMETRIC:
        raise ValueError(f"TIFF pixels must be RGB or CMYK, got {space!r}")
    rows, columns, samples = pixels.shape
    alpha = samples == len(space) + 1
    if samples != len(space) + alpha:
        raise ValueError(f"{space} TIFF pixels need {len(space)} or {len(space) + 1} channels, got {samples}")
    strip = zlib.compress(np.ascontiguousarray(pixels, dtype=np.uint8).tobytes())
    resolution = [round(dpi * TIFF_RESOLUTION_DENOMINATOR), TIFF_RESOLUTION_DENOMINATOR]
    fields: list[tuple[str, str, list[int] | bytes]] = [
        ("width", "long", [columns]), ("height", "long", [rows]), ("bits", "short", [BITS_PER_SAMPLE] * samples),
        ("compression", "short", [TIFF_COMPRESSION_DEFLATE]), ("photometric", "short", [TIFF_PHOTOMETRIC[space]]),
        ("strip_offsets", "long", [0]), ("samples", "short", [samples]), ("rows_per_strip", "long", [rows]),
        ("strip_bytes", "long", [len(strip)]), ("x_resolution", "rational", resolution),
        ("y_resolution", "rational", resolution), ("planar", "short", [TIFF_PLANAR_CHUNKY]),
        ("resolution_unit", "short", [TIFF_UNIT_INCH]),
    ]
    if space == "CMYK":
        fields.append(("ink_set", "short", [TIFF_INK_CMYK]))
    if alpha:
        fields.append(("extra_samples", "short", [TIFF_ALPHA_UNASSOCIATED]))
    if profile:
        fields.append(("icc", "undefined", profile))
    fields.sort(key=lambda field: TIFF_TAGS[field[0]])
    first_ifd = len(TIFF_HEADER) + TIFF_INLINE
    extra_start = first_ifd + 2 + TIFF_ENTRY * len(fields) + TIFF_INLINE
    long_values = [_value(kind, values) for _, kind, values in fields]
    strip_offset = extra_start + sum(len(d) + len(d) % 2 for d in long_values if len(d) > TIFF_INLINE)
    entries, extra = [], b""
    for name, kind, values in fields:
        data = _value(kind, [strip_offset] if name == "strip_offsets" else values)
        count = len(data) // struct.calcsize(TIFF_TYPES[kind][1]) // (2 if kind == "rational" else 1)
        head = struct.pack("<HHI", TIFF_TAGS[name], TIFF_TYPES[kind][0], count)
        if len(data) > TIFF_INLINE:
            entries.append(head + struct.pack("<I", extra_start + len(extra)))
            extra += data + bytes(len(data) % 2)
        else:
            entries.append(head + data.ljust(TIFF_INLINE, bytes(1)))
    header = TIFF_HEADER + struct.pack("<I", first_ifd)
    ifd = struct.pack("<H", len(entries)) + b"".join(entries) + struct.pack("<I", 0)
    return header + ifd + extra + strip


def is_tiff(data: bytes) -> bool:
    """Whether *data* starts like a TIFF file (either byte order)."""
    return bytes(data[:4]) in _BYTE_ORDERS


def _fields(data: bytes, order: str) -> dict[int, tuple[int, ...]]:
    """The entries of the first IFD by tag, each as its tuple of values."""
    (offset,) = struct.unpack_from(order + "I", data, 4)
    (count,) = struct.unpack_from(order + "H", data, offset)
    fields = {}
    for index in range(count):
        tag, kind, number, value = struct.unpack_from(order + "HHI4s", data, offset + 2 + TIFF_ENTRY * index)
        code = _FIELD_FORMATS.get(kind)
        if code is None:
            continue
        size = struct.calcsize(order + code) * number
        raw = value if size <= TIFF_INLINE else data[struct.unpack(order + "I", value)[0]:][:size]
        fields[tag] = struct.unpack(order + code * number, raw[:size])
    return fields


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


def decode_tiff(data: bytes) -> tuple[np.ndarray, str, bytes | None]:
    """Decode the first image of a baseline 8-bit TIFF to ``uint8`` pixels, keeping CMYK ink as stored.

    Parameters
    ----------
    data : bytes
        A TIFF file: grey, RGB, RGBA or CMYK, chunky, 8 bits a sample, uncompressed, PackBits or deflate.

    Returns
    -------
    tuple
        ``(pixels, space, profile)``: ``(H, W, 3)`` RGB or ``(H, W, 4)`` CMYK ``uint8`` values with any alpha
        channel last, ``"RGB"`` or ``"CMYK"``, and the embedded ICC profile or None. Grey is spread to RGB.

    Raises
    ------
    ValueError
        If the file is not a TIFF or uses a layout or compression this decoder does not read.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._codecs._tiff import decode_tiff, encode_tiff
    >>> pixels = np.arange(24, dtype=np.uint8).reshape(2, 3, 4)
    >>> decoded, space, profile = decode_tiff(encode_tiff(pixels, "CMYK", dpi=96))
    >>> bool((decoded == pixels).all()), space, profile
    (True, 'CMYK', None)
    """
    order = _BYTE_ORDERS.get(bytes(data[:4]))
    if order is None:
        raise ValueError("not a TIFF file")
    fields = _fields(data, order)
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
    profile = bytes(icc) if icc else None
    if photometric == TIFF_PHOTOMETRIC["CMYK"]:
        return np.ascontiguousarray(pixels[..., :5]), "CMYK", profile
    if photometric in _PHOTOMETRIC_GRAY:
        grey = pixels[..., :1] if photometric else 255 - pixels[..., :1]
        rest = pixels[..., 1:2]
        return np.concatenate([np.repeat(grey, 3, axis=2), rest], axis=2), "RGB", profile
    return np.ascontiguousarray(pixels[..., :4]), "RGB", profile
