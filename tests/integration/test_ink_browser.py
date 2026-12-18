"""A saved ink or profile colour paints its sRGB fallback in a real browser, not black.

Skipped unless ``playwright`` and a Chromium-family browser (Chromium, then Edge) are available.
"""

from __future__ import annotations

import base64

import pytest

import svgwriter as svg

pytestmark = pytest.mark.slow

sync_api = pytest.importorskip("playwright.sync_api")

PAINTS = {
    "ink": svg.Color([0, 0.6, 0.9, 0], space="cmyk"),
    "style": None,
    "legacy": "#e57e22 icc-color(press, 0, 0.6, 0.9, 0)",
}


def _launch(playwright):
    errors = []
    for channel in ("chromium", "msedge"):
        try:
            return playwright.chromium.launch(channel=channel, headless=True)
        except Exception as error:  # noqa: BLE001
            errors.append(str(error))
    pytest.skip("no Chromium-family browser available: " + "; ".join(e.splitlines()[0] for e in errors))


def _document(kind: str) -> str:
    doc = svg.Svg(width=20, height=20)
    if kind == "style":
        doc.append(svg.rect(0, 0, 20, 20, style={"fill": PAINTS["ink"]}))
    else:
        doc.append(svg.rect(0, 0, 20, 20, fill=PAINTS[kind]))
    return svg.io.parse(doc.to_string()).to_string() if kind == "legacy" else doc.to_string()


@pytest.mark.parametrize("kind", list(PAINTS))
def test_saved_ink_paints_its_fallback(kind: str) -> None:
    text = _document(kind)
    page_html = ("<body style='margin:0'>" + text.split("?>", 1)[-1]
                 + f"<img src='data:image/svg+xml;base64,{base64.b64encode(text.encode()).decode()}'></body>")
    with sync_api.sync_playwright() as p:
        browser = _launch(p)
        try:
            page = browser.new_page()
            page.set_content(page_html)
            page.wait_for_load_state("load")
            colours = page.evaluate("""() => {
                const out = [];
                const svgEl = document.querySelector('svg rect');
                out.push(getComputedStyle(svgEl).fill);
                const img = document.querySelector('img');
                const canvas = document.createElement('canvas');
                canvas.width = 20; canvas.height = 20;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(img, 0, 0);
                out.push(Array.from(ctx.getImageData(10, 10, 1, 1).data.slice(0, 3)).join(','));
                return out;
            }""")
        finally:
            browser.close()
    rgb = (229, 126, 34) if kind == "legacy" else (237, 134, 46)
    assert colours == [f"rgb({rgb[0]}, {rgb[1]}, {rgb[2]})", ",".join(map(str, rgb))]
