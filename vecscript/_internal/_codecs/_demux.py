"""
Taking MP4 and WebM files apart: the first video track's encoded frames and what a decoder needs to read them.

The reverse of ``_mp4`` and ``_webm``, for decoders that take encoded frames rather than files (the browser's
WebCodecs ``VideoDecoder``). Frames come out in decoding order with their presentation times.
"""

from __future__ import annotations

import struct
from collections.abc import Iterator
from dataclasses import dataclass
from typing import NamedTuple

from ._chunks import MICROSECONDS, VideoChunk
from ._codec_constants import (
    MP4_AVC_ENTRIES,
    MP4_VIDEO_HANDLER,
    MP4_VISUAL_ENTRY,
    MP4_VP9_ENTRIES,
    VP9_DEEP_PROFILES,
    VP9_FRAME_MARKER,
    WEBM_AVC_CODEC,
    WEBM_CODECS,
    WEBM_DEFAULT_TIMESCALE,
    WEBM_IDS,
    WEBM_KEY_FLAG,
    WEBM_LACING,
    WEBM_TOP_LEVEL,
    WEBM_VIDEO_TRACK,
)

__all__ = ["VideoTrack", "demux", "demux_mp4", "demux_webm"]

NANOSECONDS = 1_000_000_000
BOX_HEADER = 8
LARGE_BOX_HEADER = 16
FULL_BOX = 4
VP9_BIT_DEPTH = 8
VP9_DEEP_BIT_DEPTH = 10
VP9_NOMINAL_LEVEL = 10
"""The level a VP9 codec string names when the file does not record one; decoders read every level."""
MAX_VINT = 8


class VideoTrack(NamedTuple):
    """The first video track of a file, ready for a decoder.

    Parameters
    ----------
    codec : str
        The WebCodecs codec string (``"avc1.64001E"``, ``"vp09.00.10.08"``, ``"vp8"``).
    width, height : int
        The frame size in pixels.
    description : bytes or None
        What the decoder is configured with besides the codec: the H.264 ``avcC`` record, else None.
    chunks : list of VideoChunk
        The encoded frames in decoding order, times in microseconds.
    fps : float
        Frames per second.

    Examples
    --------
    >>> from vecscript._internal._codecs._demux import VideoTrack
    >>> VideoTrack("vp8", 16, 8, None, [], 25.0).codec
    'vp8'
    """

    codec: str
    width: int
    height: int
    description: bytes | None
    chunks: list[VideoChunk]
    fps: float


def demux(data: bytes, suffix: str) -> VideoTrack:
    """The first video track of an MP4 family (``.mp4``, ``.m4v``, ``.mov``) or WebM (``.webm``) file.

    Parameters
    ----------
    data : bytes
        The file.
    suffix : str
        Its extension, which picks the container.

    Returns
    -------
    VideoTrack
        The track.

    Raises
    ------
    ValueError
        If the file is damaged, has no video track, or holds a codec this reader does not hand on (H.264,
        VP8 and VP9 are read).

    Examples
    --------
    >>> from vecscript._internal._codecs._chunks import VideoChunk
    >>> from vecscript._internal._codecs._webm import mux_webm
    >>> from vecscript._internal._codecs._demux import demux
    >>> data = mux_webm([VideoChunk(b"key", True, 0, 40_000), VideoChunk(b"next", False, 40_000, 40_000)], "vp8",
    ...                 16, 8, 25)
    >>> track = demux(data, ".webm")
    >>> track.codec, (track.width, track.height), [chunk.data for chunk in track.chunks], track.fps
    ('vp8', (16, 8), [b'key', b'next'], 25.0)
    """
    if suffix.lower() == ".webm":
        return demux_webm(data)
    return demux_mp4(data)

def _vp9_codec(first: bytes) -> str:
    """The codec string of VP9 frames, from the profile in the first frame's header (profile 0 without one)."""
    byte = first[0] if first else 0
    profile = ((byte >> 4) & 1) << 1 | (byte >> 5) & 1 if byte >> 6 == VP9_FRAME_MARKER else 0
    depth = VP9_DEEP_BIT_DEPTH if profile >= VP9_DEEP_PROFILES else VP9_BIT_DEPTH
    return f"vp09.{profile:02d}.{VP9_NOMINAL_LEVEL:02d}.{depth:02d}"


