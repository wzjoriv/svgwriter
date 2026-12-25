"""
PostScript ``image`` and ``colorimage`` read into embedded pictures.
"""

from __future__ import annotations

import zlib
from typing import TYPE_CHECKING, Any

import numpy as np

from ....model.transform.matrix import Matrix
from ._constants import (
    CHANNEL_MAX,
    CMYK_CHANNELS,
    GRAY_CHANNELS,
    MASKED_IMAGE,
    MAX_IMAGE_CALLS,
    RGB_CHANNELS,
    RUN_LENGTH_END,
    RUN_LENGTH_SPAN,
    SUPPORTED_BITS,
)
from ._eps_syntax import Literal, Procedure, _File, _Underflow
from ._pdf_content import _clip

if TYPE_CHECKING:
    from ._eps_machine import _Machine

__all__: list[str] = []


def _source_bytes(machine: _Machine, source: Any, need: int, depth: int) -> bytes:
    """Up to *need* bytes from an image data source: ``currentfile``, a string or a procedure returning strings."""
    if isinstance(source, _File):
        return _decoded(machine.file_data, source.filters)[:need]
    if isinstance(source, bytes):
        return source[:need]
    if not isinstance(source, Procedure):
        return b""
    chunks: list[bytes] = []
    size = 0
    for _ in range(MAX_IMAGE_CALLS):
        before = len(machine.stack)
        machine.execute(source, depth + 1)
        if len(machine.stack) <= before or not isinstance(machine.stack[-1], bytes) or not machine.stack[-1]:
            break
        chunks.append(machine.stack.pop())
        size += len(chunks[-1])
        if size >= need:
            break
    return b"".join(chunks)[:need]


def _place_image(machine: _Machine, depth: int, operands: list[Any], sources: list[Any], channels: int,
                 alpha: np.ndarray | None = None, *, nearest: bool = False) -> None:
    """Add an ``Image`` for 8-bit samples read from *sources* (one interleaved source, or one per channel).

    *alpha*, shaped ``(rows, columns, 1)``, makes pixels transparent; without it the image is opaque.
    *nearest* marks the image pixelated, for an image dictionary with ``/Interpolate false``.
    """
    from ....model.elements.structure import Image

    width, height, bits, matrix = operands
    if int(bits) != SUPPORTED_BITS or not isinstance(matrix, list) or width < 1 or height < 1:
        raise _Underflow
    columns, rows = int(width), int(height)
    count = columns * rows
    if len(sources) == 1:
        data = _source_bytes(machine, sources[0], count * channels, depth)
        raw = np.frombuffer(data, np.uint8)
    else:
        planes = [np.frombuffer(_source_bytes(machine, s, count, depth), np.uint8) for s in sources]
        raw = np.dstack(planes).ravel() if len({p.size for p in planes}) == 1 else np.empty(0, np.uint8)
    if raw.size < count * channels:
        raise _Underflow
    samples = raw[:count * channels].reshape(rows, columns, channels).astype(np.float32) / CHANNEL_MAX
    if channels == GRAY_CHANNELS:
        rgb = np.repeat(samples, RGB_CHANNELS, axis=2)
    elif channels == CMYK_CHANNELS:
        c, m, y, k = (samples[..., i] for i in range(CMYK_CHANNELS))
        rgb = np.dstack([(1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k)])
    else:
        rgb = samples
    opaque = alpha is None or alpha.shape != (rows, columns, 1)
    pixels = np.concatenate([rgb, np.ones((rows, columns, 1), np.float32) if opaque else alpha], axis=2)
    image = Image(pixels, 0, 0, columns, rows, preserve_aspect_ratio="none")
    if nearest:
        image.set("image-rendering", "pixelated")
    image.matrix = machine.state.ctm @ Matrix(*(float(v) for v in matrix[:6])).inverse()
    if machine.state.clip:
        _clip(image, machine.state.clip)
    machine.shapes.append(image)


