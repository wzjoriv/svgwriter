"""svgwriter in real Pyodide, in headless Chromium: the wheel built from this checkout, installed with micropip.

Drawing, saving, rasterizing through CanvasKit, video through WebCodecs and the page's clipboard, each as a user
writes it. Pyodide and CanvasKit come from jsDelivr, so this needs the network; it runs only when
``SVGWRITER_PYODIDE_TESTS`` is set (the weekly ``pyodide`` CI job), with ``playwright`` and its Chromium installed.
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import svgwriter as svg

PYODIDE_VERSION = "314.0.8"
"""The Pyodide release svgwriter is checked against; 314 is the first whose micropip installs PEP 783 wheels."""
PYODIDE_URL = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/pyodide.js"
ENABLE = "SVGWRITER_PYODIDE_TESTS"
ROOT = Path(__file__).resolve().parents[2]
SOURCES = ("pyproject.toml", "README.md", "LICENSE", "svgwriter")
"""What the wheel is built from, copied out first so the build leaves nothing in the checkout."""
BOOT_TIMEOUT = 300_000
"""Milliseconds for Pyodide, the wheel and its dependencies to load."""

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(not os.environ.get(ENABLE), reason=f"needs the network; set {ENABLE}=1 to run"),
    pytest.mark.xdist_group("pyodide"),
]

sync_api = pytest.importorskip("playwright.sync_api")

PAGE = """<!doctype html><html><body><button id="act">act</button>
<script src="{pyodide}"></script>
<script>
const settle = async (run) => {{
  try {{ return {{ok: true, value: String(await run())}}; }}
  catch (error) {{ return {{ok: false, error: String(error)}}; }}
}};
window.runAsync = (code) => settle(() => pyodide.runPythonAsync(code));
window.runSync = (code) => settle(() => pyodide.runPython(code));
window.ready = (async () => {{
  window.pyodide = await loadPyodide();
  await pyodide.loadPackage("micropip");
  return runAsync("import micropip\\nawait micropip.install('{wheel}')\\nimport svgwriter as svg\\nsvg.__version__");
}})();
document.getElementById("act").onclick = () => {{
  window.clicked = window.pending.sync ? runSync(window.pending.code) : runAsync(window.pending.code);
}};
</script></body></html>
"""


class Page:
    """Pyodide with svgwriter on a page; Python runs as a page script would run it."""

    def __init__(self, page: Any, version: str) -> None:
        self.page = page
        self.version = version

    def run(self, code: str, *, sync: bool = False) -> str:
        """What *code* gives, as JavaScript's ``String`` writes it (``true``, ``120``, a repr for other objects).

        Runs through ``runPython`` with *sync*, else ``runPythonAsync``; fails the test on an error.
        """
        found = self.attempt(code, sync=sync)
        assert found["ok"], found["error"]
        return found["value"]

    def attempt(self, code: str, *, sync: bool = False) -> dict[str, Any]:
        """``{"ok": True, "value": ...}`` or ``{"ok": False, "error": ...}``."""
        return self.page.evaluate(f"(code) => window.{'runSync' if sync else 'runAsync'}(code)", code)

    def click(self, code: str, *, sync: bool = False) -> dict[str, Any]:
        """Run *code* inside a real click on the page, as copying requires."""
        self.page.evaluate("(pending) => { window.pending = pending; window.clicked = null; }",
                           {"code": code, "sync": sync})
        self.page.click("#act")
        self.page.wait_for_function("window.clicked !== null")
        return self.page.evaluate("async () => await window.clicked")


@pytest.fixture(scope="module")
def pyodide(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Page]:
    """One page for the module: the checkout's wheel served from localhost, installed in Pyodide."""
    site = tmp_path_factory.mktemp("pyodide-site")
    source = tmp_path_factory.mktemp("pyodide-source")
    for name in SOURCES:
        if (ROOT / name).is_dir():
            shutil.copytree(ROOT / name, source / name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(ROOT / name, source / name)
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", str(site), str(source)],
                   check=True, capture_output=True)
    wheel = next(site.glob("pysvgwriter-*.whl")).name
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.RequestHandlerClass.log_message = lambda *args: None  # type: ignore[method-assign]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    (site / "index.html").write_text(PAGE.format(pyodide=PYODIDE_URL, wheel=f"{origin}/{wheel}"), encoding="utf-8")
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as error:  # noqa: BLE001 - Chromium not installed
            pytest.skip(f"no Chromium for Playwright: {str(error).splitlines()[0]}")
        try:
            context = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
            page = context.new_page()
            page.set_default_timeout(BOOT_TIMEOUT)
            page.goto(f"{origin}/index.html")
            booted = page.evaluate("async () => await window.ready")
            assert booted["ok"], booted["error"]
            yield Page(page, booted["value"])
        finally:
            browser.close()
            server.shutdown()


@pytest.fixture
def unloaded(pyodide: Page) -> Page:
    """The page with CanvasKit dropped, as before the first drawing."""
    pyodide.run("""
from svgwriter._internal._backend._canvaskit import install
from svgwriter._internal._backend._registry import _forget_loaded
install(None)
_forget_loaded()
""")
    return pyodide


def _promise_integration(page: Page) -> bool:
    return page.run("from pyodide.ffi import can_run_sync\ncan_run_sync()") == "true"


DRAWING = """
import svgwriter as svg
doc = svg.Document(120, 60)
doc.rect(0, 0, 120, 60, fill="teal")
doc.circle(30, 30, 20, fill="gold")
label = doc.text("Hello", x=60, y=36, font_size=16)
"""


