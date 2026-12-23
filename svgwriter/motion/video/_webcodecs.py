"""
Video in the browser: frames encoded by the page's WebCodecs ``VideoEncoder`` and written into WebM or MP4 here.

The encoder is reached through a :class:`WebCodecs` adapter on plain Python data, so a stand-in can replace the
browser in tests. Encoding is asynchronous (the page hands back each encoded frame later), so this is the one
asynchronous step of saving a video; drawing the frames stays synchronous.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any, NamedTuple, Protocol

from ..._internal._codecs._chunks import MICROSECONDS, VideoChunk
from ._constants import (
    AVC_LEVELS,
    AVC_PROFILES,
    ENCODE_QUEUE_LIMIT,
    KEY_FRAME_SECONDS,
    MACROBLOCK,
    QUEUE_PAUSE,
    VIDEO_BITS_PER_PIXEL,
    VP9_LEVELS,
    WEB_CODECS,
)
from ._frames import Frame, frame_rgba, same_size

if TYPE_CHECKING:
    import numpy as np

__all__ = ["Plan", "WebCodecs", "WebEncoder", "encode_web_video", "install", "plans", "web_codecs"]

OPAQUE = 255


class WebEncoder(Protocol):
    """One configured encoder: frames go in as they are drawn, encoded frames come out when flushed."""

    def encode(self, rgba: np.ndarray, timestamp: int, duration: int, key: bool) -> None:
        """Queue a ``(height, width, 4)`` uint8 RGBA frame; times in microseconds; *key* asks for a key frame."""

    def queued(self) -> int:
        """Frames waiting to be encoded."""
        ...

    async def flush(self) -> tuple[list[VideoChunk], bytes | None]:
        """Finish encoding: every encoded frame in decoding order, and the H.264 decoder description if any."""
        ...

    def close(self) -> None:
        """Release the encoder."""


class WebCodecs(Protocol):
    """The page's ``VideoEncoder``, or a stand-in for it."""

    async def supports(self, config: Mapping[str, Any]) -> bool:
        """Whether the encoder takes *config* (``VideoEncoder.isConfigSupported``)."""
        ...

    def encoder(self, config: Mapping[str, Any]) -> WebEncoder:
        """A new encoder configured with *config*."""
        ...


class Plan(NamedTuple):
    """One way to encode a container: the codec family, its WebCodecs codec string and its level."""

    codec: str
    name: str
    level: int


_state: dict[str, WebCodecs | None] = {"installed": None}


def install(codecs: WebCodecs | None) -> None:
    """Encode through *codecs* from now on (a stand-in, in tests), or through the page's again with None.

    Examples
    --------
    >>> from svgwriter.motion.video._webcodecs import install, web_codecs
    >>> install(None)
    >>> web_codecs() is None
    True
    """
    _state["installed"] = codecs


def web_codecs() -> WebCodecs | None:
    """The installed adapter, else the page's ``VideoEncoder`` in Pyodide, else None.

    Examples
    --------
    >>> from svgwriter.motion.video._webcodecs import web_codecs
    >>> web_codecs() is None
    True
    """
    if _state["installed"] is not None:
        return _state["installed"]
    from ..._internal._platform import javascript

    scope = javascript()
    if scope is None or getattr(scope, "VideoEncoder", None) is None:
        return None
    from ._webcodecs_js import JsWebCodecs

    return JsWebCodecs(scope)


def _level(table: tuple[tuple[int, int, int], ...], size: int, rate: float) -> int:
    """The lowest level whose frame size and rate limits hold *size* and *rate*; the highest when none does."""
    return next((level for level, most, per_second in table if size <= most and rate <= per_second), table[-1][0])


def plans(container: str, width: int, height: int, fps: float) -> list[Plan]:
    """The codec configurations to try for *container*, best first.

    Examples
    --------
    >>> from svgwriter.motion.video._webcodecs import plans
    >>> [plan.name for plan in plans("mp4", 640, 360, 30)]
    ['avc1.64001E', 'avc1.4D001E', 'avc1.42E01E', 'vp09.00.21.08']
    """
    found = []
    for codec in WEB_CODECS[container]:
        if codec == "avc":
            blocks = math.ceil(width / MACROBLOCK) * math.ceil(height / MACROBLOCK)
            level = _level(AVC_LEVELS, blocks, blocks * fps)
            found += [Plan(codec, f"avc1.{profile}{level:02X}", level) for profile in AVC_PROFILES]
        elif codec == "vp9":
            level = _level(VP9_LEVELS, width * height, width * height * fps)
            found.append(Plan(codec, f"vp09.00.{level:02d}.08", level))
        else:
            found.append(Plan(codec, codec, 0))
    return found