def _image(machine: _Machine, depth: int) -> None:
    """``image`` in its five-operand gray form, or with one image dictionary."""
    if machine.stack and isinstance(machine.stack[-1], dict):
        _image_dict(machine, depth, machine.pop(1, dict)[0])
        return
    operands = machine.pop(5, object)
    _place_image(machine, depth, operands[:4], operands[4:], GRAY_CHANNELS)


def _colorimage(machine: _Machine, depth: int) -> None:
    """``colorimage``: gray, RGB or CMYK samples from one source or one source per component."""
    channels = int(machine.pop(1)[0])
    multi = machine.pop(1, bool)[0]
    if channels not in (GRAY_CHANNELS, RGB_CHANNELS, CMYK_CHANNELS):
        raise _Underflow
    sources = machine.pop(channels if multi else 1, object)
    _place_image(machine, depth, machine.pop(4, object), sources, channels)


def _filter(machine: _Machine, _: int) -> None:
    """``filter``: decode filters over ``currentfile`` or a string.

    ASCII data following ``currentfile`` is decoded when the program is parsed, so ASCII filters on it
    are kept as markers only; ``/FlateDecode`` and ``/RunLengthDecode`` are applied when the data is read.
    """
    name = str(machine.pop(1, Literal)[0])
    source = machine.pop(1, object)[0]
    if isinstance(source, _File):
        machine.stack.append(_File((*source.filters, name)))
    elif isinstance(source, bytes):
        machine.stack.append(_decoded(source, (name,)))
    else:
        machine.stack.append(source)


def _decoded(data: bytes, filters: tuple[str, ...]) -> bytes:
    """*data* through the binary decode filters among *filters*, in order; broken data gives what decodes."""
    for name in filters:
        if name == "FlateDecode":
            try:
                data = zlib.decompressobj().decompress(data)
            except zlib.error:
                return b""
        elif name == "RunLengthDecode":
            data = _run_length(data)
    return data


def _run_length(data: bytes) -> bytes:
    """PostScript ``RunLengthDecode``."""
    out = bytearray()
    i = 0
    while i < len(data) and data[i] != RUN_LENGTH_END:
        length = data[i]
        if length < RUN_LENGTH_END:
            out += data[i + 1:i + 2 + length]
            i += 2 + length
        else:
            out += data[i + 1:i + 2] * (RUN_LENGTH_SPAN - length)
            i += 2
    return bytes(out)


def _image_dict(machine: _Machine, depth: int, info: dict[str, Any]) -> None:
    """``image`` with a dictionary: ``ImageType 1`` samples, or ``ImageType 3`` samples with a one-bit mask."""
    masked = int(info.get("ImageType", 1)) == MASKED_IMAGE
    data = info.get("DataDict") if masked else info
    if not isinstance(data, dict):
        raise _Underflow
    alpha = _mask(machine, depth, info.get("MaskDict")) if masked else None
    channels = len(data.get("Decode", [])) // 2 or RGB_CHANNELS
    size = [data.get("Width", 0), data.get("Height", 0), data.get("BitsPerComponent", 0), data.get("ImageMatrix")]
    _place_image(machine, depth, size, [data.get("DataSource")], channels, alpha,
                 nearest=data.get("Interpolate") is False)


def _mask(machine: _Machine, depth: int, mask: Any) -> np.ndarray | None:
    """Alpha (rows, columns, 1) from an ``ImageType 3`` one-bit mask: decoded 0 paints, 1 masks out."""
    if not isinstance(mask, dict):
        return None
    columns, rows = int(mask.get("Width", 0)), int(mask.get("Height", 0))
    stride = (columns + 7) // 8
    bits = np.frombuffer(_source_bytes(machine, mask.get("DataSource"), stride * rows, depth), np.uint8)
    if not columns or not rows or bits.size < stride * rows:
        return None
    samples = np.unpackbits(bits[:stride * rows].reshape(rows, stride), axis=1)[:, :columns].astype(np.float32)
    decode = [float(v) for v in mask.get("Decode", [0, 1]) if isinstance(v, (int, float))]
    painted = samples if decode[:1] == [1.0] else 1.0 - samples
    return painted[..., None]
