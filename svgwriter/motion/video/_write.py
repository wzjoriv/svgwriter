"""
Writing frames to a file through the video backend chosen for it, and the built-in backend: GIF, APNG and
numbered PNG frames written in Python.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from ..._internal._keywords import FFMPEG_ENCODER, renamed_keywords
from ._backends import VideoBackend, encoder_for
from ._constants import APNG_SUFFIX, ASYNC_SAVE, BUILTIN_VIDEO, FRAME_PATTERN, FRAME_SUFFIX, GIF_SUFFIX
from ._frames import Frame, frame_rgba

if TYPE_CHECKING:
    from ...types import PathLike, VideoBackendLike

__all__ = ["BuiltinVideo", "write_frames", "write_frames_async"]

Frames = Callable[[], Iterable[Frame]]


class BuiltinVideo(VideoBackend):
    """The built-in writers, in Python: animated GIF, APNG and numbered PNG frames, with nothing installed.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sorted(svg.video.backends.builtin.writes), svg.video.backends.builtin.reads
    (['.apng', '.gif', '.png'], frozenset())
    """

    name = BUILTIN_VIDEO
    title = "the built-in writers"
    writes = frozenset({GIF_SUFFIX, APNG_SUFFIX, FRAME_SUFFIX})

    def write(self, frames: Iterable[Frame], path: Path, fps: float) -> Path:
        suffix = path.suffix.lower()
        if suffix == GIF_SUFFIX:
            from ..._internal._codecs._gif import encode_gif_animation

            path.write_bytes(encode_gif_animation([frame_rgba(frame) for frame in frames], fps))
            return path
        if suffix == APNG_SUFFIX:
            from ..._internal._codecs._apng import encode_apng

            path.write_bytes(encode_apng([frame.export("png") for frame in frames], fps))
            return path
        for frame in frames:
            frame.save(path.with_name(f"{path.stem}_{frame.index:04d}{path.suffix}"), format="png")
        return path.with_name(FRAME_PATTERN.format(stem=path.stem, suffix=path.suffix))


@renamed_keywords("write_frames", FFMPEG_ENCODER)
def write_frames(frames: Frames, path: PathLike, fps: float, *, encoder: VideoBackendLike | None = None) -> Path:
    """Encode the frames *frames()* yields into *path*; the backend is chosen and checked before any frame is made.

    Parameters
    ----------
    frames : callable
        Returns the frames; called only once the backend is known to work.
    path : str or os.PathLike
        The output; its extension picks what writes it. A ``.png`` path writes numbered frames beside it
        (``intro.png`` becomes ``intro_0000.png``, ...).
    fps : float
        Frames per second.
    encoder : str or VideoBackend, optional
        The video backend, by name or configured (``svg.video.backends.ffmpeg.configure(executable=...)``).
        Defaults to None: the session setting, else the first of ffmpeg, PyAV, the page's WebCodecs and the
        built-in writers that runs here and writes the extension.

    Returns
    -------
    pathlib.Path
        The file, or the ``%04d`` pattern of the numbered frames.

    Raises
    ------
    FFmpegNotFoundError
        Before any frame is made, when nothing here writes the extension (or ffmpeg was chosen and is missing).
    FFmpegError
        When ffmpeg fails.
    RuntimeError
        In the browser, before any frame is made, when encoding video would have to wait on the page and
        synchronous code cannot (use ``await doc.save_async(path)``).

    Examples
    --------
    >>> from svgwriter.errors import FFmpegNotFoundError
    >>> import svgwriter as svg
    >>> from svgwriter.motion.video._write import write_frames
    >>> missing = svg.video.backends.ffmpeg.configure(executable="no-such-ffmpeg")
    >>> try:
    ...     write_frames(list, "out.mp4", 12, encoder=missing)
    ... except FFmpegNotFoundError:
    ...     print("needs ffmpeg")
    needs ffmpeg
    """
    from ..._internal._platform import wait

    target = Path(path)
    backend = encoder_for(target, encoder)
    if backend.waits:
        return wait(lambda: backend.write_async(frames(), target, fps), f"encoding {target.suffix} video", ASYNC_SAVE)
    return backend.write(frames(), target, fps)


@renamed_keywords("write_frames_async", FFMPEG_ENCODER)
async def write_frames_async(frames: Frames, path: PathLike, fps: float, *,
                             encoder: VideoBackendLike | None = None) -> Path:
    """:func:`write_frames`, awaiting a backend that waits on the page instead of blocking on it.

    Other backends run on a worker thread, or in place in the browser, which has no threads.

    Examples
    --------
    >>> import asyncio, tempfile, pathlib
    >>> import numpy as np
    >>> from svgwriter.motion.video._frames import to_frame
    >>> from svgwriter.motion.video._write import write_frames_async
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     made = [to_frame(0, 0.0, np.zeros((2, 2, 4), np.uint8))]
    ...     target = pathlib.Path(folder) / "still.gif"
    ...     asyncio.run(write_frames_async(lambda: made, target, 1, encoder="builtin")).read_bytes()[:6]
    b'GIF89a'
    """
    from ..._internal._platform import in_browser

    target = Path(path)
    backend = encoder_for(target, encoder)
    if in_browser():
        from ..._internal._backend._canvaskit import load_if_needed

        await load_if_needed()
    if backend.waits:
        return await backend.write_async(frames(), target, fps)
    if in_browser():
        return backend.write(frames(), target, fps)
    return await asyncio.to_thread(lambda: backend.write(frames(), target, fps))
