"""``svgwriter preview`` in a real browser: every control redraws the picture and a source edit reloads it.

Skipped unless ``playwright`` and a Chromium-family browser (Chromium, then Edge) are available.

Every wait is for the page's own signal that its drawing is current (``aria-busy`` on the canvas) or for the
answer to a request, never for a guessed time: a demo's drawing takes from a fraction of a second to over half a
minute, and more under load. :data:`DRAWING_TIMEOUT_MS` only catches a server that stopped answering.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]
DEMOS = sorted(p.name for p in (ROOT / "demos").iterdir() if (p / "main.py").is_file())

#: Control kinds that may leave the picture unchanged for a demo, because they only affect animation timing.
EXEMPT: dict[str, set[str]] = {
    "hero-banner": {"range"},  # speed / duration sliders change playback, not the still frame
}

#: How long a drawing may take before the server counts as hung; far beyond the slowest demo under a loaded machine.
DRAWING_TIMEOUT_MS = 300_000

#: True once the canvas shows the latest drawing and its image has loaded.
DRAWN = """() => {
    const c = document.querySelector('.canvas');
    const i = c && c.querySelector('img');
    return c !== null && c.getAttribute('aria-busy') === 'false' && (!i || i.complete);
}"""


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _drawing(page) -> str:
    """A hash of the drawing shown, once it is the latest one; empty when there is none."""
    page.wait_for_function(DRAWN, timeout=DRAWING_TIMEOUT_MS)
    canvas = page.locator(".canvas img")
    if not canvas.count():
        return ""
    return hashlib.sha1(canvas.first.screenshot()).hexdigest()


def _launch(playwright):
    errors = []
    for channel in ("chromium", "msedge"):
        try:
            return playwright.chromium.launch(channel=channel, headless=True)
        except Exception as exc:  # browser not installed
            errors.append(f"{channel}: {exc}")
    pytest.skip("no Chromium-family browser available: " + "; ".join(e.splitlines()[0] for e in errors))


def _wait_for_server(port: int, server: subprocess.Popen, timeout: float = 60.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if server.poll() is not None:
            raise RuntimeError("preview server exited early:\n" + (server.stdout.read() if server.stdout else ""))
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("preview server did not start")


@pytest.mark.parametrize("demo", DEMOS)
def test_preview_controls_redraw(demo: str, tmp_path: Path) -> None:
    project = tmp_path / demo
    shutil.copytree(ROOT / "demos" / demo, project,
                    ignore=shutil.ignore_patterns("output", "*.ipynb", "__pycache__"))
    port = _free_port()
    env = {**os.environ, "PYTHONPATH": str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""),
           "PYTHONDONTWRITEBYTECODE": "1"}
    server = subprocess.Popen([sys.executable, "-m", "svgwriter", "preview", "--no-open", "--port", str(port),
                               "--path", str(project)],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    exempt = EXEMPT.get(demo, set())
    changed: dict[str, list[bool]] = {"select": [], "radio": [], "range": [], "text": []}
    try:
        _wait_for_server(port, server)
        with sync_api.sync_playwright() as p:
            browser = _launch(p)
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 1000})
                page.goto(f"http://127.0.0.1:{port}/")
                assert _drawing(page), "no drawing shown"

                selects = page.locator("select")
                for i in range(selects.count()):
                    options = selects.nth(i).locator("option")
                    if options.count() < 2:
                        continue
                    before = _drawing(page)
                    selects.nth(i).select_option(index=options.count() - 1)
                    changed["select"].append(_drawing(page) != before)

                groups = page.locator(".segmented")
                for g in range(groups.count()):
                    radios = groups.nth(g).locator("input[type=radio]")
                    for k in range(min(radios.count(), 4)):
                        before = _drawing(page)
                        radios.nth(k).check(force=True)
                        after = _drawing(page)
                        assert groups.nth(g).locator("input[type=radio]:checked").count() == 1, \
                            f"group {g} must keep exactly one radio checked after picking {k}"
                        if k:
                            changed["radio"].append(after != before)

                ranges = page.locator("input[type=range]")
                for i in range(ranges.count()):
                    before = _drawing(page)
                    ranges.nth(i).evaluate(
                        "el => { el.value = el.min; el.dispatchEvent(new Event('input', {bubbles: true}));"
                        " el.dispatchEvent(new Event('change', {bubbles: true})); }")
                    changed["range"].append(_drawing(page) != before)

                texts = page.locator("input[type=text]")
                for i in range(texts.count()):
                    before = _drawing(page)
                    texts.nth(i).fill("Edited")
                    texts.nth(i).press("Enter")
                    changed["text"].append(_drawing(page) != before)

                for kind, results in changed.items():
                    if results and kind not in exempt:
                        assert any(results), f"no {kind} control changed the picture: {results}"

                main = project / "main.py"
                version = page.evaluate("fetch('/version').then(r => r.text()).then(Number)")
                with page.expect_response(lambda r: r.url.endswith("/state"), timeout=DRAWING_TIMEOUT_MS) as reloaded:
                    main.write_text(main.read_text(encoding="utf-8") + "\n# touched\n", encoding="utf-8")
                assert reloaded.value.json()["version"] > version, "the source edit did not reload the project"
                assert _drawing(page), "drawing lost after the source was edited"
            finally:
                browser.close()
    finally:
        server.terminate()
        try:
            server.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.communicate()
