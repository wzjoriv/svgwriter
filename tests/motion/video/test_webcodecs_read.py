"""Footage in the browser: files taken apart in Python and decoded by WebCodecs, against stand-ins for the page."""

from __future__ import annotations

import asyncio
import types
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._codecs._chunks import VideoChunk
from svgwriter._internal._codecs._mp4 import mux_mp4, vp9_configuration
from svgwriter._internal._codecs._webm import mux_webm
from svgwriter.motion.video._webcodecs_js import JsWebDecoders
from svgwriter.motion.video._webcodecs_read import WebCodecsSource, install_decoders, web_decoders

from .web_codecs import FakeBytes

FPS = 10
WIDTH, HEIGHT = 6, 4
FRAME = 100_000


def _picture(chunk_data: bytes) -> np.ndarray:
    """What the stand-in decoders show for a chunk: every channel set to its first byte."""
    return np.full((HEIGHT, WIDTH, 4), chunk_data[0], np.uint8)


class FakeDecoder:
    def __init__(self, decoders: FakeDecoders, config: Mapping[str, Any]) -> None:
        self.decoders, self.config = decoders, dict(config)
        self.chunks: list[VideoChunk] = []
        self.closed = False

    def decode(self, chunk: VideoChunk) -> None:
        assert self.chunks or chunk.key, "a group of pictures starts with a key frame"
        self.chunks.append(chunk)

    async def flush(self) -> list[tuple[int, np.ndarray]]:
        await asyncio.sleep(0)
        if self.decoders.fail:
            raise RuntimeError(self.decoders.fail)
        return [(chunk.timestamp, _picture(chunk.data)) for chunk in reversed(self.chunks)]

    def close(self) -> None:
        self.closed = True


class FakeDecoders:
    def __init__(self, *supported: str) -> None:
        self.supported = supported or ("vp8", "vp09", "avc1")
        self.made: list[FakeDecoder] = []
        self.fail: str | None = None

    async def supports(self, config: Mapping[str, Any]) -> bool:
        return config["codec"].startswith(self.supported)

    def decoder(self, config: Mapping[str, Any]) -> FakeDecoder:
        self.made.append(FakeDecoder(self, config))
        return self.made[-1]


@pytest.fixture
def decoders() -> Iterator[FakeDecoders]:
    found = FakeDecoders()
    install_decoders(found)
    yield found
    install_decoders(None)


def _chunks(count: int = 7, every: int = 3) -> list[VideoChunk]:
    return [VideoChunk(bytes([10 * (index + 1)]) * 4, index % every == 0, index * FRAME, FRAME)
            for index in range(count)]


@pytest.fixture
def clip(tmp_path: Path) -> Path:
    path = tmp_path / "clip.webm"
    path.write_bytes(mux_webm(_chunks(), "vp8", WIDTH, HEIGHT, FPS))
    return path


