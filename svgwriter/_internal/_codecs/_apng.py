"""
Animated PNG (APNG): PNG files of equal size chunked into one animation, in pure Python.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Sequence

from .._magic import PNG_SIGNATURE
from ._codec_constants import (
    APNG_BLEND_SOURCE,
    APNG_DELAY_DENOMINATOR,
    APNG_DISPOSE_NONE,
    PNG_CHUNK_HEADER,
    PNG_CRC_SIZE,
)

__all__ = ["encode_apng", "png_chunks"]


def png_chunks(png: bytes) -> list[tuple[bytes, bytes]]:
    """The ``(type, data)`` chunks of a PNG file, in file order.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> kinds = [kind for kind, _ in png_chunks(svg.Pixels.from_array(np.zeros((1, 1, 4))).encode("png"))]
    >>> kinds[0], kinds[-1]
    (b'IHDR', b'IEND')
    """
    chunks, position = [], len(PNG_SIGNATURE)
    while position < len(png):
        length, kind = struct.unpack(">I4s", png[position:position + PNG_CHUNK_HEADER])
        chunks.append((kind, png[position + PNG_CHUNK_HEADER:position + PNG_CHUNK_HEADER + length]))
        position += PNG_CHUNK_HEADER + length + PNG_CRC_SIZE
    return chunks


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def encode_apng(pngs: Sequence[bytes], fps: float, *, loop: int = 0) -> bytes:
    """Animated PNG from PNG files of one size (full color and alpha, lossless).

    Parameters
    ----------
    pngs : sequence of bytes
        The frames, each a PNG file.
    fps : float
        Frames per second.
    loop : int, optional
        Repeats; 0 loops forever. Defaults to 0.

    Returns
    -------
    bytes
        The ``.png`` file; viewers without APNG support show the first frame.

    Raises
    ------
    ValueError
        If there are no frames or their sizes differ.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> frames = [svg.Pixels.from_array(np.full((2, 2, 4), value)).encode("png") for value in (0.0, 1.0)]
    >>> data = encode_apng(frames, fps=10)
    >>> data[:8] == PNG_SIGNATURE, b"acTL" in data
    (True, True)
    """
    if not len(pngs):
        raise ValueError("an animation needs at least one frame")
    delay = max(round(APNG_DELAY_DENOMINATOR / fps), 1)
    out = [PNG_SIGNATURE]
    sequence = 0
    size: tuple[int, int] | None = None
    for index, png in enumerate(pngs):
        chunks = png_chunks(png)
        header = next(data for kind, data in chunks if kind == b"IHDR")
        columns, rows = struct.unpack(">II", header[:8])
        if size is None:
            size = (columns, rows)
            out.append(_chunk(b"IHDR", header))
            out.append(_chunk(b"acTL", struct.pack(">II", len(pngs), loop)))
        elif (columns, rows) != size:
            raise ValueError(f"frame {index} is {columns}x{rows}, not {size[0]}x{size[1]}")
        control = struct.pack(">IIIIIHHBB", sequence, columns, rows, 0, 0, delay, APNG_DELAY_DENOMINATOR,
                              APNG_DISPOSE_NONE, APNG_BLEND_SOURCE)
        out.append(_chunk(b"fcTL", control))
        sequence += 1
        for kind, data in chunks:
            if kind != b"IDAT":
                continue
            if index == 0:
                out.append(_chunk(b"IDAT", data))
            else:
                out.append(_chunk(b"fdAT", struct.pack(">I", sequence) + data))
                sequence += 1
    out.append(_chunk(b"IEND", b""))
    return b"".join(out)
