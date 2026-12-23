"""The PyAV video backend writing and reading real files (the ``av`` package is in the ``video`` extra)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg

pytest.importorskip("av")

FPS = 6
COUNT = 12
WIDTH, HEIGHT = 33, 21
STEP = 20
SAMPLE = (5, 5)
TOLERANCE = 12
HALF_ALPHA = 128


def _frames(alpha: int = 255) -> np.ndarray:
    """A red ramp over a constant green, one step of red per frame."""
    made = np.zeros((COUNT, HEIGHT, WIDTH, 4), np.uint8)
    made[..., 0] = (np.arange(COUNT) * STEP)[:, None, None]
    made[..., 1] = 80
    made[..., 3] = alpha
    return made


def _red(footage: svg.video.Footage, index: int) -> int:
    return int(footage._array(index)[SAMPLE][0])


@pytest.mark.parametrize("suffix", [".mp4", ".mov", ".m4v", ".mkv", ".webm"])
def test_round_trip(tmp_path: Path, suffix: str) -> None:
    path = svg.video.Footage.from_array(_frames(), fps=FPS).save(tmp_path / f"clip{suffix}", encoder="pyav")
    footage = svg.video.Footage(path, decoder="pyav")
    assert (len(footage), footage.fps) == (COUNT, FPS)
    assert (footage.width, footage.height) == (WIDTH + WIDTH % 2, HEIGHT + HEIGHT % 2)
    reds = [_red(footage, index) for index in range(COUNT)]
    assert np.allclose(reds, np.arange(COUNT) * STEP, atol=TOLERANCE), reds


def test_slices_seek_to_their_frames(tmp_path: Path) -> None:
    path = svg.video.Footage.from_array(_frames(), fps=FPS).save(tmp_path / "clip.mp4", encoder="pyav")
    footage = svg.video.Footage(path, decoder="pyav")
    reds = [int(rgba[SAMPLE][0]) for rgba in footage[7:10]._arrays()]
    assert np.allclose(reds, [7 * STEP, 8 * STEP, 9 * STEP], atol=TOLERANCE), reds


def test_transparent_webm_reads_back_transparent(tmp_path: Path) -> None:
    path = svg.video.Footage.from_array(_frames(HALF_ALPHA), fps=FPS).save(tmp_path / "clip.webm", encoder="pyav")
    footage = svg.video.Footage(path, decoder="pyav")
    assert abs(int(footage._array(0)[SAMPLE][3]) - HALF_ALPHA) <= TOLERANCE
    assert abs(int(list(footage[COUNT - 1:]._arrays())[0][SAMPLE][3]) - HALF_ALPHA) <= TOLERANCE


def test_documents_render_through_pyav_without_ffmpeg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SVGWRITER_FFMPEG", str(tmp_path / "missing-ffmpeg"))
    doc = svg.Document(16, 10)
    doc.rect(0, 0, 16, 10, fill="red").animate.fade_in(duration=1)
    footage = doc.to_video(fps=FPS, cache=False)
    assert footage.path is not None and footage.path.suffix == ".mp4" and len(footage) == FPS
    reread = svg.video.Footage(footage.path, decoder="pyav")
    assert int(reread._array(FPS - 1)[SAMPLE][1]) < int(reread._array(0)[SAMPLE][1])
