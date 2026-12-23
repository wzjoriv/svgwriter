from __future__ import annotations

import asyncio
import struct
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.motion.video import _webcodecs
from svgwriter.motion.video._backends import encoder_waits
from svgwriter.motion.video._frames import to_frame
from svgwriter.motion.video._webcodecs import encode_web_video, plans
from svgwriter.motion.video._webcodecs_js import JsWebCodecs
from svgwriter.motion.video._write import write_frames, write_frames_async

from .web_codecs import FakeCodecs, FakeVideoEncoder, FfmpegCodecs, page

FPS = 10.0


@pytest.fixture
def codecs() -> Iterator[FakeCodecs]:
    """A WebCodecs stand-in in use, as if the page had a VideoEncoder."""
    found = FakeCodecs()
    _webcodecs.install(found)
    yield found
    _webcodecs.install(None)


def _frames(count: int = 4, width: int = 6, height: int = 4, alpha: int = 255) -> list:
    made = []
    for index in range(count):
        rgba = np.zeros((height, width, 4), np.uint8)
        rgba[..., 0] = (40 * index) % 256
        rgba[..., 3] = alpha
        made.append(to_frame(index, index / FPS, rgba))
    return made


def _encode(frames: list, container: str, found: _webcodecs.WebCodecs | None) -> bytes:
    return asyncio.run(encode_web_video(frames, container, FPS, found))


def _animated() -> svg.Document:
    doc = svg.Document(20, 10)
    doc.rect(0, 0, 5, 5, fill="tomato").animate.fade_in(duration=0.5)
    return doc


class TestPlans:
    def test_h264_takes_the_lowest_level_that_fits(self) -> None:
        assert [plan.name for plan in plans("mp4", 1920, 1080, 30)][:3] == ["avc1.640028", "avc1.4D0028", "avc1.42E028"]
        assert plans("mp4", 16, 16, 10)[0].name == "avc1.64000A"
        assert plans("mov", 8000, 8000, 60)[0].level == 62

    def test_webm_tries_vp9_then_vp8(self) -> None:
        assert [plan.name for plan in plans("webm", 1280, 720, 30)] == ["vp09.00.31.08", "vp8"]


class TestEncoding:
    def test_webm_frames_times_and_key_frames(self) -> None:
        found = FakeCodecs()
        data = _encode(_frames(25), "webm", found)
        record = found.encoders[0]
        assert record.config["codec"] == "vp09.00.10.08" and record.config["alpha"] == "discard"
        assert [frame[1] for frame in record.frames[:3]] == [0, 100_000, 200_000]
        assert [index for index, frame in enumerate(record.frames) if frame[3]] == [0, 20]
        assert record.closed and data.count(bytes.fromhex("1f43b675")) == 2 and b"V_VP9" in data

    def test_transparent_first_frame_keeps_alpha_where_the_encoder_can(self) -> None:
        found = FakeCodecs()
        data = _encode(_frames(2, alpha=100), "webm", found)
        assert found.encoders[0].config["alpha"] == "keep" and bytes.fromhex("75a1") in data
        plain = FakeCodecs(alpha=False)
        assert bytes.fromhex("75a1") not in _encode(_frames(2, alpha=100), "webm", plain)
        assert plain.encoders[0].config["alpha"] == "discard"

    def test_mp4_pads_odd_sides_and_keeps_the_description(self) -> None:
        found = FakeCodecs()
        data = _encode(_frames(3, width=5, height=3), "mp4", found)
        record = found.encoders[0]
        assert (record.config["width"], record.config["height"]) == (6, 4) and record.config["avc"] == {"format": "avc"}
        assert {frame[0] for frame in record.frames} == {(4, 6, 4)}
        header = data[data.index(b"tkhd") + 4:]
        assert struct.unpack(">II", header[76:84]) == (6 << 16, 4 << 16)
        assert b"avcC" + b"\x01avcC" in data

    def test_mp4_falls_back_to_vp9_and_says_what_it_tried(self) -> None:
        data = _encode(_frames(2), "mp4", FakeCodecs("vp09"))
        assert b"vp09" in data and b"vpcC" in data
        with pytest.raises(RuntimeError, match=r"cannot encode 6x4 mov video \(tried avc1.64000A.*save .webm"):
            _encode(_frames(2), "mov", FakeCodecs("vp8"))

    def test_h264_without_a_description_is_an_error(self) -> None:
        with pytest.raises(RuntimeError, match="no decoder description"):
            _encode(_frames(2), "mp4", FakeCodecs(description=None))

    def test_rendering_waits_while_the_encoder_is_behind(self, monkeypatch: pytest.MonkeyPatch) -> None:
        pauses = []

        async def pause(seconds: float) -> None:
            pauses.append(seconds)

        monkeypatch.setattr(_webcodecs.asyncio, "sleep", pause)
        _encode(_frames(2), "webm", FakeCodecs(queue=(20, 20, 0)))
        assert pauses.count(_webcodecs.QUEUE_PAUSE) == 2

    def test_bad_frames(self) -> None:
        with pytest.raises(ValueError, match="no frames"):
            _encode([], "webm", FakeCodecs())
        mixed = [*_frames(1), *_frames(1, width=8)]
        with pytest.raises(ValueError, match="frame 0 is 8x4"):
            _encode(mixed, "webm", FakeCodecs())
        with pytest.raises(RuntimeError, match="needs WebCodecs"):
            _encode(_frames(1), "webm", None)


