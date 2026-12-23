"""
The ffmpeg video backend: frames piped into an ``ffmpeg`` subprocess, and files read back through one.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from ..._internal._platform import Watchdog, find_executable, kill_tree, missing, open_tree
from ...errors import FFmpegError, FFmpegNotFoundError
from ._backends import VideoBackend
from ._constants import (
    ANY_SUFFIX,
    FFMPEG,
    FFMPEG_SUFFIXES,
    FFMPEG_TITLE,
    FRAME_PATTERN,
    FRAME_SUFFIX,
    OUTPUTS,
    STALL_TIMEOUT,
    STDERR_TAIL,
)
from ._frames import Frame, same_size

if TYPE_CHECKING:
    from ...types import PathLike
    from ._sources import Source

__all__ = ["FFmpegVideo", "encode", "find_ffmpeg", "input_args", "output_args"]


def find_ffmpeg(executable: str | None = None) -> str:
    """Full path of the ffmpeg executable.

    Parameters
    ----------
    executable : str, optional
        A name or path to look up. Defaults to ``SVGWRITER_FFMPEG``, else ``ffmpeg`` on ``PATH``.

    Returns
    -------
    str
        The resolved path.

    Raises
    ------
    FFmpegNotFoundError
        When it cannot be found; nothing has been rendered at that point.

    See Also
    --------
    encode : Needs the resolved executable.

    Examples
    --------
    >>> from svgwriter.errors import FFmpegNotFoundError
    >>> from svgwriter.motion.video import find_ffmpeg
    >>> try:
    ...     find_ffmpeg("no-such-ffmpeg")
    ... except FFmpegNotFoundError:
    ...     print("not found")
    not found
    """
    found = find_executable(executable or FFMPEG)
    if found is None:
        raise missing("ffmpeg", f"{executable or FFMPEG!r} was not found. Nothing was rendered. Video export",
                      FFmpegNotFoundError)
    return found


def output_args(path: PathLike) -> list[str]:
    """Encoder arguments chosen from the output file's extension.

    Parameters
    ----------
    path : str or os.PathLike
        The output file.

    Returns
    -------
    list of str
        Arguments for ``.mp4``, ``.m4v``, ``.mov``, ``.webm``, ``.gif`` and
        ``.apng``; an empty list for any other extension, leaving ffmpeg to choose.

    See Also
    --------
    input_args : The matching input description.

    Examples
    --------
    >>> from svgwriter.motion.video._ffmpeg import output_args
    >>> output_args("clip.apng")
    ['-plays', '0', '-f', 'apng']
    >>> output_args("clip.xyz")
    []
    """
    return list(OUTPUTS.get(os.path.splitext(os.fspath(path))[1].lower(), []))


def input_args(first: Frame, fps: float) -> list[str]:
    """Arguments describing the piped input format.

    Parameters
    ----------
    first : Frame
        The first frame; its kind and size describe every frame.
    fps : float
        Input frame rate.

    Returns
    -------
    list of str
        PNG image pipe arguments, or raw RGBA arguments with the pixel size.

    See Also
    --------
    output_args : The matching output description.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.motion.video._frames import to_frame
    >>> from svgwriter.motion.video._ffmpeg import input_args
    >>> frame = to_frame(0, 0.0, np.zeros((6, 8, 4), dtype="uint8"))
    >>> input_args(frame, 12)[:2], input_args(frame, 12)[-4:]
    (['-framerate', '12'], ['-s', '8x6', '-i', '-'])
    """
    rate = ["-framerate", f"{fps:g}"]
    if first.png:
        return [*rate, "-f", "image2pipe", "-c:v", "png", "-i", "-"]
    size = f"{first.width}x{first.height}"
    return [*rate, "-f", "rawvideo", "-pix_fmt", "rgba", "-s", size, "-i", "-"]


def _write(process: subprocess.Popen[bytes], data: bytes) -> bool:
    """Send one frame; ``False`` once ffmpeg has stopped reading."""
    assert process.stdin is not None
    try:
        process.stdin.write(data)
    except OSError:
        return False
    return True


def encode(frames: Iterable[Frame], path: PathLike, fps: float, *, executable: str) -> None:
    """Run ffmpeg once, writing every frame to its stdin.

    Parameters
    ----------
    frames : iterable of Frame
        The frames; all must share kind and pixel size.
    path : str or os.PathLike
        Output file; the extension picks the encoder.
    fps : float
        Frame rate.
    executable : str
        Path of the ffmpeg executable, as from :func:`find_ffmpeg`.

    Raises
    ------
    ValueError
        If there are no frames, or a frame differs in kind or size from the first.
    FFmpegError
        If ffmpeg exits with a non-zero status, or a frame or the final flush waits on it for
        ``STALL_TIMEOUT`` seconds (its process tree is then stopped).

    See Also
    --------
    svgwriter.Document.to_video : Renders and encodes in one call.

    Examples
    --------
    >>> from svgwriter.motion.video._ffmpeg import encode
    >>> encode([], "out.gif", 12, executable="ffmpeg")
    Traceback (most recent call last):
    ...
    ValueError: no frames to encode
    """
    stream = iter(frames)
    first = next(stream, None)
    if first is None:
        raise ValueError("no frames to encode")
    command = [executable, "-y", "-loglevel", "error", *input_args(first, fps), *output_args(path), os.fspath(path)]
    with tempfile.TemporaryFile() as errors:
        process = open_tree(command, stdin=subprocess.PIPE, stderr=errors)
        assert process.stdin is not None
        with Watchdog(process, STALL_TIMEOUT) as dog:
            try:
                for frame in same_size(stream, first):
                    dog.feed()
                    written = _write(process, frame.data)
                    dog.stop()
                    if not written:
                        break
            except BaseException:
                kill_tree(process)
                raise
            finally:
                with contextlib.suppress(OSError):
                    process.stdin.close()
            try:
                code = process.wait(STALL_TIMEOUT)
            except subprocess.TimeoutExpired:
                kill_tree(process)
                code = process.returncode
        if dog.fired:
            raise FFmpegError(f"ffmpeg stopped responding for {STALL_TIMEOUT:g} s and was stopped")
        if code != 0:
            errors.seek(0)
            message = errors.read().decode("utf-8", "replace")[-STDERR_TAIL:]
            raise FFmpegError(f"ffmpeg exited with status {code}: {message.strip()}")


@dataclass(frozen=True)
class FFmpegVideo(VideoBackend):
    """Video through the ffmpeg program: writes and reads every format the program knows.

    Parameters
    ----------
    executable : str, optional
        The ffmpeg program, a name or a path. Defaults to None (``SVGWRITER_FFMPEG``, else ``ffmpeg`` on
        ``PATH``).

    Notes
    -----
    Its ``repr`` is the expression that makes it, as errors about the ``ffmpeg=`` keyword of earlier
    versions spell it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> custom = svg.video.backends.ffmpeg.configure(executable="no-such-ffmpeg")
    >>> custom.usable(), custom.supports("write .mp4"), custom.supports("read .mkv")
    (False, True, True)
    >>> custom
    svg.video.backends.ffmpeg.configure(executable='no-such-ffmpeg')
    """

    executable: str | None = None
    name = FFMPEG
    title = FFMPEG_TITLE
    writes = FFMPEG_SUFFIXES | {ANY_SUFFIX}
    reads = FFMPEG_SUFFIXES | {ANY_SUFFIX}

    def __repr__(self) -> str:
        made = "svg.video.backends.ffmpeg"
        return made if self.executable is None else f"{made}.configure(executable={self.executable!r})"

    def usable(self, need: str | None = None) -> bool:
        return find_executable(self.executable or FFMPEG) is not None

    def check(self, need: str) -> None:
        find_ffmpeg(self.executable)

    def write(self, frames: Iterable[Frame], path: Path, fps: float) -> Path:
        executable = find_ffmpeg(self.executable)
        if path.suffix.lower() == FRAME_SUFFIX:
            path = path.with_name(FRAME_PATTERN.format(stem=path.stem, suffix=path.suffix))
        encode(frames, path, fps, executable=executable)
        return path

    def read(self, path: Path) -> Source:
        from ._sources import FileSource

        return FileSource(path, self.executable)
