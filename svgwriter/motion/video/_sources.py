"""
Where footage frames come from: a video file decoded by a video backend (ffmpeg's here), or frames held in memory.
"""

from __future__ import annotations

import subprocess
import tempfile
from collections.abc import Iterator, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np

from ..._internal._platform import Watchdog, kill_tree, open_tree, run_tree
from ...errors import FFmpegError
from ._constants import (
    ALPHA_DECODERS,
    ALPHA_MODE_RE,
    CHANNEL_MAX,
    CHANNELS,
    DEFAULT_SOURCE_FPS,
    DURATION_RE,
    FPS_RE,
    PROBE_TIMEOUT,
    SECONDS_PER_HOUR,
    SECONDS_PER_MINUTE,
    SEEK_LEAD,
    STALL_TIMEOUT,
    STDERR_TAIL,
    STREAM_CODEC_RE,
    STREAM_RE,
)
from ._ffmpeg import find_ffmpeg

__all__ = ["ArraySource", "BackendSource", "FileSource", "Source", "StreamedSource", "rgba_stack"]


class Source:
    """Frames by index, all of one size, at one rate."""

    width: int
    height: int
    fps: float
    count: int

    def frame(self, index: int) -> np.ndarray:
        raise NotImplementedError

    def stream(self, start: int, count: int) -> Iterator[np.ndarray]:
        raise NotImplementedError

    def close(self) -> None:
        """Let go of anything held open for reading."""

    async def frames_async(self, start: int, count: int) -> list[np.ndarray]:
        """*count* frames from *start*, awaiting a decoder outside Python where the backend has one.

        By default the stream's frames, read on a worker thread (in place in the browser, which has no threads).
        """
        from ..._internal._platform import in_browser

        if in_browser():
            return list(self.stream(start, count))
        import asyncio

        return await asyncio.to_thread(lambda: list(self.stream(start, count)))


class ArraySource(Source):
    """Frames held as one ``(count, height, width, 4)`` uint8 array."""

    def __init__(self, frames: np.ndarray, fps: float) -> None:
        if fps <= 0:
            raise ValueError(f"fps must be positive, got {fps}")
        self.frames = frames
        self.count, self.height, self.width = (int(side) for side in frames.shape[:3])
        self.fps = float(fps)

    def frame(self, index: int) -> np.ndarray:
        return self.frames[index]  # type: ignore[no-any-return]

    def stream(self, start: int, count: int) -> Iterator[np.ndarray]:
        yield from self.frames[start:start + count]


class StreamedSource(Source):
    """Frames decoded as a stream: asked for in order, as video output does, they come from one running decode.

    A subclass gives :meth:`stream`, and :meth:`_decode` when one frame can be had more cheaply than by starting
    a stream at it.
    """

    path: Path

    def __init__(self) -> None:
        self._held: tuple[int, np.ndarray] | None = None
        self._reader: tuple[int, Iterator[np.ndarray]] | None = None

    def frame(self, index: int) -> np.ndarray:
        """Frame *index*; asked for in order, frames come from one running decode."""
        if self._held is not None and self._held[0] == index:
            return self._held[1]
        if self._reader is not None and self._reader[0] == index:
            array = next(self._reader[1], None)
            if array is not None:
                self._reader = (index + 1, self._reader[1])
                self._held = (index, array)
                return array
        sequential = self._held is not None and self._held[0] + 1 == index
        self.close()
        if sequential:
            stream = self.stream(index, self.count - index)
            array = next(stream, None)
            if array is not None:
                self._reader, self._held = (index + 1, stream), (index, array)
                return array
            self.close()
        array = self._decode(index)
        self._held = (index, array)
        return array

    def close(self) -> None:
        if self._reader is not None:
            self._reader[1].close()  # type: ignore[attr-defined]
            self._reader = None

    def _decode(self, index: int) -> np.ndarray:
        stream = self.stream(index, 1)
        try:
            array = next(stream, None)
        finally:
            stream.close()  # type: ignore[attr-defined]
        if array is None:
            raise IndexError(f"no frame {index} in {str(self.path)!r}")
        return array


