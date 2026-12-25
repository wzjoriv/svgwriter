"""
WebM files from encoded VP8 or VP9 frames: the Matroska elements a player needs, with cues for seeking.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence

from ._chunks import MICROSECONDS, VideoChunk
from ._codec_constants import (
    WEBM_BLOCK_TIME_MAX,
    WEBM_CODECS,
    WEBM_DOC_READ_VERSION,
    WEBM_DOC_VERSION,
    WEBM_IDS,
    WEBM_KEY_FLAG,
    WEBM_POSITION_WIDTH,
    WEBM_TIMESCALE,
    WEBM_TRACK,
    WRITING_APP,
)

__all__ = ["mux_webm"]

NANOSECONDS = 1_000_000_000
MILLISECOND = MICROSECONDS // 1000


def _vint(value: int) -> bytes:
    """An EBML variable-length size: a length marker bit, then the value."""
    length = 1
    while value >= (1 << (7 * length)) - 1:
        length += 1
    return ((1 << (7 * length)) | value).to_bytes(length, "big")


def _id(name: str) -> bytes:
    code = WEBM_IDS[name]
    return code.to_bytes((code.bit_length() + 7) // 8, "big")


def _element(name: str, payload: bytes) -> bytes:
    return _id(name) + _vint(len(payload)) + payload


def _uint(name: str, value: int, width: int | None = None) -> bytes:
    return _element(name, value.to_bytes(width or max((value.bit_length() + 7) // 8, 1), "big"))


def _signed(name: str, value: int) -> bytes:
    return _element(name, value.to_bytes((value.bit_length() + 8) // 8, "big", signed=True))


def _text(name: str, value: str) -> bytes:
    return _element(name, value.encode("utf-8"))


def _milliseconds(microseconds: int) -> int:
    return round(microseconds / MILLISECOND)


def _header() -> bytes:
    return _element("EBML", b"".join((
        _uint("EBMLVersion", 1), _uint("EBMLReadVersion", 1), _uint("EBMLMaxIDLength", 4),
        _uint("EBMLMaxSizeLength", 8), _text("DocType", "webm"), _uint("DocTypeVersion", WEBM_DOC_VERSION),
        _uint("DocTypeReadVersion", WEBM_DOC_READ_VERSION))))


def _tracks(codec: str, width: int, height: int, fps: float, alpha: bool) -> bytes:
    video = _uint("PixelWidth", width) + _uint("PixelHeight", height) + (_uint("AlphaMode", 1) if alpha else b"")
    entry = b"".join((
        _uint("TrackNumber", WEBM_TRACK), _uint("TrackUID", WEBM_TRACK), _uint("TrackType", 1),
        _uint("FlagLacing", 0), _uint("DefaultDuration", round(NANOSECONDS / fps)),
        _uint("MaxBlockAdditionID", 1) if alpha else b"", _text("CodecID", WEBM_CODECS[codec]),
        _element("Video", video)))
    return _element("Tracks", _element("TrackEntry", entry))


def _block(chunk: VideoChunk, offset: int, previous: int | None, start: int) -> bytes:
    """One frame: a SimpleBlock, or a BlockGroup when it carries an alpha plane."""
    head = _vint(WEBM_TRACK) + struct.pack(">h", offset)
    if chunk.alpha is None:
        return _element("SimpleBlock", head + bytes([WEBM_KEY_FLAG if chunk.key else 0]) + chunk.data)
    more = _element("BlockMore", _uint("BlockAddID", 1) + _element("BlockAdditional", chunk.alpha))
    parts = [_element("Block", head + b"\x00" + chunk.data), _element("BlockAdditions", more)]
    if not chunk.key and previous is not None:
        parts.append(_signed("ReferenceBlock", (previous - start) or -1))
    return _element("BlockGroup", b"".join(parts))


def _clusters(chunks: Sequence[VideoChunk]) -> list[tuple[int, bytes]]:
    """``(start in milliseconds, cluster)``: a new cluster at every key frame, and before block offsets overflow."""
    clusters: list[tuple[int, list[bytes]]] = []
    previous: int | None = None
    for chunk in chunks:
        start = _milliseconds(chunk.timestamp)
        if not clusters or chunk.key or start - clusters[-1][0] > WEBM_BLOCK_TIME_MAX:
            clusters.append((start, []))
        clusters[-1][1].append(_block(chunk, start - clusters[-1][0], previous, start))
        previous = start
    return [(start, _element("Cluster", _uint("Timestamp", start) + b"".join(blocks))) for start, blocks in clusters]


def _cues(clusters: list[tuple[int, bytes]], base: int) -> bytes:
    points, position = [], base
    for start, cluster in clusters:
        where = _uint("CueTrack", WEBM_TRACK) + _uint("CueClusterPosition", position, WEBM_POSITION_WIDTH)
        points.append(_element("CuePoint", _uint("CueTime", start) + _element("CueTrackPositions", where)))
        position += len(cluster)
    return _element("Cues", b"".join(points))


def _seek_head(positions: dict[str, int]) -> bytes:
    return _element("SeekHead", b"".join(
        _element("Seek", _element("SeekID", _id(name)) + _uint("SeekPosition", position, WEBM_POSITION_WIDTH))
        for name, position in positions.items()))


def mux_webm(chunks: Sequence[VideoChunk], codec: str, width: int, height: int, fps: float, *,
             alpha: bool = False) -> bytes:
    """A WebM file holding one video track of encoded frames.

    Parameters
    ----------
    chunks : sequence of VideoChunk
        The frames in decoding order, the first a key frame.
    codec : {"vp8", "vp9"}
        What encoded them.
    width, height : int
        The frame size in pixels.
    fps : float
        Frames per second, recorded as the default frame duration.
    alpha : bool, optional
        Whether frames carry an alpha plane (``chunk.alpha``), written as block additions. Defaults to False.

    Returns
    -------
    bytes
        The ``.webm`` file, with cues at every cluster so players can seek.

    Raises
    ------
    ValueError
        If there are no frames or the first is not a key frame.

    Examples
    --------
    >>> from vecscript._internal._codecs._chunks import VideoChunk
    >>> data = mux_webm([VideoChunk(b"key", True, 0, 40_000), VideoChunk(b"next", False, 40_000, 40_000)],
    ...                 "vp9", 16, 8, 25)
    >>> data[:4] == bytes.fromhex("1a45dfa3"), b"V_VP9" in data
    (True, True)
    """
    if not chunks:
        raise ValueError("a video needs at least one frame")
    if not chunks[0].key:
        raise ValueError("a video starts with a key frame")
    last = chunks[-1]
    info = _element("Info", b"".join((
        _uint("TimestampScale", WEBM_TIMESCALE),
        _element("Duration", struct.pack(">d", float(_milliseconds(last.timestamp + last.duration)))),
        _text("MuxingApp", WRITING_APP), _text("WritingApp", WRITING_APP))))
    tracks = _tracks(codec, width, height, fps, alpha)
    clusters = _clusters(chunks)
    placeholder: dict[str, int] = dict.fromkeys(("Info", "Tracks", "Cues"), 0)
    head_size = len(_seek_head(placeholder))
    cues_at = head_size + len(info) + len(tracks)
    cues = _cues(clusters, cues_at + len(_cues(clusters, 0)))
    head = _seek_head({"Info": head_size, "Tracks": head_size + len(info), "Cues": cues_at})
    body = head + info + tracks + cues + b"".join(cluster for _, cluster in clusters)
    return _header() + _element("Segment", body)
