"""
Writing frames to a file: ffmpeg for video, the built-in encoder for GIF when ffmpeg is missing.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from ._constants import FRAME_PATTERN, FRAME_SUFFIX, GIF_SUFFIX
from ._ffmpeg import encode, find_ffmpeg
from ._frames import Frame

if TYPE_CHECKING:
    from ...types import PathLike

__all__ = ["write_frames"]


def _gif(frames: Iterable[Frame], fps: float) -> bytes:
    import numpy as np

    from ..._internal._codecs._gif import encode_gif_animation
    from ..._internal._codecs._skia import skia_rgba

    images = [skia_rgba(frame.data, managed=False) if frame.png
              else np.frombuffer(frame.data, np.uint8).reshape(frame.height, frame.width, 4) for frame in frames]
    return encode_gif_animation(images, fps)


def write_frames(frames: Callable[[], Iterable[Frame]], path: PathLike, fps: float, *, ffmpeg: str | None = None) -> Path:
    """Encode the frames *frames()* yields into *path*; ffmpeg is looked up before any frame is made.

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
        one, a ``.gif`` still works through the built-in encoder.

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
    from ...errors import FFmpegNotFoundError

    target = Path(path)
    try:
        executable = find_ffmpeg(ffmpeg)
    except FFmpegNotFoundError:
        if target.suffix.lower() != GIF_SUFFIX or ffmpeg is not None:
            raise
        target.write_bytes(_gif(frames(), fps))
        return target
    if target.suffix.lower() == FRAME_SUFFIX:
        target = target.with_name(FRAME_PATTERN.format(stem=target.stem, suffix=target.suffix))
    encode(frames(), target, fps, executable=executable)
    return target