class FileSource(StreamedSource):
    """A video file; ffmpeg describes it on first use and decodes frames on demand.

    A VP8 or VP9 stream that carries transparency is decoded with libvpx, as FFmpeg's own decoders drop it.
    """

    def __init__(self, path: Path, ffmpeg: str | None,
                 known: tuple[int, int, float, int, str | None] | None = None) -> None:
        super().__init__()
        self.path = path
        self._executable = ffmpeg
        self._resolved: str | None = None
        self._known = known

    def _ffmpeg(self) -> str:
        if self._resolved is None:
            self._resolved = find_ffmpeg(self._executable)
        return self._resolved

    def _described(self) -> tuple[int, int, float, int, str | None]:
        if self._known is None:
            self._known = _probe(self._ffmpeg(), self.path)
        return self._known

    @property
    def width(self) -> int:  # type: ignore[override]
        return self._described()[0]

    @property
    def height(self) -> int:  # type: ignore[override]
        return self._described()[1]

    @property
    def fps(self) -> float:  # type: ignore[override]
        return self._described()[2]

    @property
    def count(self) -> int:  # type: ignore[override]
        return self._described()[3]

    def _command(self, index: int, count: int) -> list[str]:
        seek = max((index - SEEK_LEAD) / self.fps, 0.0)
        decoder = self._described()[4]
        chosen = ["-c:v", decoder] if decoder else []
        return [self._ffmpeg(), "-v", "error", "-nostdin", "-ss", f"{seek:.6f}", *chosen, "-i", str(self.path),
                "-frames:v", str(count), "-f", "rawvideo", "-pix_fmt", "rgba", "-"]

    def _decode(self, index: int) -> np.ndarray:
        try:
            done = run_tree(self._command(index, 1), timeout=PROBE_TIMEOUT)
        except subprocess.TimeoutExpired as error:
            raise FFmpegError(f"ffmpeg took over {PROBE_TIMEOUT:g} s to decode frame {index} of "
                              f"{str(self.path)!r} and was stopped") from error
        size = self.width * self.height * CHANNELS
        if len(done.stdout) < size:
            message = done.stderr.decode("utf-8", "replace").strip()[-STDERR_TAIL:]
            raise FFmpegError(message or f"no frame {index} in {str(self.path)!r}")
        return np.frombuffer(done.stdout[:size], np.uint8).reshape(self.height, self.width, CHANNELS)

    def stream(self, start: int, count: int) -> Iterator[np.ndarray]:
        size = self.width * self.height * CHANNELS
        with tempfile.TemporaryFile() as errors:
            process = open_tree(self._command(start, count), stdout=subprocess.PIPE, stderr=errors)
            assert process.stdout is not None
            try:
                with Watchdog(process, STALL_TIMEOUT) as dog:
                    while True:
                        dog.feed()
                        chunk = process.stdout.read(size)
                        dog.stop()
                        if len(chunk) < size:
                            break
                        yield np.frombuffer(chunk, np.uint8).reshape(self.height, self.width, CHANNELS)
                if dog.fired:
                    raise FFmpegError(f"ffmpeg stopped responding for {STALL_TIMEOUT:g} s while decoding "
                                      f"{str(self.path)!r} and was stopped")
            finally:
                process.stdout.close()
                kill_tree(process)


class BackendSource(Source):
    """A video file read by the video backend chosen on first use: *decoder*, the session setting or automatic."""

    def __init__(self, path: Path, decoder: Any = None) -> None:
        self.path = path
        self.decoder = decoder
        self._source: Source | None = None

    def opened(self) -> Source:
        """The backend's source for the file, made on first use."""
        if self._source is None:
            from ._backends import decoder_for

            self._source = decoder_for(self.path, self.decoder).read(self.path)
        return self._source

    @property
    def width(self) -> int:  # type: ignore[override]
        return self.opened().width

    @property
    def height(self) -> int:  # type: ignore[override]
        return self.opened().height

    @property
    def fps(self) -> float:  # type: ignore[override]
        return self.opened().fps

    @property
    def count(self) -> int:  # type: ignore[override]
        return self.opened().count

    def frame(self, index: int) -> np.ndarray:
        return self.opened().frame(index)

    def stream(self, start: int, count: int) -> Iterator[np.ndarray]:
        return self.opened().stream(start, count)

    def close(self) -> None:
        if self._source is not None:
            self._source.close()

    async def frames_async(self, start: int, count: int) -> list[np.ndarray]:
        return await self.opened().frames_async(start, count)


