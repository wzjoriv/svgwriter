"""
Rendering a document into a cached video file, returned as footage.
"""

from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from ._animation import _resolve_renderer, animation_duration
from ._backends import VideoBackend, encoder_waits, reading
from ._cache import cached
from ._constants import VIDEO_FORMATS
from ._element import Video
from ._footage import Footage
from ._frames import Frame, frame_times, to_frame
from ._write import write_frames

if TYPE_CHECKING:
    from ...document import Document
    from ...types import PathLike, Renderer, Update, VideoBackendLike

__all__ = ["render_video", "save_video_async", "video_suffix", "web_video"]


def video_suffix(format: str) -> str:
    """The file extension for a video *format* name or extension.

    Parameters
    ----------
    format : str
        ``"mp4"``, ``".webm"``, ``"mov"``, ``"m4v"``, ``"gif"`` or ``"apng"``.

    Returns
    -------
    str
        The extension with its dot, in lower case.

    Raises
    ------
    ValueError
        For any other format.

    Examples
    --------
    >>> from svgwriter.motion.video._rendering import video_suffix
    >>> video_suffix("MP4"), video_suffix(".webm")
    ('.mp4', '.webm')
    """
    suffix = "." + format.lower().lstrip(".")
    if suffix not in VIDEO_FORMATS:
        raise ValueError(f"video format {format!r} is not one of {', '.join(name[1:] for name in VIDEO_FORMATS)}")
    return suffix


def _identity(renderer: Renderer | str) -> str:
    if isinstance(renderer, str):
        return renderer
    return f"{getattr(renderer, '__module__', '')}.{getattr(renderer, '__qualname__', type(renderer).__qualname__)}"


def _key(document: Document, times: list[float], update: Update | None, *parts: object) -> str:
    from ... import __version__

    videos = [video._fingerprint() for video in document.root.find_all(Video)]
    digest = hashlib.sha256(repr((__version__, *parts, videos)).encode())
    if update is None:
        digest.update(document.to_string().encode())
    else:
        for seconds in times:
            update(document, seconds)
            digest.update(f"{seconds!r}\0".encode() + document.to_string().encode())
    return digest.hexdigest()


def web_video(container: str, encoder: VideoBackendLike | None = None) -> bool:
    """Whether a document's video in *container* goes through a backend that waits on the page (WebCodecs).

    Examples
    --------
    >>> from svgwriter.motion.video._rendering import web_video
    >>> web_video("webm")
    False
    """
    return encoder_waits(video_suffix(container), encoder)


def _frames(document: Document, fps: float, duration: float | None, renderer: Renderer | str,
            update: Update | None) -> tuple[list[float], Callable[[], Iterator[Frame]]]:
    """The frame times, and a function drawing the frames at them."""
    draw = _resolve_renderer(renderer)
    length = duration if duration is not None else animation_duration(document)
    if length is None:
        raise ValueError("pass duration=...; the document has no SMIL animation with a plain 'dur'")
    times = frame_times(fps, length)

    def frames() -> Iterator[Frame]:
        for index, seconds in enumerate(times):
            if update is not None:
                update(document, seconds)
            yield to_frame(index, seconds, draw(document, seconds))

    return times, frames


async def save_video_async(document: Document, path: PathLike, *, container: str = "mp4", fps: float | None = None,
                           duration: float | None = None, renderer: Renderer | str = "raster",
                           encoder: VideoBackendLike | None = None, cache: bool = True) -> Path:
    """Render *document* over time into *path* through a backend that waits on the page, awaiting it.

    The options are those of the ``video`` format; without a cache in the browser, `cache` is ignored.

    Returns
    -------
    pathlib.Path
        The file written.

    Examples
    --------
    >>> import asyncio
    >>> import svgwriter as svg
    >>> from svgwriter.motion.video._rendering import save_video_async
    >>> asyncio.run(save_video_async(svg.Document(8, 8), "still.webm", duration=None))
    Traceback (most recent call last):
    ...
    ValueError: pass duration=...; the document has no SMIL animation with a plain 'dur'
    """
    from ._animation import DEFAULT_FPS
    from ._write import write_frames_async

    del cache
    rate = fps or DEFAULT_FPS
    _, frames = _frames(document, rate, duration, renderer, None)
    target = Path(path)
    if target.suffix.lower() != video_suffix(container):
        raise ValueError(f"{target.name} does not end in {video_suffix(container)}, the {container} container")
    try:
        return await write_frames_async(frames, target, rate, encoder=encoder)
    finally:
        for video in document.root.find_all(Video):
            video._close()


def render_video(document: Document, *, fps: float, duration: float | None, renderer: Renderer | str,
                 update: Update | None = None, format: str = "mp4", encoder: VideoBackendLike | None = None,
                 cache: bool = True) -> Footage:
    """Render *document* over time into a video file and return it as footage.

    The parameters are those of :meth:`Document.to_video <svgwriter.Document.to_video>`, plus `update`,
    called with the document and the time before each frame.

    Returns
    -------
    Footage
        The video; with `cache`, a file in the video cache named by a hash of everything drawn.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.motion.video._rendering import render_video
    >>> render_video(svg.Document(8, 8), fps=4, duration=1, renderer="raster", format="mkv")
    Traceback (most recent call last):
    ...
    ValueError: video format 'mkv' is not one of mp4, m4v, mov, webm, gif, apng
    """
    suffix = video_suffix(format)
    times, frames = _frames(document, fps, duration, renderer, update)

    def make(path: Path) -> Path:
        try:
            return write_frames(frames, path, fps, encoder=encoder)
        finally:
            for video in document.root.find_all(Video):
                video._close()

    if cache:
        path = cached(_key(document, times, update, _identity(renderer), float(fps), len(times), suffix,
                           _encoder_identity(encoder)), suffix, make)
    else:
        path = make(Path(tempfile.mkdtemp(prefix="svgwriter-video-")) / f"video{suffix}")
    decoder = encoder if isinstance(encoder, VideoBackend) and encoder.supports(reading(suffix)) else None
    return Footage._unprobed(path, decoder)


def _encoder_identity(encoder: VideoBackendLike | None) -> str:
    """What the cache key records of the encoder: the call's or the session's choice; automatic adds nothing."""
    from ._backends import VIDEO_BACKENDS

    chosen = encoder if encoder is not None else VIDEO_BACKENDS.choice()
    return "" if chosen is None else repr(chosen)
