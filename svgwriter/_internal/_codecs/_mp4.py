"""
MP4, M4V and QuickTime files from encoded H.264 or VP9 frames: one video track, its index before the data.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence

from ._chunks import MICROSECONDS, VideoChunk
from ._codec_constants import (
    AVC_SAMPLE_ENTRY,
    MP4_BRANDS,
    MP4_DEPTH,
    MP4_LANGUAGE_UNDETERMINED,
    MP4_MATRIX,
    MP4_MEDIA_TIMESCALE,
    MP4_MOVIE_TIMESCALE,
    MP4_RESOLUTION,
    MP4_TRACK_FLAGS,
    MP4_UINT32_MAX,
    VP9_SAMPLE_ENTRY,
    VPCC_CHROMA_420,
    WRITING_APP,
)

__all__ = ["mux_mp4", "vp9_configuration"]

BOX_HEADER = 8
MINOR_VERSION = 0x200
COMPRESSOR_NAME = 32
VP9_BIT_DEPTH = 8
VP9_UNSPECIFIED = 2
"""``colour_primaries``, ``transfer_characteristics`` and ``matrix_coefficients`` left unspecified."""


def _box(kind: bytes, *parts: bytes) -> bytes:
    payload = b"".join(parts)
    return struct.pack(">I", BOX_HEADER + len(payload)) + kind + payload


def _full(kind: bytes, version: int, flags: int, *parts: bytes) -> bytes:
    return _box(kind, struct.pack(">I", (version << 24) | flags), *parts)


def _matrix() -> bytes:
    return struct.pack(">9I", *MP4_MATRIX)


def _ticks(microseconds: int, timescale: int) -> int:
    return round(microseconds * timescale / MICROSECONDS)


def vp9_configuration(profile: int, level: int) -> bytes:
    """The ``vpcC`` record of 8-bit 4:2:0 VP9 at *profile* and *level* (``41`` for level 4.1).

    Examples
    --------
    >>> vp9_configuration(0, 41).hex()
    '0029820202020000'
    """
    packed = (VP9_BIT_DEPTH << 4) | (VPCC_CHROMA_420 << 1)
    return struct.pack(">BBBBBBH", profile, level, packed, VP9_UNSPECIFIED, VP9_UNSPECIFIED, VP9_UNSPECIFIED, 0)


def _sample_entry(codec: str, configuration: bytes, width: int, height: int) -> bytes:
    kind, record = AVC_SAMPLE_ENTRY if codec == "avc" else VP9_SAMPLE_ENTRY
    name = WRITING_APP.encode("ascii")[:COMPRESSOR_NAME - 1]
    compressor = bytes([len(name)]) + name.ljust(COMPRESSOR_NAME - 1, b"\x00")
    visual = (bytes(6) + struct.pack(">H", 1) + bytes(16) + struct.pack(">HHII", width, height, MP4_RESOLUTION, MP4_RESOLUTION)
              + bytes(4) + struct.pack(">H", 1) + compressor + struct.pack(">Hh", MP4_DEPTH, -1))
    inner = _full(record, 1, 0, configuration) if codec == "vp9" else _box(record, configuration)
    return _box(kind, visual, inner)


def _runs(values: Sequence[int]) -> list[tuple[int, int]]:
    """Run-length ``(count, value)`` pairs."""
    runs: list[list[int]] = []
    for value in values:
        if runs and runs[-1][1] == value:
            runs[-1][0] += 1
        else:
            runs.append([1, value])
    return [(count, value) for count, value in runs]


def _table(kind: bytes, rows: Sequence[tuple[int, ...]], row: str, version: int = 0) -> bytes:
    return _full(kind, version, 0, struct.pack(">I", len(rows)), *(struct.pack(">" + row, *entry) for entry in rows))


def _times(chunks: Sequence[VideoChunk]) -> tuple[list[int], list[int], list[int], int]:
    """Decode durations, composition offsets, the presentation start and the presentation length, in media ticks.

    Decode times are the presentation times in order, moved earlier by the largest reordering so no frame
    shows before it decodes; the edit list then starts the presentation at the first frame shown.
    """
    shown = [_ticks(chunk.timestamp, MP4_MEDIA_TIMESCALE) for chunk in chunks]
    ordered = sorted(shown)
    lead = max(0, *(order - time for order, time in zip(ordered, shown, strict=True)))
    decode = [time - ordered[0] for time in ordered]
    last = chunks[-1].duration or (chunks[-1].timestamp - chunks[-2].timestamp if len(chunks) > 1 else 0)
    end = decode[-1] + max(_ticks(last, MP4_MEDIA_TIMESCALE), 1)
    durations = [after - before for before, after in zip(decode, [*decode[1:], end], strict=True)]
    offsets = [time - ordered[0] - start + lead for time, start in zip(shown, decode, strict=True)]
    return durations, offsets, lead, end - decode[0]


def mux_mp4(chunks: Sequence[VideoChunk], codec: str, configuration: bytes, width: int, height: int, *,
            container: str = "mp4") -> bytes:
    """An MP4 family file holding one video track of encoded frames, its index first so playback starts at once.

    Parameters
    ----------
    chunks : sequence of VideoChunk
        The frames in decoding order, the first a key frame; H.264 frames hold length-prefixed NAL units.
    codec : {"avc", "vp9"}
        What encoded them.
    configuration : bytes
        The decoder configuration: the ``AVCDecoderConfigurationRecord`` WebCodecs gives as the H.264
        description, or a ``vpcC`` record from :func:`vp9_configuration`.
    width, height : int
        The frame size in pixels.
    container : {"mp4", "m4v", "mov"}, optional
        The brand family. Defaults to ``"mp4"``.

    Returns
    -------
    bytes
        The file.

    Raises
    ------
    ValueError
        If there are no frames or the first is not a key frame.

    Examples
    --------
    >>> from svgwriter._internal._codecs._chunks import VideoChunk
    >>> data = mux_mp4([VideoChunk(b"key", True, 0, 40_000)], "vp9", vp9_configuration(0, 10), 16, 8)
    >>> data[4:12], b"moov" in data, data.endswith(b"mdatkey")
    (b'ftypisom', True, True)
    """
    if not chunks:
        raise ValueError("a video needs at least one frame")
    if not chunks[0].key:
        raise ValueError("a video starts with a key frame")
    major, compatible = MP4_BRANDS[container]
    file_type = _box(b"ftyp", major, struct.pack(">I", MINOR_VERSION), *compatible)
    durations, offsets, lead, length = _times(chunks)
    movie_length = round(length * MP4_MOVIE_TIMESCALE / MP4_MEDIA_TIMESCALE)
    sizes = [len(chunk.data) for chunk in chunks]
    keys = [index + 1 for index, chunk in enumerate(chunks) if chunk.key]
    large = len(file_type) + sum(sizes) > MP4_UINT32_MAX

    def movie(data_at: int) -> bytes:
        tables = [_full(b"stsd", 0, 0, struct.pack(">I", 1), _sample_entry(codec, configuration, width, height)),
                  _table(b"stts", _runs(durations), "II")]
        if any(offsets):
            tables.append(_table(b"ctts", _runs(offsets), "II"))
        if len(keys) < len(chunks):
            tables.append(_table(b"stss", [(key,) for key in keys], "I"))
        tables += [_table(b"stsc", [(1, len(chunks), 1)], "III"),
                   _full(b"stsz", 0, 0, struct.pack(">II", 0, len(chunks)), *(struct.pack(">I", size) for size in sizes)),
                   _table(b"co64", [(data_at,)], "Q") if large else _table(b"stco", [(data_at,)], "I")]
        handler = _full(b"hdlr", 0, 0, bytes(4), b"vide", bytes(12), b"VideoHandler\x00")
        media_info = _box(b"minf", _full(b"vmhd", 0, 1, bytes(8)),
                          _box(b"dinf", _full(b"dref", 0, 0, struct.pack(">I", 1), _full(b"url ", 0, 1))),
                          _box(b"stbl", *tables))
        media = _box(b"mdia", _full(b"mdhd", 0, 0, struct.pack(">IIIIHH", 0, 0, MP4_MEDIA_TIMESCALE, length,
                                                              MP4_LANGUAGE_UNDETERMINED, 0)), handler, media_info)
        header = _full(b"tkhd", 0, MP4_TRACK_FLAGS, struct.pack(">IIIII", 0, 0, 1, 0, movie_length), bytes(8),
                       struct.pack(">hhhH", 0, 0, 0, 0), _matrix(), struct.pack(">II", width << 16, height << 16))
        edits = [_box(b"edts", _table(b"elst", [(movie_length, lead, 1, 0)], "IIhh"))] if lead else []
        track = _box(b"trak", header, *edits, media)
        movie_header = _full(b"mvhd", 0, 0, struct.pack(">IIII", 0, 0, MP4_MOVIE_TIMESCALE, movie_length),
                             struct.pack(">IH", 0x00010000, 0x0100), bytes(10), _matrix(), bytes(24),
                             struct.pack(">I", 2))
        return _box(b"moov", movie_header, track)

    data_header = (struct.pack(">I4sQ", 1, b"mdat", BOX_HEADER * 2 + sum(sizes)) if large
                   else struct.pack(">I4s", BOX_HEADER + sum(sizes), b"mdat"))
    index = movie(0)
    index = movie(len(file_type) + len(index) + len(data_header))
    return file_type + index + data_header + b"".join(chunk.data for chunk in chunks)