def test_micropip_installs_the_wheel(pyodide: Page) -> None:
    assert pyodide.version == svg.__version__


def test_documents_build_and_save_as_svg_without_canvaskit(unloaded: Page) -> None:
    unloaded.run(DRAWING + "doc.save('/tmp/drawing.svg')")
    assert unloaded.run("open('/tmp/drawing.svg').read().count('<circle')") == "1"
    assert unloaded.run("from svgwriter._internal._backend._canvaskit import installed\ninstalled()") == "false"


def test_save_async_fetches_canvaskit_then_drawing_is_synchronous(unloaded: Page) -> None:
    unloaded.run(DRAWING + "await doc.save_async('/tmp/drawing.png')")
    assert unloaded.run("open('/tmp/drawing.png', 'rb').read()[:4]", sync=True) == repr(b"\x89PNG")
    assert unloaded.run("doc.rasterize().shape", sync=True) == "(60, 120, 4)"
    unloaded.run("doc.save('/tmp/drawing.jpg'); doc.save('/tmp/drawing.webp')", sync=True)


def test_synchronous_drawing_fetches_canvaskit_where_python_can_wait(unloaded: Page) -> None:
    found = unloaded.attempt(DRAWING + "doc.rasterize()", sync=True)
    assert not found["ok"] and "use await doc.save_async(path)" in found["error"]
    if not _promise_integration(unloaded):
        pytest.skip("this Chromium has no JavaScript Promise Integration")
    assert unloaded.run("doc.rasterize().shape") == "(60, 120, 4)"


def test_text_measures_and_draws_with_the_bundled_font(pyodide: Page) -> None:
    pyodide.run(DRAWING + "await doc.save_async('/tmp/text.png')")
    width, height = json.loads(pyodide.run("import json\njson.dumps([label.bbox.width, label.bbox.height])"))
    assert 30 < width < 60 and 10 < height < 25
    pyodide.run("blank = svg.Document(120, 60)\nblank.rect(0, 0, 120, 60, fill='teal')\n"
                "blank.circle(30, 30, 20, fill='gold')")
    assert pyodide.run("bool((doc.rasterize() != blank.rasterize()).any())", sync=True) == "true"


def test_filters_rasterize(pyodide: Page) -> None:
    pyodide.run("""
blurred = svg.Document(40, 40)
square = blurred.rect(10, 10, 20, 20, fill="red")
square.filter = blurred.filter(svg.elements.FeGaussianBlur(3))
await blurred.save_async('/tmp/blur.png')
""")
    assert pyodide.run("0 < float(blurred.rasterize()[8, 20, 3]) < 1", sync=True) == "true"


def test_path_operations(pyodide: Page) -> None:
    found = pyodide.run("import json\nunion = svg.ops.union(svg.rect(0, 0, 10, 10), svg.circle(10, 10, 5))\n"
                        "json.dumps([union.bbox.width, svg.rect(0, 0, 10, 10).stroked(width=2).bbox.width])")
    assert json.loads(found) == [15.0, 12.0]


def test_pdf_says_what_the_browser_writes_instead(pyodide: Page) -> None:
    found = pyodide.attempt("await doc.save_async('/tmp/drawing.pdf')")
    assert not found["ok"] and "PDF export needs a PDF writer" in found["error"] and "save SVG, PNG" in found["error"]


def test_video_through_webcodecs_and_animated_images(pyodide: Page) -> None:
    pyodide.run("""
clip = svg.Document(32, 16)
clip.rect(0, 0, 16, 16, fill="tomato").animate.fade_in(duration=0.5)
webm = open(await clip.save_async('/tmp/clip.webm', fps=10), 'rb').read()
mp4 = open(await clip.save_async('/tmp/clip.mp4', fps=10), 'rb').read()
gif = open(clip.save('/tmp/clip.gif', fps=10), 'rb').read()
""")
    assert pyodide.run("webm[:4] == bytes.fromhex('1a45dfa3') and b'ftyp' in mp4[:12] and gif[:6] == b'GIF89a'") == "true"


def test_copy_from_a_click_and_paste_async(pyodide: Page) -> None:
    pyodide.run(DRAWING + "await doc.save_async('/tmp/clip.png')")
    copied = pyodide.click("svg.clipboard.copy(doc)", sync=True)
    assert copied == {"ok": True, "value": "['image/svg+xml', 'image/png', 'text/html', 'text/plain']"}
    types = pyodide.page.evaluate("async () => (await navigator.clipboard.read()).flatMap((item) => item.types)")
    assert set(types) == {"image/svg+xml", "image/png", "text/html", "text/plain"}
    pyodide.run("clip = await svg.clipboard.paste_async()")
    assert pyodide.run("list(clip)", sync=True) == "['image/svg+xml', 'image/png', 'text/html', 'text/plain']"
    assert pyodide.run("clip.to(svg.Document).root.width", sync=True) == "120"
    assert pyodide.run("clip.to(svg.Image).shape", sync=True) == "(60, 120)"


def test_synchronous_paste_needs_promise_integration(pyodide: Page) -> None:
    assert pyodide.click("svg.clipboard.copy('plain words')", sync=True)["ok"]
    found = pyodide.attempt("svg.clipboard.paste()", sync=True)
    assert not found["ok"] and "use await svg.clipboard.paste_async()" in found["error"]
    if not _promise_integration(pyodide):
        pytest.skip("this Chromium has no JavaScript Promise Integration")
    assert pyodide.run("svg.clipboard.paste().to(str)") == "plain words"
    pyodide.run("svg.clipboard.clear()")
    assert pyodide.run("len(await svg.clipboard.paste_async())") == "0"
