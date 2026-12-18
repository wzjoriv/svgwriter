"""Committed notebooks: SVG where GitHub's preview draws it, PNG where its sanitizer would lose part of it."""

import re
import sys
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._drawable import shows_on_github
from svgwriter._internal._presets import BROWSING

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


@pytest.fixture(scope="module")
def tools():
    pytest.importorskip("typer")
    sys.path.insert(0, str(SCRIPTS))
    try:
        from devkit import notebooks
        from svgwriter_tools import _notebook_outputs
    finally:
        sys.path.remove(str(SCRIPTS))
    return notebooks, _notebook_outputs


def _github(markup: str) -> str:
    """A rough model of GitHub's notebook sanitizer: filters emptied, ``data:`` hrefs dropped."""
    markup = re.sub(r"<filter([^>]*)>.*?</filter>", r"<filter\1></filter>", markup, flags=re.S)
    return re.sub(r"""\s(?:xlink:)?href=["']data:[^"']*["']""", "", markup)


def _plain() -> svg.Document:
    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 40, 20, fill=svg.LinearGradient.horizontal("red", "white"))
    return doc


def _bundle(item) -> dict:
    return {"image/svg+xml": item._repr_svg_(), "image/png": "iVBO", "text/html": item._repr_html_(),
            "text/plain": repr(item)}


def test_plain_drawing_survives_sanitizing():
    markup = _plain()._repr_svg_()
    assert shows_on_github(markup) and _github(markup) == markup


def test_live_display_keeps_svg_for_filters_and_images():
    doc = _plain()
    doc[0].filter = svg.filters.glow()
    doc += svg.Image(np.zeros((4, 4, 4), dtype=np.float32), 0, 0, 4, 4)
    assert doc._repr_svg_().startswith("<svg") and doc._repr_html_()


def test_embedded_raster_is_not_shown_on_github():
    doc = svg.Document(width=4, height=4)
    doc += svg.Image(np.zeros((4, 4, 4), dtype=np.float32), 0, 0, 4, 4)
    markup = doc._repr_svg_()
    assert 'href="data:' in markup and not shows_on_github(markup) and "data:" not in _github(markup)


@pytest.mark.parametrize("name", [n for n in svg.filters.__all__ if n not in BROWSING])
def test_every_filter_preset_is_emptied_on_github(name):
    doc = _plain()
    doc[0].filter = getattr(svg.filters, name)()
    markup = doc._repr_svg_()
    assert "<fe" in markup and "<fe" not in _github(markup)  # GitHub empties the filter: shown unfiltered
    assert not shows_on_github(markup)


def test_builder_swaps_unshowable_svg_for_png(tools):
    notebooks, outputs = tools
    filtered = _plain()
    filtered[0].filter = svg.filters.long_shadow()
    cell_outputs = [{"data": _bundle(_plain())}, {"data": _bundle(filtered)}]
    for output in cell_outputs:
        output["data"] = outputs.github_view(output["data"])
    sys.modules["devkit.notebooks.execute"]._drop(cell_outputs, ["image/png", "text/html"])
    plain, swapped = (sorted(output["data"]) for output in cell_outputs)
    assert plain == ["image/svg+xml", "text/plain"]
    assert swapped == ["image/png", "text/plain"]


def test_builder_loads_the_hook_from_config(tools):
    notebooks, outputs = tools
    sys.path.insert(0, str(SCRIPTS))
    try:
        assert notebooks.output_hook("svgwriter_tools._notebook_outputs:github_view") is outputs.github_view
    finally:
        sys.path.remove(str(SCRIPTS))
    assert notebooks.output_hook("") is None
