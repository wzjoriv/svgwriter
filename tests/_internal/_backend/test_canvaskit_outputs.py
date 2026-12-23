from __future__ import annotations

import asyncio

import numpy as np

import svgwriter as svg
from svgwriter._internal._backend import select
from svgwriter.motion.video._webcodecs import encode_web_video

from .._codecs.bitstreams import apng_frames

FPS = 8.0
MEAN_LIMIT = 0.5


def _moving() -> svg.Document:
    doc = svg.Document(48, 32)
    doc.rect(0, 0, 48, 32, fill="white")
    dot = doc.circle(8, 16, 6, fill="tomato", stroke="navy", stroke_width=2)
    dot.animate.translate(32, 0, duration=0.5)
    doc.rect(4, 4, 10, 6, fill="teal").animate.fade_in(duration=0.5)
    return doc


def _pixels(png: bytes) -> np.ndarray:
    return svg.Pixels.decode(png).rgba().astype(np.float64) * 255


def test_animated_png_frames_through_canvaskit_match_skia(canvaskit: object) -> None:
    ours = apng_frames(_moving().export("png", animate=True, fps=FPS))
    select("skia")
    theirs = apng_frames(_moving().export("png", animate=True, fps=FPS))
    assert len(ours) == len(theirs) == 4
    for mine, reference in zip(ours, theirs, strict=True):
        assert np.abs(_pixels(mine) - _pixels(reference)).mean() < MEAN_LIMIT


def _gif() -> bytes:
    data = _moving().export("gif", fps=FPS)
    assert isinstance(data, bytes)
    return data


def test_animated_gif_through_canvaskit_has_every_frame(canvaskit: object) -> None:
    data = _gif()
    select("skia")
    reference = _gif()
    assert data[:6] == b"GIF89a" and data.count(b"\x21\xf9\x04") == reference.count(b"\x21\xf9\x04") == 4


def test_video_frames_drawn_through_canvaskit_reach_the_web_encoder(canvaskit: object) -> None:
    from tests.motion.video.web_codecs import FakeCodecs

    found = FakeCodecs()
    frames = svg.video.frames(_moving(), fps=FPS, duration=0.5, renderer="raster")
    data = asyncio.run(encode_web_video(frames, "webm", FPS, found))
    assert len(found.encoders[0].frames) == 4 and data[:4] == bytes.fromhex("1a45dfa3")
