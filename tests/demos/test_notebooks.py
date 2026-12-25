"""Each demo has a notebook of its ``main.py`` cells, and the demos' controls restyle their outputs."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from .test_demos import NAMES, _quick_copy

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
CONTROLLED = {
    "hero-banner": {"count", "melt", "speed", "headline", "action", "brand"},
    "animal-card": {"animal", "accent"},
    "keyboard-kit": {"theme", "layout", "iso", "profile", "accent", "highlight", "brand", "typed", "font", "weight", "legend",
                     "position", "shifted", "unit", "gap", "radius", "padding", "case_radius", "backlight", "glow"},
    "beach-cleanup-poster": {"theme", "hue", "title"},
    "game-title-screen": {"title", "first", "second", "banner"},
    "weather-app": {"place", "speed", "rain"},
    "sticker-pack": {"border", "cut_lines", "sent"},
}


@pytest.fixture(scope="module")
def tool():
    pytest.importorskip("typer")
    sys.path.insert(0, str(SCRIPTS))
    try:
        from vecscript_tools import _demo_notebooks
    finally:
        sys.path.remove(str(SCRIPTS))
    return _demo_notebooks


def test_notebooks_match_their_scripts(tool) -> None:
    assert tool.stale() == []


@pytest.mark.parametrize("name", NAMES)
def test_every_demo_has_a_notebook_with_stills_for_its_controls(name: str, tool) -> None:
    assert tool.notebook_path(name).is_file()
    assert tool.controlled(name)
    assert tool.stills(name)


@pytest.mark.parametrize("name", sorted(CONTROLLED))
def test_page_controls_are_declared(name: str, tmp_path: Path) -> None:
    project = _quick_copy(name, tmp_path)
    assert CONTROLLED[name] <= set(project.controls())


def test_beach_cleanup_poster_controls_restyle_it(tmp_path: Path) -> None:
    project = _quick_copy("beach-cleanup-poster", tmp_path)
    plain = project.build(["svg"])[0].read_text(encoding="utf-8")
    styled = project.build(["svg"], values={"theme": "night", "hue": 90, "title": "Wave"})[0].read_text(encoding="utf-8")
    assert "Wave" in styled and "Wave" not in plain and styled != plain


def test_effect_dropdowns_swap_the_effects(tmp_path: Path) -> None:
    project = _quick_copy("game-title-screen", tmp_path)
    plain = project.build(["svg"])[0].read_text(encoding="utf-8")
    swapped = project.build(["svg"], values={"first": "ice", "second": "neon", "title": "Neon Ruins"})[0].read_text(encoding="utf-8")
    assert swapped != plain and "Ruins" in swapped and "Ruins" not in plain


def test_hero_banner_speed_shortens_the_loop(tmp_path: Path) -> None:
    project = _quick_copy("hero-banner", tmp_path)
    slow, fast = (project.build(["svg"], values={"speed": speed})[0].read_text(encoding="utf-8") for speed in (1.0, 2.0))
    assert 'dur="4s"' in slow or 'dur="4"' in slow
    assert 'dur="2s"' in fast or 'dur="2"' in fast



def test_hero_banner_html_page_links_to_example_org(tmp_path: Path) -> None:
    project = _quick_copy("hero-banner", tmp_path)
    page = project.build(["html"])[0].read_text(encoding="utf-8")
    assert page.count("https://example.org") >= 10
    assert "example.org/signup" in page and "example.org/docs" in page


def test_parenthesized_imports_move_whole(tool) -> None:
    source = "from math import (\n    pi,\n    tau,\n)\nimport json\nvalue = pi + tau"
    found, body = tool._split_imports(source)
    assert found == ["from math import (\n    pi,\n    tau,\n)", "import json"]
    assert body == "value = pi + tau"
    compile("\n".join(found) + "\n" + body, "cell", "exec")