class TestSource:
    def test_frames_decode_one_group_at_a_time(self, decoders: FakeDecoders, clip: Path) -> None:
        source = WebCodecsSource(clip)
        assert (source.width, source.height, source.fps, source.count) == (WIDTH, HEIGHT, FPS, 7)
        assert source.frame(4)[0, 0, 0] == 50 and source.frame(5)[0, 0, 0] == 60
        assert len(decoders.made) == 1 and [chunk.data[0] for chunk in decoders.made[0].chunks] == [40, 50, 60]
        assert decoders.made[0].closed and decoders.made[0].config == {"codec": "vp8", "codedWidth": WIDTH,
                                                                       "codedHeight": HEIGHT}
        assert [int(rgba[0, 0, 0]) for rgba in source.stream(0, 7)] == [10, 20, 30, 40, 50, 60, 70]
        assert len(decoders.made) == 4

    def test_frames_async(self, decoders: FakeDecoders, clip: Path) -> None:
        found = asyncio.run(WebCodecsSource(clip).frames_async(2, 3))
        assert [int(rgba[0, 0, 0]) for rgba in found] == [30, 40, 50] and len(decoders.made) == 2

    def test_h264_in_mp4_hands_on_its_description(self, decoders: FakeDecoders, tmp_path: Path) -> None:
        path = tmp_path / "clip.mp4"
        record = bytes([1, 0x42, 0xC0, 0x0A, 0xFF, 0xE1, 0, 0, 1, 0, 0])
        path.write_bytes(mux_mp4(_chunks(4), "avc", record, WIDTH, HEIGHT))
        source = WebCodecsSource(path)
        assert source.frame(3)[0, 0, 0] == 40
        assert decoders.made[0].config["codec"] == "avc1.42C00A" and decoders.made[0].config["description"] == record

    def test_what_the_decoder_cannot_take(self, clip: Path) -> None:
        source = WebCodecsSource(clip, FakeDecoders("avc1"))
        with pytest.raises(RuntimeError, match="VideoDecoder cannot decode vp8"):
            source.frame(0)

    def test_a_failing_decoder(self, decoders: FakeDecoders, clip: Path) -> None:
        decoders.fail = "bad data"
        with pytest.raises(RuntimeError, match="bad data"):
            WebCodecsSource(clip).frame(0)
        assert decoders.made[0].closed

    def test_out_of_range(self, decoders: FakeDecoders, clip: Path) -> None:
        with pytest.raises(IndexError, match="7 frames, not frame 7"):
            WebCodecsSource(clip).frame(7)

    def test_no_decoder_here(self, clip: Path) -> None:
        assert web_decoders() is None
        with pytest.raises(RuntimeError, match="needs WebCodecs"):
            WebCodecsSource(clip).frame(0)


class TestFootage:
    def test_footage_reads_through_webcodecs(self, decoders: FakeDecoders, clip: Path) -> None:
        footage = svg.video.Footage(clip, decoder="webcodecs")
        assert len(footage) == 7 and footage.fps == FPS
        assert footage._array(6).shape == (HEIGHT, WIDTH, 4) and isinstance(footage[6], svg.Image)

    def test_in_the_browser_load_async_decodes_everything(self, pyodide, decoders: FakeDecoders,
                                                          clip: Path) -> None:
        footage = svg.video.Footage(clip)
        with pytest.raises(RuntimeError, match=r"footage = await footage.load_async\(\) first"):
            footage._array(0)
        loaded = asyncio.run(footage.load_async())
        assert loaded.path == clip and len(loaded) == 7
        assert [int(rgba[0, 0, 0]) for rgba in loaded._arrays()] == [10, 20, 30, 40, 50, 60, 70]
        made = len(decoders.made)
        assert int(loaded._array(3)[0, 0, 0]) == 40 and len(decoders.made) == made

    def test_with_promise_integration_frames_read_directly(self, pyodide, decoders: FakeDecoders,
                                                           clip: Path) -> None:
        pyodide.promise_integration = True
        assert int(svg.video.Footage(clip)._array(2)[0, 0, 0]) == 30

    def test_a_view_loads_only_its_frames(self, decoders: FakeDecoders, clip: Path) -> None:
        loaded = asyncio.run(svg.video.Footage(clip, decoder="webcodecs")[1:6:2].load_async())
        assert [int(rgba[0, 0, 0]) for rgba in loaded._arrays()] == [20, 40, 60] and loaded.path is None

    def test_in_the_browser_without_a_decoder(self, pyodide, clip: Path) -> None:
        with pytest.raises(svg.errors.FFmpegNotFoundError, match="needs WebCodecs"):
            len(svg.video.Footage(clip))


class FakeVideoDecoder:
    """``VideoDecoder``: each chunk becomes a frame of its first byte, reaching the output callback on flush."""

    made: list[FakeVideoDecoder] = []
    support: tuple[str, ...] = ("vp8", "vp09")

    def __init__(self, init: dict[str, Any]) -> None:
        self.output, self.error = init["output"], init["error"]
        self.queue: list[dict[str, Any]] = []
        self.state = "unconfigured"
        FakeVideoDecoder.made.append(self)

    @classmethod
    def new(cls, init: dict[str, Any]) -> FakeVideoDecoder:
        return cls(init)

    @classmethod
    async def isConfigSupported(cls, config: dict[str, Any]) -> Any:  # noqa: N802 - the JavaScript name
        return types.SimpleNamespace(supported=config["codec"].startswith(cls.support))

    def configure(self, config: dict[str, Any]) -> None:
        self.config, self.state = config, "configured"

    def decode(self, chunk: dict[str, Any]) -> None:
        self.queue.append(chunk)

    async def flush(self) -> None:
        await asyncio.sleep(0)
        for chunk in self.queue:
            frame = types.SimpleNamespace(displayWidth=WIDTH, displayHeight=HEIGHT, timestamp=chunk["timestamp"],
                                          value=chunk["data"].to_bytes()[0], closed=False)
            frame.close = lambda frame=frame: setattr(frame, "closed", True)
            self.output.call(frame)
        self.queue = []

    def close(self) -> None:
        self.state = "closed"


