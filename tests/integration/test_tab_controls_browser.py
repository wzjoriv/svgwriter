"""Each tab of the live page has its own controls, in a real browser: the panel follows the selected tab.

Skipped unless ``playwright`` and a Chromium-family browser (Chromium, then Edge) are available.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter._internal._platform import kill_tree
from svgwriter.tools.show import LiveTab
from tests.integration.test_preview_browser import _Budget, _free_port, _launch, _wait_for_server
from tests.tools.project.test_preview import TWO

pytestmark = pytest.mark.slow

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]


def _until(check, timeout: float = 8.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if check():
            return True
        time.sleep(0.1)
    return check()


def _move(page, name: str, fraction: float = 1.0) -> None:
    """Drag the range input of the field *name* in the shown group to *fraction* of its span."""
    page.locator(f".view-controls:not([hidden]) .field[data-name={name}] input[type=range]").evaluate(
        "(el, f) => { el.value = Number(el.min) + (Number(el.max) - Number(el.min)) * f;"
        " el.dispatchEvent(new Event('input', {bubbles: true})); }", fraction)


def _visible_fields(page) -> list[str]:
    return page.locator(".view-controls:not([hidden]) .field").evaluate_all("els => els.map(e => e.dataset.name)")


def _selected(page) -> str:
    return page.locator("[role=tab][aria-selected=true]").inner_text()


def _watch(page) -> list[str]:
    problems: list[str] = []
    page.on("pageerror", lambda error: problems.append(str(error)))
    page.on("console", lambda message: problems.append(message.text) if message.type == "error" else None)
    return problems


def test_show_tabs_swap_their_controls() -> None:
    live = LiveTab(port=0, opener=lambda url: True, reconnect=0, at_exit=False)
    disc = svg.explore(lambda radius=10: svg.circle(radius, radius, radius), radius=(2, 40), backend=live.backend())
    box = svg.explore(lambda side=20, round=False: svg.rect(0, 0, side, side), side=(5, 60), backend=live.backend())
    server = live.server
    assert server is not None
    try:
        with sync_api.sync_playwright() as p:
            browser = _launch(p)
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 900})
                problems = _watch(page)
                page.goto(server.url, wait_until="networkidle")
                assert page.locator("[role=tab]").count() == 2 and _selected(page) == "2"
                assert _visible_fields(page) == ["side", "round"]

                page.locator("[role=tab]").nth(0).click()
                assert _visible_fields(page) == ["radius"] and page.locator(".panel").is_visible()
                before = server.views[1]["svg"]
                _move(page, "radius")
                assert _until(lambda: 'r="40"' in server.views[0]["svg"]) and disc.values["radius"] == 40
                assert server.views[1]["svg"] == before and box.values["side"] == 20

                page.locator("[role=tab]").nth(1).click()
                assert _visible_fields(page) == ["side", "round"]
                _move(page, "side", 0.0)
                assert _until(lambda: box.values["side"] == 5) and disc.values["radius"] == 40
                page.locator("[role=tab]").nth(0).click()
                assert page.locator(".view-controls:not([hidden]) input[type=range]").input_value() == "40"

                live.show(svg.Document(30, 30))
                assert _until(lambda: page.locator("[role=tab]").count() == 3)
                assert _selected(page) == "3" and page.locator(".panel").is_hidden()
                page.locator("[role=tab]").nth(1).click()
                assert _visible_fields(page) == ["side", "round"] and page.locator(".panel").is_visible()
                assert not problems, problems
            finally:
                browser.close()
    finally:
        live.close()


def test_project_tabs_swap_their_controls(tmp_path: Path) -> None:
    made = svg.Project.new(tmp_path / "two")
    (made.root / "main.py").write_text(TWO, encoding="utf-8")
    manifest = made.root / "svgwriter.toml"
    manifest.write_text(manifest.read_text(encoding="utf-8").replace('"main:build"', '"main:outputs"'),
                        encoding="utf-8")
    port = _free_port()
    env = {**os.environ, "PYTHONPATH": str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""),
           "PYTHONDONTWRITEBYTECODE": "1"}
    budget = _Budget(tmp_path / "preview.log")
    with budget.log.open("w", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, "-m", "svgwriter", "preview", "--no-open", "--port", str(port),
                                   "--path", str(made.root)], env=env, stdout=log, stderr=subprocess.STDOUT,
                                  start_new_session=sys.platform != "win32")
    try:
        _wait_for_server(port, server, budget)
        with sync_api.sync_playwright() as p:
            browser = _launch(p)
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 900})
                problems = _watch(page)
                page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
                tabs = page.locator("[role=tab]")
                assert _until(lambda: tabs.count() == 3, 60), "the scene's tab did not follow the pages"
                assert _selected(page) == "two-disc"
                assert _visible_fields(page) == ["radius"]

                tabs.nth(1).click()
                assert _visible_fields(page) == ["side", "label"]
                tabs.nth(2).click()
                assert _visible_fields(page) == ["turns"]

                tabs.nth(0).click()
                shot = page.locator(".canvas img").screenshot()
                _move(page, "radius")
                assert _until(lambda: page.locator(".canvas img").screenshot() != shot)
                assert page.locator(".status").inner_text().startswith("Rendered")
                tabs.nth(1).click()
                assert _visible_fields(page) == ["side", "label"]
                tabs.nth(0).click()
                assert page.locator(".view-controls:not([hidden]) input[type=range]").input_value() == "30"
                assert not problems, problems
            finally:
                browser.close()
    finally:
        kill_tree(server)
