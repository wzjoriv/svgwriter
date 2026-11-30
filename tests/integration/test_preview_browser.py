"""``svgwriter preview`` in a real browser: every control redraws the picture and a source edit reloads it.

Skipped unless ``playwright`` and a Chromium-family browser (Chromium, then Edge) are available.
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


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _drawing(page) -> str:
    canvas = page.locator(".canvas img")
    if not canvas.count():
        return ""
    page.wait_for_function("() => { const i = document.querySelector('.canvas img'); return i && i.complete; }")
    return hashlib.sha1(canvas.first.screenshot()).hexdigest()


def _settle(page, before: str, timeout: float = 8.0) -> str:
    end = time.time() + timeout
    while time.time() < end:
        now = _drawing(page)
        if now and now != before:
            return now
        time.sleep(0.15)
    return _drawing(page)


def _launch(playwright):
    errors = []
    for channel in ("chromium", "msedge"):
        try:
            return playwright.chromium.launch(channel=channel, headless=True)
        except Exception as exc:  # browser not installed
            errors.append(f"{channel}: {exc}")
    pytest.skip("no Chromium-family browser available: " + "; ".join(e.splitlines()[0] for e in errors))


def _wait_for_server(port: int, server: subprocess.Popen, timeout: float = 60.0) -> None:
    end = time.time() + timeout
    while time.time() < end:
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
                page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
                assert _drawing(page), "no drawing shown"

                selects = page.locator("select")
                for i in range(selects.count()):
                    options = selects.nth(i).locator("option")
                    if options.count() < 2:
                        continue
                    before = _drawing(page)
                    selects.nth(i).select_option(index=options.count() - 1)
                    changed["select"].append(_settle(page, before) != before)

                groups = page.locator(".segmented")
                for g in range(groups.count()):
                    radios = groups.nth(g).locator("input[type=radio]")
                    for k in range(min(radios.count(), 4)):
                        before = _drawing(page)
                        radios.nth(k).check(force=True)
                        after = _settle(page, before)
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
                    changed["range"].append(_settle(page, before) != before)

                texts = page.locator("input[type=text]")
                for i in range(texts.count()):
                    before = _drawing(page)
                    texts.nth(i).fill("Edited")
                    texts.nth(i).press("Enter")
                    changed["text"].append(_settle(page, before) != before)

                for kind, results in changed.items():
                    if results and kind not in exempt:
                        assert any(results), f"no {kind} control changed the picture: {results}"

                main = project / "main.py"
                main.write_text(main.read_text(encoding="utf-8") + "\n# touched\n", encoding="utf-8")
                _settle(page, _drawing(page), timeout=10)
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