def _avc_codec(record: bytes) -> str:
    """The codec string of H.264 frames, from the profile, constraints and level of their ``avcC`` record."""
    if len(record) < 4:
        raise ValueError("the H.264 decoder configuration (avcC) is too short")
    return f"avc1.{record[1]:02X}{record[2]:02X}{record[3]:02X}"


def _fps(chunks: list[VideoChunk]) -> float:
    """Frames per second from the presentation times: the count over the span they show."""
    if not chunks:
        return 0.0
    shown = sorted(chunk.timestamp for chunk in chunks)
    span = shown[-1] - shown[0] + (chunks[-1].duration or 0)
    if span <= 0:
        return 0.0
    return len(chunks) * MICROSECONDS / span


def _boxes(data: bytes, start: int, end: int) -> Iterator[tuple[bytes, int, int]]:
    """``(kind, payload start, end)`` of each box from *start* to *end*."""
    position = start
    while position + BOX_HEADER <= end:
        size, kind = struct.unpack_from(">I4s", data, position)
        header = BOX_HEADER
        if size == 1:
            (size,) = struct.unpack_from(">Q", data, position + BOX_HEADER)
            header = LARGE_BOX_HEADER
        elif size == 0:
            size = end - position
        if size < header or position + size > end:
            raise ValueError(f"the MP4 file is damaged: a {kind!r} box runs past its parent")
        yield kind, position + header, position + size
        position += size


def _find(data: bytes, start: int, end: int, *path: bytes) -> tuple[int, int] | None:
    """The payload of the box at *path* under *start* to *end*, or None."""
    for kind in path:
        found = next(((low, high) for name, low, high in _boxes(data, start, end) if name == kind), None)
        if found is None:
            return None
        start, end = found
    return start, end


def _table(data: bytes, where: tuple[int, int] | None, row: str) -> list[tuple[int, ...]]:
    """The rows of a full box holding a count then *row*-shaped entries; empty when the box is missing."""
    if where is None:
        return []
    start = where[0] + FULL_BOX
    (count,) = struct.unpack_from(">I", data, start)
    step = struct.calcsize(">" + row)
    return [struct.unpack_from(">" + row, data, start + 4 + index * step) for index in range(count)]


def _video_track(data: bytes, movie: tuple[int, int]) -> tuple[int, int]:
    for kind, low, high in _boxes(data, *movie):
        if kind == b"trak":
            handler = _find(data, low, high, b"mdia", b"hdlr")
            if handler is not None and data[handler[0] + 8:handler[0] + 12] == MP4_VIDEO_HANDLER:
                return low, high
    raise ValueError("the MP4 file has no video track")


def _sample_entry(data: bytes, table: tuple[int, int]) -> tuple[str, int, int, bytes | None]:
    """The codec string, size and decoder description of the track's first sample entry."""
    entries = _find(data, *table, b"stsd")
    if entries is None:
        raise ValueError("the MP4 video track has no sample description (stsd)")
    kind, low, high = next(_boxes(data, entries[0] + FULL_BOX + 4, entries[1]))
    width, height = struct.unpack_from(">HH", data, low + 24)
    children = (low + MP4_VISUAL_ENTRY, high)
    if kind in MP4_AVC_ENTRIES:
        record = _find(data, *children, b"avcC")
        if record is None:
            raise ValueError("the MP4 H.264 track has no decoder configuration (avcC)")
        description = data[record[0]:record[1]]
        return _avc_codec(description), width, height, description
    if kind in MP4_VP9_ENTRIES:
        record = _find(data, *children, b"vpcC")
        if record is None:
            raise ValueError("the MP4 VP9 track has no codec configuration (vpcC)")
        profile, level, packed = data[record[0] + FULL_BOX:record[0] + FULL_BOX + 3]
        return f"vp09.{profile:02d}.{level:02d}.{packed >> 4:02d}", width, height, None
    raise ValueError(f"the MP4 video track holds {kind.decode('latin-1').strip()!r}; H.264 and VP9 are read")


