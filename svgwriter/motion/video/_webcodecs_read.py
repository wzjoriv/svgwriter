"""
Footage in the browser: MP4 and WebM files taken apart here and their frames decoded by the page's WebCodecs
``VideoDecoder``.

The decoder is reached through a :class:`WebDecoders` adapter on plain Python data, as the encoder is, so a
stand-in can replace the browser in tests. Decoding is asynchronous: ``await footage.load_async()`` waits for it,
and reading a frame synchronously waits only under JavaScript Promise Integration. Frames are decoded a group of
pictures at a time (from one key frame to the next), and the last group decoded is kept for the next frames.
"""

from __future__ import annotations

import bisect
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from ..._internal._messages import count
from ._constants import ASYNC_LOAD
from ._sources import Source

if TYPE_CHECKING:
    import numpy as np

    from ..._internal._codecs._chunks import VideoChunk
    from ..._internal._codecs._demux import VideoTrack

__all__ = ["WebCodecsSource", "WebDecoder", "WebDecoders", "decoder_config", "install_decoders", "web_decoders"]


class WebDecoder(Protocol):
    """One configured decoder: encoded frames go in in decoding order, pictures come out when flushed."""

    def decode(self, chunk: VideoChunk) -> None:
        """Queue one encoded frame."""

    async def flush(self) -> list[tuple[int, np.ndarray]]:
        """Finish decoding: ``(timestamp, rgba)`` of every picture since the last flush, in any order."""
        ...

    def close(self) -> None:
        """Release the decoder."""


class WebDecoders(Protocol):
    """The page's ``VideoDecoder``, or a stand-in for it."""

    async def supports(self, config: Mapping[str, Any]) -> bool:
        """Whether the decoder takes *config* (``VideoDecoder.isConfigSupported``)."""
        ...

    def decoder(self, config: Mapping[str, Any]) -> WebDecoder:
        """A new decoder configured with *config*."""
        ...


_state: dict[str, WebDecoders | None] = {"installed": None}


def install_decoders(decoders: WebDecoders | None) -> None:
    """Decode through *decoders* from now on (a stand-in, in tests), or through the page's again with None.

    Examples
    --------
    >>> from svgwriter.motion.video._webcodecs_read import install_decoders, web_decoders
    >>> install_decoders(None)
    >>> web_decoders() is None
    True
    """
    _state["installed"] = decoders


def web_decoders() -> WebDecoders | None:
    """The installed adapter, else the page's ``VideoDecoder`` in Pyodide, else None.

    Examples
    --------
    >>> from svgwriter.motion.video._webcodecs_read import web_decoders
    >>> web_decoders() is None
    True
    """
    if _state["installed"] is not None:
        return _state["installed"]
    from ..._internal._platform import javascript

    scope = javascript()
    if scope is None or getattr(scope, "VideoDecoder", None) is None:
        return None
    from ._webcodecs_js import JsWebDecoders

    return JsWebDecoders(scope)


def decoder_config(track: VideoTrack) -> dict[str, Any]:
    """The ``VideoDecoder`` configuration of *track*: its codec, size and description.

    Examples
    --------
    >>> from svgwriter._internal._codecs._demux import VideoTrack
    >>> from svgwriter.motion.video._webcodecs_read import decoder_config
    >>> decoder_config(VideoTrack("vp8", 16, 8, None, [], 25.0))
    {'codec': 'vp8', 'codedWidth': 16, 'codedHeight': 8}
    """
    config: dict[str, Any] = {"codec": track.codec, "codedWidth": track.width, "codedHeight": track.height}
    if track.description is not None:
        config["description"] = track.description
    return config


