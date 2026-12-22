"""
Writing frames to a file: ffmpeg for video; without it the built-in GIF, APNG and PNG writers, and in the browser
the page's WebCodecs encoder for MP4 and WebM.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ._constants import (
    APNG_SUFFIX,
    ASYNC_SAVE,
    FFMPEG,
    FRAME_PATTERN,
    FRAME_SUFFIX,
    GIF_SUFFIX,
    WEB_VIDEO_CONTAINERS,
)
from ._ffmpeg import encode, find_ffmpeg
from ._frames import Frame, frame_rgba

if TYPE_CHECKING:
    from ...types import PathLike

__all__ = ["uses_web_codecs", "write_frames", "write_frames_async"]

Frames = Callable[[], Iterable[Frame]]
Writer = Callable[[Frames, Path, float], Any]


def _gif(frames: Frames, target: Path, fps: float) -> Path:
    from ..._internal._codecs._gif import encode_gif_animation

    target.write_bytes(encode_gif_animation([frame_rgba(frame) for frame in frames()], fps))
    return target


def _apng(frames: Frames, target: Path, fps: float) -> Path:
    from ..._internal._codecs._apng import encode_apng

    target.write_bytes(encode_apng([frame.export("png") for frame in frames()], fps))
    return target


def _numbered(frames: Frames, target: Path, fps: float) -> Path:
    """Each frame as its own PNG beside *target*, numbered from 0 as ffmpeg numbers them."""
    for frame in frames():
        frame.save(target.with_name(f"{target.stem}_{frame.index:04d}{target.suffix}"), format="png")
    return target.with_name(FRAME_PATTERN.format(stem=target.stem, suffix=target.suffix))


BUILT_IN: dict[str, Writer] = {GIF_SUFFIX: _gif, APNG_SUFFIX: _apng, FRAME_SUFFIX: _numbered}
"""Writers that need neither ffmpeg nor a browser encoder, by file suffix."""


def uses_web_codecs(suffix: str, ffmpeg: str | None = None) -> bool:
    """Whether a video with *suffix* is encoded by the page's WebCodecs: ffmpeg is missing and the page has it.

    Examples
    --------
    >>> from svgwriter.motion.video._write import uses_web_codecs
    >>> uses_web_codecs(".webm", ffmpeg="no-such-ffmpeg")
    False
    """
    from ..._internal._platform import find_executable
    from ._webcodecs import web_codecs

    return (suffix.lower() in WEB_VIDEO_CONTAINERS and ffmpeg is None and find_executable(FFMPEG) is None
            and web_codecs() is not None)


async def _web(frames: Frames, target: Path, fps: float) -> Path:
    from ._webcodecs import encode_web_video

    target.write_bytes(await encode_web_video(frames(), WEB_VIDEO_CONTAINERS[target.suffix.lower()], fps))
    return target


def _writer(target: Path, ffmpeg: str | None) -> tuple[Writer, bool]:
    """The writer for *target* and whether it is asynchronous; ffmpeg is looked up before any frame is made."""
    from ...errors import FFmpegNotFoundError

    suffix = target.suffix.lower()
    try:
        executable = find_ffmpeg(ffmpeg)
    except FFmpegNotFoundError as error:
        if ffmpeg is not None:
            raise
        if suffix in BUILT_IN:
            return BUILT_IN[suffix], False
        if uses_web_codecs(suffix):
            return _web, True
        from ..._internal._platform import in_browser

        if in_browser() and suffix in WEB_VIDEO_CONTAINERS:
            raise FFmpegNotFoundError(
                f"{suffix} video in the browser needs WebCodecs (VideoEncoder), which this page does not have; "
                f"{error}. GIF, APNG and numbered PNG frames are written without either") from None
        raise

    def run(frames: Frames, path: Path, fps: float) -> Path:
        if path.suffix.lower() == FRAME_SUFFIX:
            path = path.with_name(FRAME_PATTERN.format(stem=path.stem, suffix=path.suffix))
        encode(frames(), path, fps, executable=executable)
        return path

    return run, False


def write_frames(frames: Frames, path: PathLike, fps: float, *, ffmpeg: str | None = None) -> Path:
    """Encode the frames *frames()* yields into *path*; the encoder is chosen before any frame is made.

    Parameters
    ----------
    frames : callable
        Returns the frames; called only once the encoder is known.
    path : str or os.PathLike
        The output; its extension picks the encoder. A ``.png`` path writes numbered frames beside it
        (``intro.png`` becomes ``intro_0000.png``, ...).
    fps : float
        Frames per second.
    ffmpeg : str, optional
        The ffmpeg executable. Defaults to None (``SVGWRITER_FFMPEG``, else ``ffmpeg`` on ``PATH``); without
        one, ``.gif``, ``.apng`` and ``.png`` frames are written by the built-in encoders, and in the browser
        ``.mp4``, ``.m4v``, ``.mov`` and ``.webm`` by the page's WebCodecs encoder.

    Returns
    -------
    pathlib.Path
        The file, or the ``%04d`` pattern of the numbered frames.

    Raises
    ------
    FFmpegNotFoundError
        Before any frame is made, when ffmpeg is needed and missing.
    FFmpegError
        When ffmpeg fails.
    RuntimeError
        In the browser, before any frame is made, when encoding video would have to wait on the page and
        synchronous code cannot (use ``await doc.save_async(path)``).

    Examples
    --------
    >>> from svgwriter.errors import FFmpegNotFoundError
    >>> from svgwriter.motion.video._write import write_frames
    >>> try:
    ...     write_frames(list, "out.mp4", 12, ffmpeg="no-such-ffmpeg")
    ... except FFmpegNotFoundError:
    ...     print("needs ffmpeg")
    needs ffmpeg
    """
    from ..._internal._platform import wait

    target = Path(path)
    writer, waits = _writer(target, ffmpeg)
    if waits:
        return wait(lambda: writer(frames, target, fps), f"encoding {target.suffix} video", ASYNC_SAVE)  # type: ignore[no-any-return]
    return writer(frames, target, fps)  # type: ignore[no-any-return]


async def write_frames_async(frames: Frames, path: PathLike, fps: float, *, ffmpeg: str | None = None) -> Path:
    """:func:`write_frames`, awaiting the page's video encoder instead of blocking on it.

    Other writers run on a worker thread, or in place in the browser, which has no threads.

    Examples
    --------
    >>> import asyncio, tempfile, pathlib
    >>> import numpy as np
    >>> from svgwriter.motion.video._frames import to_frame
    >>> from svgwriter.motion.video._write import write_frames_async
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     made = [to_frame(0, 0.0, np.zeros((2, 2, 4), np.uint8))]
    ...     target = pathlib.Path(folder) / "still.gif"
    ...     asyncio.run(write_frames_async(lambda: made, target, 1, ffmpeg=None)).read_bytes()[:6]
    b'GIF89a'
    """
    from ..._internal._platform import in_browser

    target = Path(path)
    writer, waits = _writer(target, ffmpeg)
    if waits:
        result: Awaitable[Path] = writer(frames, target, fps)
        return await result
    if in_browser():
        return writer(frames, target, fps)  # type: ignore[no-any-return]
    return await asyncio.to_thread(writer, frames, target, fps)  # type: ignore[no-any-return]
