"""Video backends: the automatic order, choosing per call and per session, settings, and the old keywords."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import FFmpegNotFoundError
from svgwriter.motion.video import _pyav
from svgwriter.motion.video._backends import VIDEO_BACKENDS, decoder_for, encoder_for, encoder_waits
from svgwriter.motion.video._ffmpeg import FFmpegVideo
from svgwriter.motion.video._frames import Frame
from svgwriter.motion.video._write import write_frames
from svgwriter.tools.cli._doctor import doctor_report

FPS = 4
MISSING = svg.video.backends.ffmpeg.configure(executable="no-such-ffmpeg-xyz")
NEW_SPELLING = "(ffmpeg='x') is now encoder=svg.video.backends.ffmpeg.configure(executable='x')"


@pytest.fixture
def bare(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No ffmpeg program and no PyAV: only the built-in writers run."""
    monkeypatch.setenv("SVGWRITER_FFMPEG", str(tmp_path / "missing-ffmpeg"))
    monkeypatch.setattr(_pyav.PyAVVideo, "usable", lambda self, need=None: False)


def _doc() -> svg.Document:
    doc = svg.Document(8, 6)
    doc.rect(0, 0, 8, 6, fill="teal").animate.fade_in(duration=0.5)
    return doc


def _footage() -> svg.video.Footage:
    return svg.video.Footage.from_array(np.zeros((3, 4, 6, 4), np.uint8), fps=FPS)


class Grow(svg.video.Scene):
    width, height, duration, fps = 8, 6, 0.5, FPS

    def build(self, doc: svg.Document) -> None:
        self.dot = doc.circle(4, 3, 1)

    def step(self, seconds: float) -> None:
        self.dot.r = 1 + seconds


@dataclass(frozen=True)
class Tally(svg.video.VideoBackend):
    """Writes the number of frames; registered for a suffix of its own."""

    name = "tally"
    title = "a frame tally"
    writes = frozenset({".tally"})
    start: int = 0

    def write(self, frames: Iterable[Frame], path: Path, fps: float) -> Path:
        path.write_text(str(self.start + sum(1 for _ in frames)), encoding="utf-8")
        return path


class TestOrder:
    def test_the_built_in_backends_and_their_order(self) -> None:
        assert svg.video.backends.order == ["ffmpeg", "pyav", "webcodecs", "builtin"]
        assert svg.registry.video_backend is VIDEO_BACKENDS
        assert svg.video.backends.builtin.title == "the built-in writers"
        assert isinstance(svg.video.backends.ffmpeg, svg.video.VideoBackend)

    def test_what_each_handles(self) -> None:
        backends = svg.video.backends
        assert backends.ffmpeg.supports("write .mkv") and backends.ffmpeg.supports("read .avi")
        assert backends.pyav.supports("write .webm") and not backends.pyav.supports("write .gif")
        assert backends.webcodecs.supports("read .mov") and not backends.webcodecs.supports("write .mkv")
        assert backends.builtin.supports("write .apng") and not backends.builtin.supports("read .gif")

    @pytest.mark.ffmpeg
    def test_ffmpeg_comes_first_when_it_is_here(self) -> None:
        assert encoder_for(Path("a.mp4")).name == "ffmpeg" and encoder_for(Path("a.gif")).name == "ffmpeg"
        assert decoder_for(Path("a.webm")).name == "ffmpeg"

    def test_without_ffmpeg_the_built_in_writers_still_work(self, bare: None, tmp_path: Path) -> None:
        assert encoder_for(Path("a.gif")).name == "builtin"
        footage = _doc().to_video(fps=FPS, format="gif", cache=False)
        assert footage.path is not None and footage.path.read_bytes()[:6] == b"GIF89a"

    def test_without_any_writer_nothing_is_drawn(self, bare: None) -> None:
        drawn: list[float] = []

        def renderer(document: svg.Document, seconds: float) -> np.ndarray:
            drawn.append(seconds)
            return np.zeros((6, 8, 4), np.uint8)

        with pytest.raises(FFmpegNotFoundError, match="Nothing was rendered"):
            _doc().to_video(fps=FPS, renderer=renderer, cache=False)
        assert drawn == []

    def test_a_backend_naming_a_suffix_comes_before_one_taking_any(self, tmp_path: Path) -> None:
        VIDEO_BACKENDS.register(Tally())
        try:
            assert svg.video.backends.order[-1] == "tally"
            assert encoder_for(Path("a.tally")).name == "tally"
            assert _footage().save(tmp_path / "clip.tally").read_text(encoding="utf-8") == "3"
        finally:
            VIDEO_BACKENDS.unregister("tally")