@pytest.mark.ffmpeg
class TestRealEncoding:
    """Frames drawn by svgwriter, encoded for real, come back from the file ffmpeg reads."""

    @pytest.mark.parametrize("container", ["webm", "mp4", "mov"])
    def test_document_frames(self, tmp_path: Path, container: str) -> None:
        from tests._internal._codecs import bitstreams

        frames = list(svg.video.frames(_animated(), fps=FPS, duration=0.5, renderer="raster"))
        target = tmp_path / f"clip.{container}"
        target.write_bytes(_encode(frames, container, FfmpegCodecs()))
        found = bitstreams.probe(str(target))
        assert int(found["streams"][0]["nb_read_frames"]) == len(frames)


class TestPageAdapter:
    """The adapter over the page's ``VideoEncoder``, against fake JavaScript objects."""

    def test_frames_cross_as_rgba_and_chunks_come_back(self, pyodide) -> None:
        page(pyodide.js)
        data = _encode(_frames(3), "mp4", JsWebCodecs(pyodide.js))
        encoder = FakeVideoEncoder.made[0]
        assert encoder.config["codec"] == "avc1.64000A" and encoder.state == "closed"
        sent, init, options = encoder.frames[1]
        assert init == {"format": "RGBA", "codedWidth": 6, "codedHeight": 4, "timestamp": 100_000,
                        "duration": 100_000} and options == {"keyFrame": False}
        assert len(sent) == 6 * 4 * 4 and sent[0] == 40
        assert b"\x01avcC" in data

    def test_an_encoder_error_is_reported(self, pyodide) -> None:
        page(pyodide.js)
        FakeVideoEncoder.fail = "codec went away"
        with pytest.raises(RuntimeError, match="video encoder failed: codec went away"):
            _encode(_frames(2), "webm", JsWebCodecs(pyodide.js))
        assert FakeVideoEncoder.made[0].state == "closed"

    def test_the_page_encoder_is_found_only_in_the_browser(self, pyodide) -> None:
        assert _webcodecs.web_codecs() is None
        page(pyodide.js)
        assert isinstance(_webcodecs.web_codecs(), JsWebCodecs)


class TestSaving:
    """Saving video in the browser goes through WebCodecs; on desktop ffmpeg stays the writer."""

    @pytest.mark.ffmpeg
    def test_ffmpeg_stays_the_writer_when_it_is_there(self, codecs: FakeCodecs) -> None:
        missing = svg.video.backends.ffmpeg.configure(executable="no-such-ffmpeg")
        assert not encoder_waits(".webm") and not encoder_waits(".webm", missing)
        assert not encoder_waits(".gif") and encoder_waits(".webm", "webcodecs")

    def test_sync_save_needs_promise_integration_and_draws_nothing_first(self, pyodide, codecs, tmp_path) -> None:
        drawn = []

        def renderer(document, seconds):
            drawn.append(seconds)
            return np.zeros((4, 4, 4), np.uint8)

        with pytest.raises(RuntimeError, match="encoding .webm video waits on the browser.*save_async"):
            _animated().save(tmp_path / "clip.webm", fps=FPS, renderer=renderer, cache=False)
        assert not drawn
        pyodide.promise_integration = True
        target = _animated().save(tmp_path / "clip.webm", fps=FPS, renderer=renderer, cache=False)
        assert target.read_bytes()[:4] == bytes.fromhex("1a45dfa3") and len(drawn) == 5

    def test_save_async_awaits_the_encoder(self, pyodide, codecs, tmp_path) -> None:
        target = asyncio.run(_animated().save_async(tmp_path / "clip.mp4", fps=FPS))
        assert target == tmp_path / "clip.mp4" and b"ftypisom" in target.read_bytes()[:12]
        assert len(codecs.encoders[0].frames) == 5

    def test_scene_save_async(self, pyodide, codecs, tmp_path) -> None:
        class Grow(svg.video.Scene):
            width, height, duration, fps = 8, 6, 0.3, FPS

            def build(self, doc):
                self.dot = doc.circle(4, 3, 1)

            def step(self, seconds):
                self.dot.r = 1 + seconds

        target = asyncio.run(Grow().save_async(tmp_path / "grow.webm"))
        assert target.read_bytes()[:4] == bytes.fromhex("1a45dfa3") and len(codecs.encoders[0].frames) == 3

    @pytest.mark.parametrize(("suffix", "magic"), [(".gif", b"GIF89a"), (".apng", b"\x89PNG")])
    def test_animated_images_need_no_encoder(self, pyodide, tmp_path, suffix: str, magic: bytes) -> None:
        footage = _animated().to_video(fps=FPS, format=suffix, cache=False)
        assert footage.path is not None
        assert footage.path.read_bytes().startswith(magic)
        assert b"acTL" in footage.path.read_bytes() or suffix == ".gif"

    def test_numbered_frames_need_no_encoder(self, pyodide, tmp_path) -> None:
        made = [to_frame(index, index / FPS, np.full((2, 2, 4), 9 * index, np.uint8)) for index in range(3)]
        pattern = write_frames(lambda: made, tmp_path / "step.png", FPS)
        assert pattern.name == "step_%04d.png"
        assert sorted(path.name for path in tmp_path.glob("step_*.png")) == ["step_0000.png", "step_0001.png",
                                                                             "step_0002.png"]

    def test_no_web_codecs_says_what_works(self, pyodide, tmp_path) -> None:
        with pytest.raises(svg.errors.FFmpegNotFoundError, match="needs WebCodecs.*not available in Pyodide.*GIF, APNG"):
            _animated().save(tmp_path / "clip.webm", fps=FPS)

    def test_write_frames_async_off_the_browser_runs_on_a_thread(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv("SVGWRITER_FFMPEG", str(tmp_path / "missing-ffmpeg"))
        made = [to_frame(index, index / FPS, np.full((2, 2, 4), 9 * index, np.uint8)) for index in range(2)]
        target = asyncio.run(write_frames_async(lambda: made, tmp_path / "clip.apng", FPS))
        assert b"acTL" in target.read_bytes()