def _media_start(data: bytes, track: tuple[int, int]) -> int:
    """The media time the presentation starts at, from the track's edit list (0 without one)."""
    edits = _find(data, *track, b"edts", b"elst")
    if edits is None:
        return 0
    version = data[edits[0]]
    for segment in _table(data, edits, "Qqhh" if version == 1 else "Iihh"):
        if segment[1] >= 0:
            return int(segment[1])
    return 0


def demux_mp4(data: bytes) -> VideoTrack:
    """The first video track of an MP4, M4V or QuickTime file (see :func:`demux`).

    Examples
    --------
    >>> from vecscript._internal._codecs._chunks import VideoChunk
    >>> from vecscript._internal._codecs._mp4 import mux_mp4, vp9_configuration
    >>> from vecscript._internal._codecs._demux import demux_mp4
    >>> frames = [VideoChunk(b"\\x82key", True, 0, 40_000), VideoChunk(b"\\x86next", False, 40_000, 40_000)]
    >>> track = demux_mp4(mux_mp4(frames, "vp9", vp9_configuration(0, 10), 16, 8))
    >>> track.codec, [chunk.timestamp for chunk in track.chunks], [chunk.key for chunk in track.chunks], track.fps
    ('vp09.00.10.08', [0, 40000], [True, False], 25.0)
    """
    movie = _find(data, 0, len(data), b"moov")
    if movie is None:
        raise ValueError("the MP4 file has no movie box (moov)")
    track = _video_track(data, movie)
    media = _find(data, *track, b"mdia")
    header = _find(data, *track, b"mdia", b"mdhd")
    table = _find(data, *track, b"mdia", b"minf", b"stbl")
    if media is None or header is None or table is None:
        raise ValueError("the MP4 video track is missing its media header or sample table")
    version = data[header[0]]
    (timescale,) = struct.unpack_from(">I", data, header[0] + (20 if version == 1 else 12))
    codec, width, height, description = _sample_entry(data, table)
    durations = [delta for count, delta in _table(data, _find(data, *table, b"stts"), "II") for _ in range(count)]
    offsets = [offset for count, offset in _table(data, _find(data, *table, b"ctts"), "Ii") for _ in range(count)]
    keys = {number - 1 for (number,) in _table(data, _find(data, *table, b"stss"), "I")}
    sizes_box = _find(data, *table, b"stsz")
    if sizes_box is None:
        raise ValueError("the MP4 video track has no sample sizes (stsz)")
    fixed, count = struct.unpack_from(">II", data, sizes_box[0] + FULL_BOX)
    sizes = [fixed] * count if fixed else list(struct.unpack_from(f">{count}I", data, sizes_box[0] + FULL_BOX + 8))
    chunk_box = _find(data, *table, b"stco")
    chunk_offsets = ([offset for (offset,) in _table(data, chunk_box, "I")] if chunk_box is not None
                     else [offset for (offset,) in _table(data, _find(data, *table, b"co64"), "Q")])
    runs = _table(data, _find(data, *table, b"stsc"), "III")
    positions: list[int] = []
    for index, (first, per_chunk, _) in enumerate(runs):
        last = runs[index + 1][0] - 1 if index + 1 < len(runs) else len(chunk_offsets)
        for chunk in range(first, last + 1):
            position = chunk_offsets[chunk - 1]
            for _ in range(per_chunk):
                if len(positions) == count:
                    break
                positions.append(position)
                position += sizes[len(positions) - 1]
    if len(positions) < count or len(durations) < count:
        raise ValueError("the MP4 sample tables do not describe every frame")
    start = _media_start(data, track)
    chunks, decode_time = [], 0
    for index in range(count):
        shown = decode_time + (offsets[index] if index < len(offsets) else 0) - start
        chunks.append(VideoChunk(data[positions[index]:positions[index] + sizes[index]], not keys or index in keys,
                                 round(shown * MICROSECONDS / timescale),
                                 round(durations[index] * MICROSECONDS / timescale)))
        decode_time += durations[index]
    return VideoTrack(codec, width, height, description, chunks, _fps(chunks))