def _config(plan: Plan, width: int, height: int, fps: float, alpha: bool) -> dict[str, Any]:
    config: dict[str, Any] = {"codec": plan.name, "width": width, "height": height, "framerate": fps,
                              "bitrate": max(round(width * height * fps * VIDEO_BITS_PER_PIXEL), 1),
                              "alpha": "keep" if alpha else "discard", "latencyMode": "quality"}
    if plan.codec == "avc":
        config["avc"] = {"format": "avc"}
    return config


async def _choose(codecs: WebCodecs, container: str, width: int, height: int, fps: float,
                  alpha: bool) -> tuple[Plan, dict[str, Any]]:
    tried = []
    for plan in plans(container, width, height, fps):
        for keep in ((True, False) if alpha and plan.codec != "avc" else (False,)):
            config = _config(plan, width, height, fps, keep)
            if await codecs.supports(config):
                return plan, config
        tried.append(plan.name)
    raise RuntimeError(f"this browser's VideoEncoder cannot encode {width}x{height} {container} video "
                       f"(tried {', '.join(tried)}); save .webm, .gif or .apng instead")


def _padded(rgba: np.ndarray, rows: int, columns: int) -> np.ndarray:
    """*rgba* grown to *rows* by *columns* with black, as H.264's 4:2:0 frames need even sides."""
    import numpy as np

    if rgba.shape[:2] == (rows, columns):
        return rgba
    grown = np.zeros((rows, columns, rgba.shape[2]), np.uint8)
    grown[..., 3] = OPAQUE
    grown[:rgba.shape[0], :rgba.shape[1]] = rgba
    return grown


def _mux(plan: Plan, container: str, chunks: list[VideoChunk], description: bytes | None, width: int,
         height: int, fps: float, alpha: bool) -> bytes:
    if container == "webm":
        from ..._internal._codecs._webm import mux_webm

        return mux_webm(chunks, plan.codec, width, height, fps, alpha=alpha and any(c.alpha for c in chunks))
    from ..._internal._codecs._mp4 import mux_mp4, vp9_configuration

    if plan.codec == "avc":
        if not description:
            raise RuntimeError("the browser's H.264 encoder gave no decoder description (avcC)")
        configuration = description
    else:
        configuration = vp9_configuration(0, plan.level)
    return mux_mp4(chunks, plan.codec, configuration, width, height, container=container)


async def encode_web_video(frames: Iterable[Frame], container: str, fps: float,
                           codecs: WebCodecs | None = None) -> bytes:
    """Encode *frames* with the browser's ``VideoEncoder`` and write them into *container*.

    Parameters
    ----------
    frames : iterable of Frame
        The frames, all of one kind and size; drawn one at a time as the encoder takes them.
    container : {"webm", "mp4", "m4v", "mov"}
        The file family: WebM holds VP9 (or VP8) with alpha when the first frame has any; the MP4 family
        holds H.264 at the lowest level that fits (MP4 falls back to VP9), padded to even sides.
    fps : float
        Frames per second.
    codecs : WebCodecs, optional
        The encoder to use. Defaults to None, which is :func:`web_codecs`.

    Returns
    -------
    bytes
        The video file.

    Raises
    ------
    ValueError
        If there are no frames, or a frame differs in kind or size from the first.
    RuntimeError
        If there is no encoder, it supports none of the configurations, or it fails.

    Examples
    --------
    >>> import asyncio
    >>> from svgwriter.motion.video._webcodecs import encode_web_video
    >>> asyncio.run(encode_web_video([], "webm", 12))
    Traceback (most recent call last):
    ...
    ValueError: no frames to encode
    """
    stream = iter(frames)
    first = next(stream, None)
    if first is None:
        raise ValueError("no frames to encode")
    found = codecs or web_codecs()
    if found is None:
        raise RuntimeError("video in the browser needs WebCodecs (VideoEncoder), which this page does not have")
    pixels = frame_rgba(first)
    alpha = bool((pixels[..., 3] < OPAQUE).any())
    rows, columns = first.height, first.width
    if container != "webm":
        rows, columns = rows + rows % 2, columns + columns % 2
    plan, config = await _choose(found, container, columns, rows, fps, alpha)
    key_every = max(round(fps * KEY_FRAME_SECONDS), 1)
    encoder = found.encoder(config)
    try:
        for index, frame in enumerate(same_size(stream, first)):
            rgba = pixels if index == 0 else frame_rgba(frame)
            start = round(index * MICROSECONDS / fps)
            encoder.encode(_padded(rgba, rows, columns), start, round((index + 1) * MICROSECONDS / fps) - start,
                           index % key_every == 0)
            while encoder.queued() > ENCODE_QUEUE_LIMIT:
                await asyncio.sleep(QUEUE_PAUSE)
        chunks, description = await encoder.flush()
    finally:
        encoder.close()
    if not chunks:
        raise RuntimeError("the browser's video encoder returned no frames")
    return _mux(plan, container, chunks, description, columns, rows, fps, config["alpha"] == "keep")
