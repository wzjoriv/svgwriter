from __future__ import annotations

from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.tools import host

DRAWING = b'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect id="box" width="10" height="10"/></svg>'


def test_run_code_reports_line() -> None:
    doc = host.load(DRAWING)
    host.run_code("for item in selection:\n    item.label = 'picked'", doc, host.selected(doc, ["box"]))
    assert doc["picked"].id == "box"
    with pytest.raises(svg.errors.HostError, match="Line 2"):
        host.run_code("x = 1\ndoc['nothing']", doc)


def test_save_and_options(tmp_path: Path) -> None:
    target = host.save(host.load(DRAWING), tmp_path / "a.png", options="dpi=192")
    assert int.from_bytes(target.read_bytes()[16:20], "big") == 80
    with pytest.raises(svg.errors.HostError, match="could not save"):
        host.save(host.load(DRAWING), tmp_path / "a.xyz")
    with pytest.raises(svg.errors.HostError, match="name=value"):
        host.parse_options("dpi")


def test_theme_role() -> None:
    doc = host.load(DRAWING)
    with pytest.raises(svg.errors.HostError, match="no role"):
        host.apply_theme(doc, "dracula", role="nope", selection=host.selected(doc, ["box"]))
    assert host.apply_theme(doc, "dracula", role="accent", selection=host.selected(doc, ["box"])).name == "dracula"
    assert host.apply_theme(doc, "paper", color_scheme="dark").name == "paper" and doc.color_scheme == "dark"
    with pytest.raises(svg.errors.HostError, match="color_scheme"):
        host.apply_theme(doc, "paper", color_scheme="night")


def test_missing_file() -> None:
    with pytest.raises(svg.errors.HostError, match="could not read"):
        host.load("no/such/file.svg")
