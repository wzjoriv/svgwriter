"""A video saved in SVG plays in a real browser, through its filter, over its poster.

Skipped unless ``playwright``, ffmpeg and a Chromium-family browser (Chromium, then Edge) are available.
"""

from __future__ import annotations

import io
import shutil

import numpy as np
import pytest

import svgwriter as svg

pytestmark = [pytest.mark.slow, pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")]

sync_api = pytest.importorskip("playwright.sync_api")
PIL = pytest.importorskip("PIL.Image")

BLUE = (0.1, 0.5, 0.9)
RED = svg.FeColorMatrix(type="matrix", values="0 0 0 0 1  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0")


def _launch(playwright):
    errors = []
    for channel in ("chromium", "msedge"):
        try:
            return playwright.chromium.launch(channel=channel, headless=True)
        except Exception as error:  # noqa: BLE001
            errors.append(str(error))
    pytest.skip("no Chromium-family browser available: " + "; ".join(e.splitlines()[0] for e in errors))


@pytest.mark.parametrize("suffix", [".webm", ".mp4"])
@pytest.mark.parametrize("filtered", [False, True])
def test_video_plays_over_its_poster(tmp_path, suffix: str, filtered: bool) -> None:
    svg.Footage.from_array(np.ones((12, 32, 64, 3)) * np.array(BLUE), fps=6).save(tmp_path / f"blue{suffix}")
    doc = svg.Document(100, 50)
    doc.rect(0, 0, 100, 50, fill="white")
    video = doc.video(tmp_path / f"blue{suffix}", 10, 10, 64, 32,
                      src=f"blue{suffix}", **({"filter": doc.filter(RED)} if filtered else {}))
    video.attributes["xlink:href"] = svg.Image(np.full((32, 64, 3), 0.3)).pixels
    doc.save(tmp_path / "page.svg")
    with sync_api.sync_playwright() as p:
        browser = _launch(p)
        try:
            page = browser.new_page(viewport={"width": 100, "height": 50})
            page.goto((tmp_path / "page.svg").as_uri())
            page.wait_for_function("() => document.querySelector('video')?.readyState >= 2", timeout=10000)
            page.wait_for_timeout(200)
            pixel = PIL.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel((40, 25))
        finally:
            browser.close()
    expected = (255 if filtered else 26, 128, 230)
    assert all(abs(got - want) <= 24 for got, want in zip(pixel, expected, strict=True)), pixel
