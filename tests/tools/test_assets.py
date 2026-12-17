from __future__ import annotations

from importlib import resources

import pytest

from svgwriter.tools._assets import asset, fill
from svgwriter.tools._live import render_page

FILES = [
    ("svgwriter.tools._live", "page.html"),
    ("svgwriter.tools._live", "page.css"),
    ("svgwriter.tools._live", "page.js"),
    ("svgwriter.tools.project", "gallery.css"),
    ("svgwriter.tools.widgets", "drawing.css"),
]


@pytest.mark.parametrize(("package", "name"), FILES)
def test_asset_ships_with_the_package(package: str, name: str) -> None:
    assert (resources.files(package) / "assets" / name).is_file()
    assert asset(package, name).strip()


def test_asset_is_read_once() -> None:
    assert asset("svgwriter.tools._live", "page.css") is asset("svgwriter.tools._live", "page.css")


def test_page_fills_every_placeholder() -> None:
    fields = {"title": "T", "layout": "auto", "fit": "contain", "backdrop": "checker", "backdrop_style": "",
              "build_hidden": "", "panel_hidden": "", "form": "<p>f</p>", "state": "{}"}
    page = render_page(**fields)
    assert "<title>T</title>" in page
    assert ":root{" in page
    assert "document.getElementById" in page
    assert "{{" not in page


def test_asset_drops_comments_and_layout() -> None:
    page = asset("svgwriter.tools._live", "page.html")
    assert "<!--" not in page
    assert "/*" not in asset("svgwriter.tools._live", "page.css")
    assert "\n  " not in asset("svgwriter.tools._live", "page.js")
    assert "{{ title }}" in page


def test_fill_leaves_inserted_text_alone() -> None:
    assert fill("<i>{{ a }}{{b}}</i>", a="{{ b }}", b=2) == "<i>{{ b }}2</i>"
    with pytest.raises(KeyError):
        fill("{{ missing }}")