def _probe(ffmpeg: str, path: Path) -> tuple[int, int, float, int, str | None]:
    """Width, height, frame rate, frame count and the decoder that keeps alpha (or None) of the first video stream."""
    try:
        done = run_tree([ffmpeg, "-hide_banner", "-nostdin", "-i", str(path)], timeout=PROBE_TIMEOUT)
    except subprocess.TimeoutExpired as error:
        raise FFmpegError(f"ffmpeg took over {PROBE_TIMEOUT:g} s to read {str(path)!r} and was stopped") from error
    info = done.stderr.decode("utf-8", "replace")
    size = STREAM_RE.search(info)
    if size is None:
        last = info.strip().splitlines()[-1] if info.strip() else ""
        raise FFmpegError(f"no video stream in {str(path)!r}: {last}")
    rate = FPS_RE.search(info[size.start():])
    fps = float(Fraction(rate.group(1))) if rate else DEFAULT_SOURCE_FPS
    length = DURATION_RE.search(info)
    seconds = (int(length.group(1)) * SECONDS_PER_HOUR + int(length.group(2)) * SECONDS_PER_MINUTE
               + float(length.group(3))) if length else 0.0
    stream = info[size.start():]
    following = stream.find("Stream #", 1)
    stream = stream if following < 0 else stream[:following]
    codec = STREAM_CODEC_RE.search(stream)
    decoder = ALPHA_DECODERS.get(codec.group(1)) if codec and ALPHA_MODE_RE.search(stream) else None
    return int(size.group(1)), int(size.group(2)), fps, max(int(round(seconds * fps)), 0), decoder


def _rgba(frame: Any) -> np.ndarray:
    if not isinstance(frame, np.ndarray):
        pixels = getattr(frame, "pixels", frame)  # an Image or its Pixels
        if hasattr(pixels, "rgba"):
            frame = pixels.rgba()
    array = np.asarray(frame)
    if array.ndim == 2:
        array = array[..., None]
    if array.ndim != 3 or array.shape[2] not in (1, 3, 4):
        raise ValueError(f"a frame needs shape (height, width), (height, width, 3) or (height, width, 4), "
                         f"got {array.shape}")
    if array.dtype != np.uint8:
        array = np.rint(np.clip(array.astype(np.float64), 0.0, 1.0) * CHANNEL_MAX).astype(np.uint8)
    if array.shape[2] == 1:
        array = np.repeat(array, 3, axis=2)
    if array.shape[2] == 3:
        array = np.concatenate([array, np.full(array.shape[:2] + (1,), 255, np.uint8)], axis=2)
    return array


def rgba_stack(frames: np.ndarray | Sequence[Any]) -> np.ndarray:
    """Frames as one ``(count, height, width, 4)`` uint8 array.

    Parameters
    ----------
    frames : numpy.ndarray or sequence
        A ``(count, height, width[, channels])`` array, or a sequence of frame arrays, images or pixels.
        Float values are read in ``0..1``.

    Returns
    -------
    numpy.ndarray
        The frames, opaque where they had no alpha.

    Raises
    ------
    ValueError
        If there are no frames, or their sizes differ.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.motion.video._sources import rgba_stack
    >>> rgba_stack(np.zeros((3, 2, 5))).shape
    (3, 2, 5, 4)
    """
    if isinstance(frames, np.ndarray) and frames.ndim == 3:
        frames = frames[..., None]
    stack = [_rgba(frame) for frame in frames]
    if not stack:
        raise ValueError("footage needs at least one frame")
    shape = stack[0].shape
    for index, frame in enumerate(stack):
        if frame.shape != shape:
            raise ValueError(f"frame {index} is {frame.shape[1]}x{frame.shape[0]}; frame 0 is {shape[1]}x{shape[0]}")
    return np.stack(stack)
