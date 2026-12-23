"""
Animated PNG (APNG): PNG files of equal size chunked into one animation, in pure Python.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .._magic import PNG_SIGNATURE
from ._codec_constants import (
    APNG_BLEND_SOURCE,
    APNG_DELAY_DENOMINATOR,
    APNG_DISPOSE_NONE,
    PNG_CHUNK_HEADER,
    PNG_CRC_SIZE,
)

if TYPE_CHECKING:
    import numpy as np

__all__ = ["apng_frames", "encode_apng", "png_chunk", "png_chunks"]

_DISPOSE_BACKGROUND, _DISPOSE_PREVIOUS = 1, 2
_BLEND_OVER = 1
_FRAME_HEADER = ">IIIIIHHBB"
_AFTER_HEADER = frozenset({b"PLTE", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT"})
"""Chunks each frame's standalone PNG repeats from the file, so it decodes with the same palette and colors."""


def png_chunk(kind: bytes, data: bytes) -> bytes:
    """One PNG chunk: length, *kind*, *data* and the CRC.

    Examples
    --------
    >>> png_chunk(b"IEND", b"").hex()
    '0000000049454e44ae426082'
    """
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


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


def apng_frames(png: bytes) -> tuple[list[np.ndarray], list[float], int] | None:
    """The frames of an animated PNG, composed as viewers show them, or None for a still PNG.

    Parameters
    ----------
    png : bytes
        A PNG file.

    Returns
    -------
    tuple or None
        ``(frames, seconds, plays)``: full-size ``uint8`` RGBA frames in sRGB, how long each shows, and how
        many times the animation plays (0 forever). None when the file has no ``acTL`` chunk or one frame.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> pngs = [svg.Pixels.from_array(np.full((2, 2, 4), value)).encode("png") for value in (0.0, 1.0)]
    >>> frames, seconds, plays = apng_frames(encode_apng(pngs, fps=4))
    >>> [int(frame[0, 0, 3]) for frame in frames], seconds, plays
    ([0, 255], [0.25, 0.25], 0)
    """
    import numpy as np

    from ._skia import skia_rgba

    chunks = png_chunks(png)
    control = next((data for kind, data in chunks if kind == b"acTL"), None)
    if control is None or struct.unpack(">I", control[:4])[0] < 2:
        return None
    header = next(data for kind, data in chunks if kind == b"IHDR")
    columns, rows = struct.unpack(">II", header[:8])
    shared = [png_chunk(kind, data) for kind, data in chunks if kind in _AFTER_HEADER]
    pieces: list[tuple[bytes, list[bytes]]] = []
    for kind, data in chunks:
        if kind == b"fcTL":
            pieces.append((data, []))
        elif kind in (b"IDAT", b"fdAT") and pieces:
            pieces[-1][1].append(data if kind == b"IDAT" else data[4:])
    canvas = np.zeros((rows, columns, 4), np.uint8)
    frames, seconds = [], []
    for control_data, parts in pieces:
        if not parts:
            continue
        _, width, height, left, top, delay, denominator, dispose, blend = struct.unpack(_FRAME_HEADER, control_data[:26])
        if left + width > columns or top + height > rows:
            raise ValueError("an APNG frame lies outside the image")
        alone = (PNG_SIGNATURE + png_chunk(b"IHDR", struct.pack(">II", width, height) + header[8:]) + b"".join(shared)
                 + b"".join(png_chunk(b"IDAT", part) for part in parts) + png_chunk(b"IEND", b""))
        patch = skia_rgba(alone, managed=True)
        before = canvas.copy() if dispose == _DISPOSE_PREVIOUS else None
        region = canvas[top:top + height, left:left + width]
        region[...] = patch if blend != _BLEND_OVER else _over(patch, region)
        frames.append(canvas.copy())
        seconds.append(delay / (denominator or 100) if delay else 0.0)
        if dispose == _DISPOSE_BACKGROUND:
            region[...] = 0
        elif before is not None:
            canvas = before
    if len(frames) < 2:
        return None
    return frames, seconds, struct.unpack(">I", control[4:8])[0]


def encode_apng(pngs: Sequence[bytes], fps: float, *, loop: int = 0) -> bytes:
    """Animated PNG from PNG files of one size (full color and alpha, lossless).

    Parameters
    ----------
    pngs : sequence of bytes
        The frames, each a PNG file.
    fps : float
        Frames per second.
    loop : int, optional
        How many times the animation plays; 0 loops forever. Defaults to 0.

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
            out.append(png_chunk(b"IHDR", header))
            out.append(png_chunk(b"acTL", struct.pack(">II", len(pngs), loop)))
        elif (columns, rows) != size:
            raise ValueError(f"frame {index} is {columns}x{rows}, not {size[0]}x{size[1]}")
        control = struct.pack(">IIIIIHHBB", sequence, columns, rows, 0, 0, delay, APNG_DELAY_DENOMINATOR,
                              APNG_DISPOSE_NONE, APNG_BLEND_SOURCE)
        out.append(png_chunk(b"fcTL", control))
        sequence += 1
        for kind, data in chunks:
            if kind != b"IDAT":
                continue
            if index == 0:
                out.append(png_chunk(b"IDAT", data))
            else:
                out.append(png_chunk(b"fdAT", struct.pack(">I", sequence) + data))
                sequence += 1
    out.append(png_chunk(b"IEND", b""))
    return b"".join(out)


def _over(top: np.ndarray, bottom: np.ndarray) -> np.ndarray:
    """*top* composited over *bottom*, straight-alpha ``uint8`` RGBA."""
    import numpy as np

    upper, lower = top.astype(np.float32) / 255, bottom.astype(np.float32) / 255
    alpha = upper[..., 3:] + lower[..., 3:] * (1 - upper[..., 3:])
    color = upper[..., :3] * upper[..., 3:] + lower[..., :3] * lower[..., 3:] * (1 - upper[..., 3:])
    color = np.divide(color, alpha, out=np.zeros_like(color), where=alpha > 0)
    return np.clip(np.rint(np.concatenate([color, alpha], axis=2) * 255), 0, 255).astype(np.uint8)
