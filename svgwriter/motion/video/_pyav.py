"""
The PyAV video backend: video written and read through the ``av`` package's own FFmpeg libraries, with no
ffmpeg program installed. Optional: it runs only when ``av`` imports.
"""

from __future__ import annotations

import importlib
import importlib.util
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ._backends import VideoBackend
from ._constants import (
    ALPHA_DECODERS,
    ALPHA_MODE,
    ANY_SUFFIX,
    CHANNELS,
    DEFAULT_SOURCE_FPS,
    OPAQUE,
    PYAV,
    PYAV_ALPHA_FORMAT,
    PYAV_CODECS,
    PYAV_MODULE,
    PYAV_PIXEL_FORMAT,
)
from ._frames import Frame, frame_rgba, padded, same_size
from ._sources import Source, StreamedSource

if TYPE_CHECKING:
    import numpy as np

__all__ = ["PyAVSource", "PyAVVideo"]

FPS_DENOMINATOR = 1001
"""The largest denominator a frame rate is written with (NTSC rates are n/1001)."""
RGBA_FORMAT = "rgba"


def _av() -> Any:
    """The ``av`` module, or the ImportError saying how to install it."""
    try:
        return importlib.import_module(PYAV_MODULE)
    except ImportError as error:
        from ..._internal._platform import missing

        raise missing(PYAV, "the 'pyav' video backend") from error


def _codec(av: Any, suffix: str) -> str:
    """The first encoder for *suffix* that this PyAV's FFmpeg has."""
    for name in PYAV_CODECS[suffix]:
        try:
            av.codec.Codec(name, "w")
        except Exception:
            continue
        return name
    raise RuntimeError(f"PyAV's FFmpeg has none of the encoders for {suffix} ({', '.join(PYAV_CODECS[suffix])})")


def _pictures(av: Any, container: Any, video: Any) -> Iterator[Any]:
    """The decoded frames of *video*; a VP8 or VP9 stream with transparency goes through libvpx, which keeps it."""
    name = ALPHA_DECODERS.get(video.codec_context.name) if video.metadata.get(ALPHA_MODE) == "1" else None
    decoder = None
    if name is not None:
        try:
            decoder = av.codec.CodecContext.create(name, "r")
        except Exception:
            decoder = None
    if decoder is None:
        yield from container.decode(video)
        return
    for packet in container.demux(video):
        yield from decoder.decode(packet)


@dataclass(frozen=True)
class PyAVVideo(VideoBackend):
    """Video through PyAV (``pip install "pysvgwriter[video]"``): MP4, MOV, M4V, MKV and WebM written, every format read.

    It runs only when ``av`` imports; svgwriter does not depend on it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.video.backends.pyav.supports("write .mp4"), svg.video.backends.pyav.supports("write .gif")
    (True, False)
    """

    name = PYAV
    title = "PyAV"
    writes = frozenset(PYAV_CODECS)
    reads = frozenset({ANY_SUFFIX})

    def usable(self, need: str | None = None) -> bool:
        return importlib.util.find_spec(PYAV_MODULE) is not None

    def check(self, need: str) -> None:
        _av()

    def write(self, frames: Iterable[Frame], path: Path, fps: float) -> Path:
        av = _av()
        stream_of = iter(frames)
        first = next(stream_of, None)
        if first is None:
            raise ValueError("no frames to encode")
        suffix = path.suffix.lower()
        codec = _codec(av, suffix)
        pixels = frame_rgba(first)
        alpha = codec.startswith("libvpx-vp9") and bool((pixels[..., 3] < OPAQUE).any())
        rows, columns = first.height + first.height % 2, first.width + first.width % 2
        with av.open(str(path), mode="w") as container:
            video = container.add_stream(codec, rate=Fraction(fps).limit_denominator(FPS_DENOMINATOR))
            context = video.codec_context
            context.width, context.height = columns, rows
            context.pix_fmt = PYAV_ALPHA_FORMAT if alpha else PYAV_PIXEL_FORMAT
            for index, frame in enumerate(same_size(stream_of, first)):
                self._send(av, container, video, pixels if index == 0 else frame_rgba(frame), rows, columns)
            for packet in video.encode():
                container.mux(packet)
        return path

    @staticmethod
    def _send(av: Any, container: Any, video: Any, rgba: np.ndarray, rows: int, columns: int) -> None:
        picture = av.VideoFrame.from_ndarray(padded(rgba, rows, columns), format=RGBA_FORMAT)
        for packet in video.encode(picture):
            container.mux(packet)

    def read(self, path: Path) -> Source:
        return PyAVSource(path)


class PyAVSource(StreamedSource):
    """A video file PyAV describes on first use and decodes frames from on demand, transparency included."""

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = path
        self._known: tuple[int, int, float, int] | None = None

    def _described(self) -> tuple[int, int, float, int]:
        if self._known is None:
            with _av().open(str(self.path)) as container:
                if not container.streams.video:
                    raise ValueError(f"no video stream in {str(self.path)!r}")
                video = container.streams.video[0]
                rate = video.average_rate or video.guessed_rate
                fps = float(rate) if rate else DEFAULT_SOURCE_FPS
                count = int(video.frames or 0)
                if not count and video.duration is not None and video.time_base is not None:
                    count = round(float(video.duration * video.time_base) * fps)
                if not count:
                    count = sum(1 for _ in container.decode(video))
                self._known = (int(video.codec_context.width), int(video.codec_context.height), fps, count)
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

    def stream(self, start: int, count: int) -> Iterator[np.ndarray]:
        import numpy as np

        fps = self.fps
        av = _av()
        with av.open(str(self.path)) as container:
            video = container.streams.video[0]
            if start and video.time_base is not None:
                container.seek(int(start / fps / video.time_base), stream=video, backward=True, any_frame=False)
            given = 0
            for index, picture in enumerate(_pictures(av, container, video)):
                shown = round(picture.time * fps) if picture.time is not None else index
                if shown < start:
                    continue
                rgba = picture.to_ndarray(format=RGBA_FORMAT)
                yield np.ascontiguousarray(rgba.reshape(rgba.shape[0], rgba.shape[1], CHANNELS))
                given += 1
                if given == count:
                    return