class FakeCanvas:
    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self.drawn: Any = None

    @classmethod
    def new(cls, width: int, height: int) -> FakeCanvas:
        return cls(width, height)

    def getContext(self, kind: str) -> FakeCanvas:  # noqa: N802 - the JavaScript name
        assert kind == "2d"
        return self

    def drawImage(self, frame: Any, x: int, y: int) -> None:  # noqa: N802 - the JavaScript name
        assert not frame.closed
        self.drawn = frame

    def getImageData(self, x: int, y: int, width: int, height: int) -> Any:  # noqa: N802 - the JavaScript name
        return types.SimpleNamespace(data=FakeBytes(bytearray([self.drawn.value]) * (width * height * 4)))


class TestPageAdapter:
    """The adapter over the page's ``VideoDecoder``, against fake JavaScript objects."""

    @pytest.fixture
    def page(self, pyodide) -> Any:
        FakeVideoDecoder.made = []
        pyodide.js.VideoDecoder = FakeVideoDecoder
        pyodide.js.EncodedVideoChunk = types.SimpleNamespace(new=lambda init: init)
        pyodide.js.OffscreenCanvas = FakeCanvas
        pyodide.js.Uint8Array = FakeBytes
        pyodide.js.ArrayBuffer = types.SimpleNamespace(isView=lambda value: isinstance(value, FakeBytes))
        return pyodide.js

    def test_the_page_decoder_is_found_in_the_browser(self, page) -> None:
        assert isinstance(web_decoders(), JsWebDecoders)

    def test_chunks_cross_and_pictures_come_back(self, page, tmp_path: Path) -> None:
        path = tmp_path / "clip.mp4"
        path.write_bytes(mux_mp4(_chunks(4), "vp9", vp9_configuration(0, 10), WIDTH, HEIGHT))
        found = asyncio.run(WebCodecsSource(path).frames_async(0, 4))
        assert [int(rgba[0, 0, 0]) for rgba in found] == [10, 20, 30, 40]
        decoder = FakeVideoDecoder.made[0]
        assert decoder.config["codec"] == "vp09.00.10.08" and decoder.state == "closed"

    def test_the_description_crosses_as_bytes(self, page) -> None:
        config = JsWebDecoders(page)._config({"codec": "avc1.42C00A", "description": b"\x01abc"})
        assert isinstance(config["description"], FakeBytes) and config["description"].to_bytes() == b"\x01abc"

    def test_unsupported_codecs(self, page, tmp_path: Path) -> None:
        path = tmp_path / "clip.mp4"
        record = bytes([1, 0x42, 0xC0, 0x0A, 0xFF, 0xE1, 0, 0, 1, 0, 0])
        path.write_bytes(mux_mp4(_chunks(2), "avc", record, WIDTH, HEIGHT))
        with pytest.raises(RuntimeError, match="cannot decode avc1"):
            asyncio.run(WebCodecsSource(path).frames_async(0, 1))

    def test_decoder_errors_are_reported(self, page, clip: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        async def failing(self: FakeVideoDecoder) -> None:
            self.error.call(types.SimpleNamespace(message="corrupt frame"))
            raise RuntimeError("EncodingError")

        monkeypatch.setattr(FakeVideoDecoder, "flush", failing)
        with pytest.raises(RuntimeError, match="video decoder failed: corrupt frame"):
            asyncio.run(WebCodecsSource(clip).frames_async(0, 1))