class TestChoosing:
    def test_per_call(self, tmp_path: Path) -> None:
        assert _footage().save(tmp_path / "a.tally", encoder=Tally(start=10)).read_text(encoding="utf-8") == "13"
        footage = _doc().to_video(fps=FPS, format="apng", encoder="builtin", cache=False)
        assert footage.path is not None and footage.path.read_bytes()[:4] == b"\x89PNG"

    def test_a_chosen_backend_must_handle_the_file(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match=r"'builtin' video backend .* cannot write \.mp4; "
                                             r"'ffmpeg', 'pyav' or 'webcodecs' can$"):
            _doc().to_video(fps=FPS, encoder="builtin", cache=False)
        with pytest.raises(ValueError, match="cannot read .mp4"):
            (tmp_path / "clip.mp4").write_bytes(b"")
            len(svg.video.Footage(tmp_path / "clip.mp4", decoder="builtin"))

    def test_unknown_names_suggest(self) -> None:
        with pytest.raises(svg.errors.UnknownNameError, match="did you mean 'builtin'"):
            _doc().to_video(fps=FPS, format="gif", encoder="biultin", cache=False)

    def test_session_setting(self, tmp_path: Path) -> None:
        with svg.video.backends.use("builtin"):
            assert svg.video.backends.chosen == "builtin" and encoder_for(Path("a.gif")).name == "builtin"
            with pytest.raises(ValueError, match="cannot write .webm"):
                encoder_for(Path("a.webm"))
        assert svg.video.backends.chosen is None
        svg.video.backends.use(Tally(start=1))
        try:
            assert _footage().save(tmp_path / "b.tally").read_text(encoding="utf-8") == "4"
        finally:
            svg.video.backends.use(None)

    def test_a_chosen_ffmpeg_that_is_missing_fails_before_drawing(self) -> None:
        with pytest.raises(FFmpegNotFoundError):
            encoder_for(Path("a.gif"), MISSING)
        with pytest.raises(FFmpegNotFoundError):
            write_frames(list, "a.mp4", FPS, encoder=MISSING)
        assert not encoder_waits(".mp4", MISSING)

    def test_the_cache_tells_backends_apart(self, bare: None) -> None:
        first = _doc().to_video(fps=FPS, format="gif")
        second = _doc().to_video(fps=FPS, format="gif", encoder="builtin")
        assert first.path != second.path


class TestSettings:
    def test_configure_copies(self) -> None:
        ffmpeg = svg.video.backends.ffmpeg
        assert isinstance(ffmpeg, FFmpegVideo)
        custom = ffmpeg.configure(executable="/opt/ffmpeg")
        assert custom.executable == "/opt/ffmpeg" and ffmpeg.executable is None and custom.name == "ffmpeg"
        assert ffmpeg.configure() is ffmpeg

    def test_unknown_settings(self) -> None:
        with pytest.raises(TypeError, match="'ffmpeg' video backend has no setting 'path'; its settings are executable"):
            svg.video.backends.ffmpeg.configure(path="x")
        with pytest.raises(TypeError, match="'builtin' video backend has no setting 'fast'; it has no settings"):
            svg.video.backends.builtin.configure(fast=True)

    def test_the_ffmpeg_environment_variable_still_names_the_program(self, monkeypatch: pytest.MonkeyPatch,
                                                                     tmp_path: Path) -> None:
        monkeypatch.setenv("SVGWRITER_FFMPEG", str(tmp_path / "missing-ffmpeg"))
        assert not svg.video.backends.ffmpeg.usable()


class TestOldKeywords:
    @pytest.mark.parametrize("call", [
        lambda: _doc().to_video(ffmpeg="x"),  # pyright: ignore[reportCallIssue]
        lambda: Grow().to_video(ffmpeg="x"),  # pyright: ignore[reportCallIssue]
        lambda: Grow().save("grow.mp4", ffmpeg="x"),  # pyright: ignore[reportCallIssue]
        lambda: asyncio.run(Grow().save_async("grow.mp4", ffmpeg="x")),  # pyright: ignore[reportCallIssue]
        lambda: _footage().save("clip.mp4", ffmpeg="x"),  # pyright: ignore[reportCallIssue]
        lambda: svg.sweep(lambda width: svg.rect(0, 0, width, 4), width=(1, 9), duration=1, fps=2).save(
            "sweep.mp4", ffmpeg="x"),  # pyright: ignore[reportCallIssue]
        lambda: write_frames(list, "a.mp4", FPS, ffmpeg="x"),  # pyright: ignore[reportCallIssue]
    ], ids=["Document.to_video", "Scene.to_video", "Scene.save", "Scene.save_async", "Footage.save",
            "Sweep.save", "write_frames"])
    def test_ffmpeg_names_the_encoder_spelling(self, call) -> None:
        with pytest.raises(TypeError, match=re.escape(NEW_SPELLING) + "$"):
            call()

    def test_footage_names_the_decoder_spelling(self) -> None:
        with pytest.raises(TypeError, match=r"^Footage\(ffmpeg='x'\) is now decoder=svg\.video\.backends\.ffmpeg\.configure"):
            svg.video.Footage("clip.mp4", ffmpeg="x")  # pyright: ignore[reportCallIssue]

    def test_saving_a_video_file(self, tmp_path: Path) -> None:
        with pytest.raises(TypeError, match=r"^video\(ffmpeg='x'\) is now encoder="):
            _doc().save(tmp_path / "a.mp4", ffmpeg="x")


def test_the_doctor_lists_the_video_backends(bare: None) -> None:
    video = next(kind for kind in doctor_report()["backends"] if kind["capability"] == "video")
    assert video["registry"] == "svg.registry.video_backend" and video["chosen"] is None
    assert [entry["name"] for entry in video["backends"]] == ["ffmpeg", "pyav", "webcodecs", "builtin"]
    assert [entry["ready"] for entry in video["backends"]] == [False, False, False, True]
    assert video["active"] == "builtin"