def _vint(data: bytes, position: int, *, marker: bool) -> tuple[int, int]:
    """An EBML variable-length integer at *position*: its value (with the length marker when *marker*) and length."""
    first = data[position]
    length, mask = 1, 0x80
    while length <= MAX_VINT and not first & mask:
        length += 1
        mask >>= 1
    if length > MAX_VINT:
        raise ValueError("the WebM file is damaged: a size or ID has no length marker")
    value = first if marker else first & (mask - 1)
    for byte in data[position + 1:position + length]:
        value = (value << 8) | byte
    return value, length


class _Element(NamedTuple):
    """One EBML element: its ID, where it starts, where its payload starts and ends, and whether its size is known.

    An element of unknown size (as live recordings write clusters) runs to the end of its parent.
    """

    id: int
    start: int
    low: int
    high: int
    known: bool


def _elements(data: bytes, start: int, end: int) -> Iterator[_Element]:
    """Each element from *start* to *end*."""
    position = start
    while position < end:
        element, id_length = _vint(data, position, marker=True)
        size, size_length = _vint(data, position + id_length, marker=False)
        low = position + id_length + size_length
        known = size != (1 << (7 * size_length)) - 1
        high = min(low + size, end) if known else end
        yield _Element(element, position, low, high, known)
        position = high


def _uint(data: bytes, element: _Element) -> int:
    return int.from_bytes(data[element.low:element.high], "big")


@dataclass
class _TrackEntry:
    """The fields of a WebM TrackEntry this reader uses."""

    number: int = 1
    kind: int = 0
    codec: str = ""
    private: bytes | None = None
    frame: int = 0
    width: int = 0
    height: int = 0


def _track(data: bytes, entry: _Element) -> _TrackEntry:
    found = _TrackEntry()
    for element in _elements(data, entry.low, entry.high):
        if element.id == WEBM_IDS["TrackNumber"]:
            found.number = _uint(data, element)
        elif element.id == WEBM_IDS["TrackType"]:
            found.kind = _uint(data, element)
        elif element.id == WEBM_IDS["CodecID"]:
            found.codec = data[element.low:element.high].decode("ascii", "replace").rstrip("\x00")
        elif element.id == WEBM_IDS["CodecPrivate"]:
            found.private = data[element.low:element.high]
        elif element.id == WEBM_IDS["DefaultDuration"]:
            found.frame = _uint(data, element)
        elif element.id == WEBM_IDS["Video"]:
            for inner in _elements(data, element.low, element.high):
                if inner.id == WEBM_IDS["PixelWidth"]:
                    found.width = _uint(data, inner)
                elif inner.id == WEBM_IDS["PixelHeight"]:
                    found.height = _uint(data, inner)
    return found


def _block(data: bytes, block: _Element, track: int) -> tuple[int, int, bytes] | None:
    """``(time offset, flags, frame)`` of a block of *track*, or None for another track's."""
    number, length = _vint(data, block.low, marker=False)
    if number != track:
        return None
    (offset,) = struct.unpack_from(">h", data, block.low + length)
    flags = data[block.low + length + 2]
    if flags & WEBM_LACING:
        raise ValueError("the WebM file holds laced video blocks, which are not read")
    return offset, flags, data[block.low + length + 3:block.high]


