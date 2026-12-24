"""``svgwriter preview`` in a real browser: every control redraws the picture and a source edit reloads it.

Skipped unless ``playwright`` and a Chromium-family browser (Chromium, then Edge) are available.

Every wait is for the page's own signal that its drawing is current (``aria-busy`` on the canvas) or for the
answer to a request, never for a guessed time: a demo's drawing takes from a fraction of a second to over half a
minute, and more under load. All the waits of one demo share :data:`DEMO_BUDGET_S`, so a preview that stopped
answering fails with the server's output instead of holding the run up; the server writes into a file and is
stopped with every process it started, so stopping it never waits on a pipe a leftover process holds open.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import signal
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

#: How long one demo's whole check may take; far beyond the slowest demo on a loaded machine.
DEMO_BUDGET_S = 600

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


class _Budget:
    """The time left for one demo, and the server output to show when it runs out."""

    def __init__(self, log: Path) -> None:
        self.end = time.monotonic() + DEMO_BUDGET_S
        self.log = log

    def ms(self) -> float:
        return max(self.end - time.monotonic(), 1.0) * 1000

    def fail(self, what: str) -> None:
        output = self.log.read_text(encoding="utf-8", errors="replace")[-4000:] if self.log.is_file() else ""
        pytest.fail(f"the preview {what}; server output:\n{output}")


def _drawing(page, budget: _Budget) -> str:
    """A hash of the drawing shown, once it is the latest one; empty when there is none."""
    try:
        page.wait_for_function(DRAWN, timeout=budget.ms())
    except sync_api.TimeoutError:
        budget.fail(f"did not show its latest drawing within {DEMO_BUDGET_S} s")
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


def _wait_for_server(port: int, server: subprocess.Popen, budget: _Budget, timeout: float = 60.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if server.poll() is not None:
            budget.fail("server exited")
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            return
        except OSError:
            time.sleep(0.2)
    budget.fail(f"server did not listen within {timeout:g} s")


def _stop(server: subprocess.Popen) -> None:
    """Stop the server and every process it started (a virtual environment's python runs the real one)."""
    if server.poll() is None:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True, check=False)
        else:
            os.killpg(server.pid, signal.SIGTERM)
    server.wait(timeout=60)


@pytest.mark.parametrize("demo", DEMOS)
def test_preview_controls_redraw(demo: str, tmp_path: Path) -> None:
    project = tmp_path / demo
    shutil.copytree(ROOT / "demos" / demo, project,
                    ignore=shutil.ignore_patterns("output", "*.ipynb", "__pycache__"))
    port = _free_port()
    env = {**os.environ, "PYTHONPATH": str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""),
           "PYTHONDONTWRITEBYTECODE": "1"}
    budget = _Budget(tmp_path / "preview.log")
    with budget.log.open("w", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, "-m", "svgwriter", "preview", "--no-open", "--port", str(port),
                                   "--path", str(project)], env=env, stdout=log, stderr=subprocess.STDOUT,
                                  start_new_session=sys.platform != "win32")
    exempt = EXEMPT.get(demo, set())
    changed: dict[str, list[bool]] = {"select": [], "radio": [], "range": [], "text": []}
    try:
        _wait_for_server(port, server, budget)
        with sync_api.sync_playwright() as p:
            browser = _launch(p)
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 1000})
                page.goto(f"http://127.0.0.1:{port}/")
                assert _drawing(page, budget), "no drawing shown"

                selects = page.locator("select")
                for i in range(selects.count()):
                    options = selects.nth(i).locator("option")
                    if options.count() < 2:
                        continue
                    before = _drawing(page, budget)
                    selects.nth(i).select_option(index=options.count() - 1)
                    changed["select"].append(_drawing(page, budget) != before)

                groups = page.locator(".segmented")
                for g in range(groups.count()):
                    radios = groups.nth(g).locator("input[type=radio]")
                    for k in range(min(radios.count(), 4)):
                        before = _drawing(page, budget)
                        radios.nth(k).check(force=True)
                        after = _drawing(page, budget)
                        assert groups.nth(g).locator("input[type=radio]:checked").count() == 1, \
                            f"group {g} must keep exactly one radio checked after picking {k}"
                        if k:
                            changed["radio"].append(after != before)

                ranges = page.locator("input[type=range]")
                for i in range(ranges.count()):
                    before = _drawing(page, budget)
                    ranges.nth(i).evaluate(
                        "el => { el.value = el.min; el.dispatchEvent(new Event('input', {bubbles: true}));"
                        " el.dispatchEvent(new Event('change', {bubbles: true})); }")
                    changed["range"].append(_drawing(page, budget) != before)

                texts = page.locator("input[type=text]")
                for i in range(texts.count()):
                    before = _drawing(page, budget)
                    texts.nth(i).fill("Edited")
                    texts.nth(i).press("Enter")
                    changed["text"].append(_drawing(page, budget) != before)

                for kind, results in changed.items():
                    if results and kind not in exempt:
                        assert any(results), f"no {kind} control changed the picture: {results}"

                main = project / "main.py"
                version = page.evaluate("fetch('/version').then(r => r.text()).then(Number)")
                try:
                    with page.expect_response(lambda r: r.url.endswith("/state"), timeout=budget.ms()) as reloaded:
                        main.write_text(main.read_text(encoding="utf-8") + "\n# touched\n", encoding="utf-8")
                except sync_api.TimeoutError:
                    budget.fail(f"did not reload the edited source within {DEMO_BUDGET_S} s")
                assert reloaded.value.json()["version"] > version, "the source edit did not reload the project"
                assert _drawing(page, budget), "drawing lost after the source was edited"
            finally:
                browser.close()
    finally:
        _stop(server)
