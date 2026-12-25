"""
Encoded video frames as a video encoder hands them to a container writer.
"""

from __future__ import annotations

from typing import NamedTuple

__all__ = ["MICROSECONDS", "VideoChunk"]

MICROSECONDS = 1_000_000
"""Chunk times are in microseconds, as WebCodecs gives them."""


class VideoChunk(NamedTuple):
    """One encoded frame, in decoding order.

    Parameters
    ----------
    data : bytes
        The compressed frame: VP8 or VP9 data, or length-prefixed H.264 NAL units.
    key : bool
        Whether it decodes on its own (a key frame).
    timestamp : int
        When it shows, in microseconds.
    duration : int
        How long it shows, in microseconds.
    alpha : bytes, optional
        The encoded alpha plane of a VP8 or VP9 frame with transparency. Defaults to None.

    Examples
    --------
    >>> from vecscript._internal._codecs._chunks import VideoChunk
    >>> VideoChunk(b"frame", True, 0, 40_000).alpha is None
    True
    """

    data: bytes
    key: bool
    timestamp: int
    duration: int
    alpha: bytes | None = None