def _chunk(frame: bytes, key: bool, time: int, scale: int) -> VideoChunk:
    return VideoChunk(frame, key, round(time * scale / (NANOSECONDS // MICROSECONDS)), 0)


def _cluster(data: bytes, cluster: _Element, track: int, scale: int, chunks: list[VideoChunk]) -> int:
    """Add the frames of *track* in *cluster* to *chunks*; where the next element starts."""
    base = 0
    for element in _elements(data, cluster.low, cluster.high):
        if not cluster.known and element.id in WEBM_TOP_LEVEL:
            return element.start
        if element.id == WEBM_IDS["Timestamp"]:
            base = _uint(data, element)
        elif element.id == WEBM_IDS["SimpleBlock"]:
            found = _block(data, element, track)
            if found is not None:
                chunks.append(_chunk(found[2], bool(found[1] & WEBM_KEY_FLAG), base + found[0], scale))
        elif element.id == WEBM_IDS["BlockGroup"]:
            block, key = None, True
            for part in _elements(data, element.low, element.high):
                if part.id == WEBM_IDS["Block"]:
                    block = _block(data, part, track)
                elif part.id == WEBM_IDS["ReferenceBlock"]:
                    key = False
            if block is not None:
                chunks.append(_chunk(block[2], key, base + block[0], scale))
    return cluster.high


def _with_durations(chunks: list[VideoChunk], frame: int) -> list[VideoChunk]:
    """*chunks* with each duration: the gap to the next frame shown, the last one the track's frame duration."""
    shown = sorted(chunk.timestamp for chunk in chunks)
    following = dict(zip(shown, shown[1:], strict=False))
    last = frame // (NANOSECONDS // MICROSECONDS) if frame else (shown[-1] - shown[-2] if len(shown) > 1 else 0)
    return [chunk._replace(duration=following.get(chunk.timestamp, chunk.timestamp + last) - chunk.timestamp)
            for chunk in chunks]


def demux_webm(data: bytes) -> VideoTrack:
    """The first video track of a WebM (or Matroska) file (see :func:`demux`).

    Examples
    --------
    >>> from vecscript._internal._codecs._chunks import VideoChunk
    >>> from vecscript._internal._codecs._webm import mux_webm
    >>> from vecscript._internal._codecs._demux import demux_webm
    >>> frames = [VideoChunk(b"\\x82key", True, 0, 50_000), VideoChunk(b"\\x86next", False, 50_000, 50_000)]
    >>> track = demux_webm(mux_webm(frames, "vp9", 16, 8, 20))
    >>> track.codec, [chunk.timestamp for chunk in track.chunks], [chunk.duration for chunk in track.chunks]
    ('vp09.00.10.08', [0, 50000], [50000, 50000])
    """
    header = next(_elements(data, 0, len(data)), None)
    if header is None or header.id != WEBM_IDS["EBML"]:
        raise ValueError("not a WebM file: it does not start with an EBML header")
    segment = next((element for element in _elements(data, header.high, len(data))
                    if element.id == WEBM_IDS["Segment"]), None)
    if segment is None:
        raise ValueError("the WebM file has no segment")
    scale, track, chunks = WEBM_DEFAULT_TIMESCALE, None, []
    position = segment.low
    while position < segment.high:
        element = next(_elements(data, position, segment.high))
        position = element.high
        if element.id == WEBM_IDS["Info"]:
            for inner in _elements(data, element.low, element.high):
                if inner.id == WEBM_IDS["TimestampScale"]:
                    scale = _uint(data, inner)
        elif element.id == WEBM_IDS["Tracks"] and track is None:
            entries = (_track(data, entry) for entry in _elements(data, element.low, element.high)
                       if entry.id == WEBM_IDS["TrackEntry"])
            track = next((entry for entry in entries if entry.kind == WEBM_VIDEO_TRACK), None)
        elif element.id == WEBM_IDS["Cluster"] and track is not None:
            position = _cluster(data, element, track.number, scale, chunks)
    if track is None:
        raise ValueError("the WebM file has no video track")
    if not chunks:
        raise ValueError("the WebM video track has no frames")
    chunks = _with_durations(chunks, track.frame)
    description = None
    if track.codec == WEBM_CODECS["vp8"]:
        codec = "vp8"
    elif track.codec == WEBM_CODECS["vp9"]:
        codec = _vp9_codec(chunks[0].data)
    elif track.codec == WEBM_AVC_CODEC and track.private is not None:
        codec, description = _avc_codec(track.private), track.private
    else:
        raise ValueError(f"the WebM video track holds {track.codec!r}; VP8, VP9 and H.264 are read")
    fps = NANOSECONDS / track.frame if track.frame else _fps(chunks)
    return VideoTrack(codec, track.width, track.height, description, chunks, fps)
