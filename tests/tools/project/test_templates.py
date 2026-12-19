"""The preset templates model good structure: colors only in theme.toml, components that return what they
made, and a README in every standalone preset."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from svgwriter.tools.project._constants import BUILTIN_PRESETS, TEMPLATES

COLOR_LITERAL = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
CODE = [path for path in TEMPLATES.rglob("*") if path.is_file() and path.name.endswith((".py-tpl", ".py"))]
TEXT = [path for path in TEMPLATES.rglob("*") if path.is_file() and path.suffix in (".py-tpl", ".toml", ".csv", ".md")]


@pytest.mark.parametrize("path", [path for path in TEXT if path.name != "theme.toml"],
                         ids=lambda path: path.relative_to(TEMPLATES).as_posix())
def test_colours_live_only_in_the_theme(path: Path) -> None:
    found = COLOR_LITERAL.findall(path.read_text(encoding="utf-8"))
    assert not found, f"{path.relative_to(TEMPLATES)}: colour literals {found}; name a theme role instead"


@pytest.mark.parametrize("path", CODE, ids=lambda path: path.relative_to(TEMPLATES).as_posix())
def test_code_finds_elements_through_handles(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert ".children[" not in text and "get_element_by_id" not in text, path.relative_to(TEMPLATES)


@pytest.mark.parametrize("path", CODE, ids=lambda path: path.relative_to(TEMPLATES).as_posix())
def test_code_compiles(path: Path) -> None:
    compile(path.read_text(encoding="utf-8"), str(path), "exec")


@pytest.mark.parametrize("name", list(BUILTIN_PRESETS))
def test_every_preset_has_its_own_readme_or_inherits_one(name: str) -> None:
    extends = BUILTIN_PRESETS[name][1]
    assert (TEMPLATES / name / "README.md").is_file() or (extends and (TEMPLATES / extends / "README.md").is_file())


def test_multi_scene_presets_share_a_base_scene() -> None:
    base = (TEMPLATES / "slides" / "scenes" / "base.py-tpl").read_text(encoding="utf-8")
    assert "class Slide(svg.video.Scene)" in base
    for scene in (TEMPLATES / "slides" / "scenes").glob("*.py-tpl"):
        if scene.stem.removesuffix(".py") not in ("base", "__init__"):
            assert "(Slide)" in scene.read_text(encoding="utf-8"), scene.name