class WebCodecsSource(Source):
    """A video file whose frames the page's ``VideoDecoder`` decodes, a group of pictures at a time.

    Parameters
    ----------
    path : pathlib.Path
        The file (``.mp4``, ``.m4v``, ``.mov`` or ``.webm``).
    decoders : WebDecoders, optional
        The decoder to use. Defaults to None, which is :func:`web_decoders` on first use.
    """

    def __init__(self, path: Path, decoders: WebDecoders | None = None) -> None:
        self.path = path
        self._decoders = decoders
        self._track: VideoTrack | None = None
        self._shown: list[int] = []
        self._at: dict[int, int] = {}
        self._keys: list[int] = []
        self._held: tuple[int, dict[int, np.ndarray]] | None = None
        self._checked = False

    def _read(self) -> VideoTrack:
        if self._track is None:
            from ..._internal._codecs._demux import demux

            track = demux(self.path.read_bytes(), self.path.suffix)
            order = sorted(range(len(track.chunks)), key=lambda index: track.chunks[index].timestamp)
            self._shown = order
            self._at = {track.chunks[index].timestamp: shown for shown, index in enumerate(order)}
            self._keys = [index for index, chunk in enumerate(track.chunks) if chunk.key]
            if not self._keys or self._keys[0] != 0:
                raise ValueError(f"{str(self.path)!r} does not start with a key frame")
            self._track = track
        return self._track

    @property
    def width(self) -> int:  # type: ignore[override]
        return self._read().width

    @property
    def height(self) -> int:  # type: ignore[override]
        return self._read().height

    @property
    def fps(self) -> float:  # type: ignore[override]
        return self._read().fps

    @property
    def count(self) -> int:  # type: ignore[override]
        return len(self._read().chunks)

    def _group(self, index: int) -> int:
        """The group of pictures holding frame *index* (in showing order): the last key frame decoded before it."""
        track = self._read()
        if not 0 <= index < len(track.chunks):
            raise IndexError(f"the footage has {count(len(track.chunks), 'frame')}, not frame {index}")
        return bisect.bisect_right(self._keys, self._shown[index]) - 1

    async def _decode(self, group: int) -> dict[int, np.ndarray]:
        """The frames of one group of pictures, by showing index."""
        track = self._read()
        decoders = self._decoders or web_decoders()
        if decoders is None:
            raise RuntimeError("reading video in the browser needs WebCodecs (VideoDecoder), which this page "
                               "does not have")
        config = decoder_config(track)
        if not self._checked:
            if not await decoders.supports(config):
                raise RuntimeError(f"this browser's VideoDecoder cannot decode {track.codec} "
                                   f"({track.width}x{track.height}) in {str(self.path)!r}")
            self._checked = True
        first = self._keys[group]
        last = self._keys[group + 1] if group + 1 < len(self._keys) else len(track.chunks)
        decoder = decoders.decoder(config)
        try:
            for chunk in track.chunks[first:last]:
                decoder.decode(chunk)
            pictures = await decoder.flush()
        finally:
            decoder.close()
        return {self._at[time]: rgba for time, rgba in pictures if time in self._at}

    def _picture(self, frames: dict[int, np.ndarray], index: int) -> np.ndarray:
        if index not in frames:
            raise RuntimeError(f"the browser's VideoDecoder gave no picture for frame {index} of {str(self.path)!r}")
        return frames[index]

    def frame(self, index: int) -> np.ndarray:
        group = self._group(index)
        if self._held is None or self._held[0] != group:
            from ..._internal._platform import wait

            self._held = (group, wait(lambda: self._decode(group), f"reading frame {index} of {self.path.name}",
                                      ASYNC_LOAD))
        return self._picture(self._held[1], index)

    def stream(self, start: int, count: int) -> Iterator[np.ndarray]:
        for index in range(start, min(start + count, self.count)):
            yield self.frame(index)

    async def frames_async(self, start: int, count: int) -> list[np.ndarray]:
        found = []
        for index in range(start, min(start + count, self.count)):
            group = self._group(index)
            if self._held is None or self._held[0] != group:
                self._held = (group, await self._decode(group))
            found.append(self._picture(self._held[1], index))
        return found

    def close(self) -> None:
        self._held = None
