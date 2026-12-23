"""The PyAV video backend, against a stand-in ``av`` module (svgwriter does not depend on PyAV)."""

from __future__ import annotations

import importlib.machinery
import io
import sys
import types
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.motion.video._backends import decoder_for, encoder_for

FPS = 5


class FakeStream:
    def __init__(self, codec: str, rate: Fraction) -> None:
        self.codec, self.rate = codec, rate
        self.width = self.height = 0
        self.pix_fmt = ""
        self.pictures: list[np.ndarray] = []
        self.codec_context = self

    def encode(self, frame: Any = None) -> list[Any]:
        if frame is None:
            return ["end"]
        self.pictures.append(frame.array)
        return [len(self.pictures)]


class FakePicture:
    def __init__(self, array: np.ndarray, time: float | None) -> None:
        self.array, self.time = array, time

    @classmethod
    def from_ndarray(cls, array: np.ndarray, format: str) -> FakePicture:  # noqa: A002 - PyAV's name
        assert format == "rgba" and array.flags.c_contiguous
        return cls(array.copy(), None)

    def to_ndarray(self, format: str) -> np.ndarray:  # noqa: A002 - PyAV's name
        assert format == "rgba"
        return self.array


class FakeContainer:
    def __init__(self, av: types.ModuleType, path: str, mode: str) -> None:
        self.av, self.path, self.mode = av, path, mode
        self.streams = types.SimpleNamespace(video=[])
        self.muxed: list[Any] = []
        self.seeks: list[int] = []
        if mode == "r":
            pictures = np.load(io.BytesIO(Path(path).read_bytes()))
            self.pictures = pictures
            context = types.SimpleNamespace(name="h264", width=pictures.shape[2], height=pictures.shape[1])
            stream = types.SimpleNamespace(average_rate=Fraction(FPS), guessed_rate=None, frames=0,
                                           duration=len(pictures) * 10, time_base=Fraction(1, 10 * FPS),
                                           metadata={}, codec_context=context)
            self.streams.video.append(stream)

    def __enter__(self) -> FakeContainer:
        return self

    def __exit__(self, *exc: object) -> None:
        if self.mode == "w":
            video = self.streams.video[0]
            self.av.written.append(video)
            Path(self.path).write_bytes(_saved(np.stack(video.pictures)))

    def add_stream(self, codec: str, rate: Fraction) -> FakeStream:
        stream = FakeStream(codec, rate)
        self.streams.video.append(stream)
        return stream

    def mux(self, packet: Any) -> None:
        self.muxed.append(packet)

    def seek(self, offset: int, *, stream: Any, backward: bool, any_frame: bool) -> None:
        self.seeks.append(offset)
        self.av.seeks.append(offset)

    def decode(self, stream: Any) -> Iterator[FakePicture]:
        start = round(self.seeks[-1] * stream.time_base * FPS) if self.seeks else 0
        key = start - start % 2
        for index in range(key, len(self.pictures)):
            yield FakePicture(self.pictures[index], index / FPS)


def _saved(array: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    np.save(buffer, array)
    return buffer.getvalue()


@pytest.fixture
def av(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """A stand-in ``av`` with H.264 and VP9 encoders."""
    module: Any = types.ModuleType("av")
    module.__spec__ = importlib.machinery.ModuleSpec("av", None)
    module.written, module.seeks = [], []
    known = {"h264", "libvpx-vp9"}

    def codec(name: str, mode: str) -> object:
        if name not in known:
            raise ValueError(name)
        return object()

    module.codec = types.SimpleNamespace(Codec=codec)
    module.VideoFrame = FakePicture
    module.open = lambda path, mode="r": FakeContainer(module, path, mode)
    monkeypatch.setitem(sys.modules, "av", module)
    return module


def _frames(count: int = 4, width: int = 5, height: int = 3, alpha: int = 255) -> np.ndarray:
    made = np.zeros((count, height, width, 4), np.uint8)
    made[..., 0] = np.arange(count)[:, None, None] * 40
    made[..., 3] = alpha
    return made


class TestWriting:
    def test_mp4_takes_the_first_encoder_the_build_has(self, av, tmp_path: Path) -> None:
        target = svg.video.Footage.from_array(_frames(), fps=FPS).save(tmp_path / "clip.mp4", encoder="pyav")
        stream = av.written[0]
        assert target == tmp_path / "clip.mp4" and stream.codec == "h264" and stream.rate == FPS
        assert (stream.width, stream.height, stream.pix_fmt) == (6, 4, "yuv420p")
        assert len(stream.pictures) == 4 and stream.pictures[0].shape == (4, 6, 4)
        assert stream.pictures[3][0, 0, 0] == 120

    def test_transparent_webm_keeps_alpha(self, av, tmp_path: Path) -> None:
        svg.video.Footage.from_array(_frames(alpha=128), fps=FPS).save(tmp_path / "clip.webm", encoder="pyav")
        assert av.written[0].codec == "libvpx-vp9" and av.written[0].pix_fmt == "yuva420p"

    def test_ntsc_rates_stay_exact(self, av, tmp_path: Path) -> None:
        svg.video.Footage.from_array(_frames(2), fps=30000 / 1001).save(tmp_path / "clip.mov", encoder="pyav")
        assert av.written[0].rate == Fraction(30000, 1001)

    def test_a_build_without_the_encoders(self, av, tmp_path: Path) -> None:
        av.codec.Codec = lambda name, mode: (_ for _ in ()).throw(ValueError(name))
        with pytest.raises(RuntimeError, match=r"PyAV's FFmpeg has none of the encoders for \.mp4"):
            svg.video.Footage.from_array(_frames(), fps=FPS).save(tmp_path / "clip.mp4", encoder="pyav")

    def test_it_comes_after_ffmpeg(self, av, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("SVGWRITER_FFMPEG", str(tmp_path / "missing-ffmpeg"))
        assert encoder_for(Path("a.mp4")).name == "pyav" and decoder_for(Path("a.mkv")).name == "pyav"
        assert encoder_for(Path("a.gif")).name == "builtin"
        doc = svg.Document(6, 4)
        doc.rect(0, 0, 6, 4, fill="red").animate.fade_in(duration=0.4)
        footage = doc.to_video(fps=FPS, cache=False)
        assert av.written and footage.path is not None and footage.path.suffix == ".mp4"


class TestReading:
    def test_footage_reads_through_pyav(self, av, tmp_path: Path) -> None:
        made = _frames(6)
        path = tmp_path / "clip.mkv"
        path.write_bytes(_saved(made))
        footage = svg.video.Footage(path, decoder="pyav")
        assert (len(footage), footage.width, footage.height, footage.fps) == (6, 5, 3, FPS)
        assert np.array_equal(footage._array(5), made[5])
        assert [int(rgba[0, 0, 0]) for rgba in footage[3:5]._arrays()] == [120, 160]
        assert av.seeks

    def test_without_pyav(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setitem(sys.modules, "av", None)
        (tmp_path / "clip.mkv").write_bytes(b"")
        with pytest.raises(ImportError, match=r"pip install 'pysvgwriter\[video\]'"):
            len(svg.video.Footage(tmp_path / "clip.mkv", decoder="pyav"))
