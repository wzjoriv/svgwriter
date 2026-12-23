"""Project themes (``[themes]`` and ``ThemePicker``), assets resolved from the project root, ``Project.current``
and expected export losses."""

from __future__ import annotations

import os
import warnings
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning, ProjectError

MAIN = '''
import csv

import svgwriter as svg

ROWS = svg.Project.current().asset("data", "rows.csv")


@svg.widgets.controls(theme=svg.widgets.ThemePicker(), label=svg.widgets.TextInput())
def build(doc, *, theme=None, label="hi"):
    if theme is not None:
        doc.theme = theme
    with ROWS.open(encoding="utf-8") as file:
        count = len(list(csv.reader(file)))
    doc.rect(0, 0, 10, 10).as_role("background")
    doc.text(f"{label} {count} {doc.theme.name}", x=1, y=8)
'''


def _project(root: Path, manifest_extra: str = "", main: str = MAIN) -> svg.Project:
    root.mkdir(parents=True)
    (root / "svgwriter.toml").write_text('[project]\nname = "kit"\ntheme = "theme.toml"\nsize = [40, 20]\n'
                                         '[outputs]\nformats = ["svg"]\n'
                                         '[themes]\nlight = "theme.toml"\ndark = "theme-dark.toml"\n' + manifest_extra,
                                         encoding="utf-8")
    (root / "theme.toml").write_text('name = "kit"\n[palette]\nprimary = "#123456"\n', encoding="utf-8")
    (root / "theme-dark.toml").write_text('name = "kit-dark"\nextends = "theme.toml"\n[palette]\n'
                                          'background = "#000000"\n', encoding="utf-8")
    (root / "assets" / "data").mkdir(parents=True)
    (root / "assets" / "data" / "rows.csv").write_text("a\nb\nc\n", encoding="utf-8")
    (root / "main.py").write_text(main, encoding="utf-8")
    return svg.Project.load(root)


def test_themes_table_and_theme_choice(tmp_path: Path) -> None:
    project = _project(tmp_path / "kit")
    assert list(project.themes) == ["light", "dark"] and project.theme_name == "light"
    assert project.themes["default"].dark.palette["primary"].hex == "#123456"
    controls = project.controls()
    assert isinstance(controls["theme"], svg.widgets.ThemePicker)
    assert controls["theme"].labels == ("light", "dark") and controls["theme"].initial == "light"
    plain = project.build()[0].read_text(encoding="utf-8")
    dark = project.build(values={"theme": "dark"})[0].read_text(encoding="utf-8")
    assert "hi 3 kit<" in plain and "hi 3 kit-dark<" in dark


def test_theme_defaults_to_first_of_themes_and_bad_entries(tmp_path: Path) -> None:
    root = tmp_path / "solo"
    root.mkdir()
    (root / "svgwriter.toml").write_text('[themes]\npaper = "paper"\nmono = "mono"\n', encoding="utf-8")
    project = svg.Project.load(root)
    assert project.config.theme == "paper" and project.theme_name == "paper"
    with project:
        with pytest.raises(ProjectError, match="no theme 'night' in \\[themes\\]"):
            svg.widgets.ThemePicker(["paper", "night"])
        assert svg.widgets.ThemePicker(["mono"]).initial == "mono"
    (root / "svgwriter.toml").write_text('[themes]\npaper = 3\n', encoding="utf-8")
    with pytest.raises(ProjectError, match="themes.paper is a theme file"):
        svg.Project.load(root)
    (root / "svgwriter.toml").write_text('[themes]\nmissing = "gone.toml"\n', encoding="utf-8")
    with pytest.raises(ProjectError, match="themes.missing: no file 'gone.toml'"):
        _ = svg.Project.load(root).themes


def test_asset_is_absolute_and_reports_missing_files(tmp_path: Path) -> None:
    project = _project(tmp_path / "kit")
    assert project.asset("data/rows.csv") == (tmp_path / "kit" / "assets" / "data" / "rows.csv").resolve()
    with pytest.raises(ProjectError, match="no asset 'data/nope.csv'.*it holds rows.csv"):
        project.asset("data/nope.csv")


def test_current_inside_build_outside_and_from_another_folder(tmp_path: Path) -> None:
    project = _project(tmp_path / "kit")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    before = os.getcwd()
    os.chdir(elsewhere)
    try:
        assert project.build()[0].is_file()         # the module reads its asset at import time
        with pytest.raises(ProjectError, match="no svgwriter.toml"):
            svg.Project.current()
        os.chdir(project.root)
        assert svg.Project.current().root == project.root
    finally:
        os.chdir(before)
    with project as active:
        assert svg.Project.current() is active
        with svg.Project.load(tmp_path / "kit") as inner:
            assert svg.Project.current() is inner
        assert svg.Project.current() is active


def test_tool_table_is_ignored(tmp_path: Path) -> None:
    project = _project(tmp_path / "kit", '[tool.other]\nanything = [1, 2]\n')
    assert project.build()[0].is_file()


ANIMATED = '''
import svgwriter as svg


def build(doc):
    dot = doc.circle(5, 5, 3, fill="red")
    dot.animate.fade_in(1)
    doc.add(svg.A(svg.circle(15, 5, 3), href="https://example.com"))
'''


def _losses(project: svg.Project) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        project.build(["png"])
    return [str(w.message) for w in caught if w.category is ExportLossWarning]


def test_expected_losses_silence_only_what_they_name(tmp_path: Path) -> None:
    plain = _project(tmp_path / "plain", main=ANIMATED)
    assert any("link dropped" in message for message in _losses(plain))
    quiet = _project(tmp_path / "quiet", '[outputs.png]\nexpected_losses = ["links"]\n', main=ANIMATED)
    assert not any("link" in message for message in _losses(quiet))
    other = _project(tmp_path / "other", '[outputs.png]\nexpected_losses = ["hover interactions"]\n', main=ANIMATED)
    assert any("link dropped" in message for message in _losses(other))


def test_expected_losses_must_be_a_list_of_names(tmp_path: Path) -> None:
    with pytest.raises(ProjectError, match=r"outputs.png.expected_losses is a list of losses"):
        _project(tmp_path / "bad", '[outputs.png]\nexpected_losses = "links"\n')


def test_project_theme_property(tmp_path: Path) -> None:
    project = _project(tmp_path / "kit")
    assert project.theme.name == "kit" and project.theme is project.themes["default"]
    root = tmp_path / "plain"
    root.mkdir()
    (root / "svgwriter.toml").write_text('[project]\ntheme = "dark"\n', encoding="utf-8")
    plain = svg.Project.load(root)
    assert plain.theme.name == "dark" and list(plain.themes) == ["project"]


def test_draw_and_explore_use_size_theme_and_controls(tmp_path: Path) -> None:
    project = _project(tmp_path / "kit")
    with project:
        @svg.widgets.controls(theme=svg.widgets.ThemePicker(), ink=svg.widgets.ColorPicker())
        def page(doc, *, theme=None, ink="#ff0000"):
            if theme is not None:
                doc.theme = theme
            doc.circle(5, 5, 4, fill=ink if isinstance(ink, svg.Color) else "black")
            return doc

    drawn = project.draw(page, theme="dark")
    assert drawn.theme.name == "kit-dark" and drawn.root.get("viewBox").width == 40
    assert 'fill="#ff0000"' in drawn.to_string() or "fill:#ff0000" in drawn.to_string()
    view = project.explore(page, backend=svg.widgets.Recorder())
    assert view.update(theme="dark").document.theme.name == "kit-dark"
    with pytest.raises(ValueError):
        project.draw(page, theme="sepia")
