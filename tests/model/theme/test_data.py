"""Tables of your own in theme files: kept as ``theme.data``, merged by variants, referenced and written back."""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError
from svgwriter.model.theme.data import ThemeData

FILE = """
name = "pack"
version = 3

[frame]
size = "20in"
margin = "={dimensions.padding} * 2"
half = "={frame.size} / 2"
label = "Pack, {frame.size} wide"
sizes = ["2in", 3, true]

[frame.title]
text = "Sticker pack"
show = true

[dimensions]
gap = "={frame.size} / 80"

[roles.box]
stroke-width = "={frame.margin} / 12"
"""


@pytest.fixture
def theme() -> svg.Theme:
    return svg.Theme.from_toml(FILE)


def test_tables_of_your_own_are_kept(theme: svg.Theme) -> None:
    data = theme.data
    assert isinstance(data, ThemeData) and list(data) == [
        "version", "frame.size", "frame.margin", "frame.half", "frame.label", "frame.sizes", "frame.title.text",
        "frame.title.show"]
    assert data["version"] == 3 and data.version == 3
    assert data["frame.size"] == svg.Length(20, "in") and data.frame.size.to_user_units() == 1920
    assert data.frame.margin == 24 and data.frame.half == 960 and data.frame.label == "Pack, 20in wide"
    assert data.frame.sizes == (svg.Length("2in"), 3, True)
    assert dict(data.frame.title) == {"text": "Sticker pack", "show": True} and data["frame.title"]["show"] is True
    assert "frame.title" in data and "frame.size" in data and "frame.nope" not in data
    assert list(data.frame) == ["size", "margin", "half", "label", "sizes", "title.text", "title.show"]


def test_unknown_keys_suggest(theme: svg.Theme) -> None:
    with pytest.raises(KeyError, match="theme 'pack' has no data 'frame.sise'; did you mean 'frame.size'"):
        theme.data["frame.sise"]
    with pytest.raises(AttributeError, match="has no data 'frame.titel'; did you mean 'frame.title'"):
        _ = theme.data.frame.titel
    with pytest.raises(ThemeError, match="theme 'pack' has no table 'fram'; did you mean 'frame'"):
        ThemeData(theme, "fram")


def test_roles_and_dimensions_reference_data(theme: svg.Theme) -> None:
    assert theme.dimensions["gap"] == 24 and theme.style("box")["stroke-width"] == "2px"
    with pytest.raises(ThemeError, match=r"roles.box.fill: unknown reference \{frame.colour\}; use .* or a key of "
                                         "your own tables"):
        theme.replace(roles={"box": {"fill": "{frame.colour}"}})
    with pytest.raises(ThemeError, match=r"dimensions.gap: unknown reference \{frame.sise\}; did you mean "
                                         r"\{frame.size\}"):
        theme.replace(dimensions={"gap": "={frame.sise}"})


def test_data_cycles_and_bad_values() -> None:
    with pytest.raises(ThemeError, match="reference cycle: a.x -> a.y -> a.x"):
        svg.themes.default.replace(data={"a": {"x": "{a.y}", "y": "{a.x}"}})
    with pytest.raises(ThemeError, match="a.when: unsupported value"):
        svg.Theme.from_toml("[a]\nwhen = 1979-05-27\n")
    with pytest.raises(ThemeError, match="a.list.1: a list of tables is not supported"):
        svg.Theme.from_toml("[[a.list]]\nx = 1\n")
    with pytest.raises(ThemeError, match="a.Big: invalid key 'Big'; use lower-case words"):
        svg.Theme.from_toml("[a]\nBig = 1\n")
    with pytest.raises(ThemeError, match="a.x: unsupported value"):
        svg.themes.default.replace(data={"a": {"x": object()}})
    with pytest.raises(ThemeError, match="not a finite number"):
        svg.themes.default.replace(data={"a": float("inf")})


def test_python_data_merges_and_unsets(theme: svg.Theme) -> None:
    variant = theme.replace(data={"frame": {"size": svg.Length(10, "in"), "title": None}, "extra": {"on": False}})
    assert variant.data.frame.size == svg.Length(10, "in") and variant.data.frame.half == 480
    assert "frame.title" not in variant.data and variant.data.extra.on is False and variant != theme
    assert svg.Theme("plain", data={"a": {"b": 1}}).data.a.b == 1


def test_both_sides_share_data(theme: svg.Theme) -> None:
    assert theme.dark.data == theme.data and theme.replace(dark="dracula").dark.data.frame.size == svg.Length("20in")
    with pytest.raises(ThemeError, match="dark.data: both sides of a theme share its data"):
        theme.replace(dark={"data": {"a": 1}})
    with pytest.raises(ThemeError, match="dark: unknown key 'frame'; tables of your own go on the theme itself"):
        svg.Theme.from_toml("[dark.frame]\nsize = 1\n")


def test_extends_merges_data(tmp_path: Path) -> None:
    (tmp_path / "base.toml").write_text(FILE, encoding="utf-8")
    (tmp_path / "child.toml").write_text('extends = "base.toml"\n[frame]\nsize = "10in"\n', encoding="utf-8")
    child = svg.Theme.open(tmp_path / "child.toml")
    assert child.data.frame.size == svg.Length("10in") and child.data.frame.title.text == "Sticker pack"
    assert child.replace(data={"frame": None}).data.frame.size == svg.Length("20in")


def test_data_writes_back(theme: svg.Theme) -> None:
    assert svg.Theme.from_toml(theme.to_toml()) == theme
    variant = theme.replace(data={"frame": {"size": "10in", "title": None}, "extra": {"deep": {"x": [1, 2]}},
                                  "top": "yes"})
    text = variant.to_toml()
    assert 'version = 3\ntop = "yes"\n' in text and 'size = "10in"' in text and "[frame.title]" not in text
    assert "[extra.deep]\nx = [1, 2]" in text and svg.Theme.from_toml(text) == variant
    fresh = svg.themes.default.replace(data={"frame": {"size": "10in"}, "top": 1}).to_toml()
    assert fresh == 'name = "default"\nextends = "default"\ntop = 1\n\n[frame]\nsize = "10in"\n'


@pytest.mark.parametrize(("table", "known"), [("pallete", "palette"), ("role", "roles"), ("dimension", "dimensions"),
                                              ("font", "fonts"), ("motions", "motion")])
def test_tables_named_like_known_ones_warn(table: str, known: str) -> None:
    with pytest.warns(UserWarning, match=rf"\[{table}\] is read as a table of your own; did you mean '{known}'"):
        theme = svg.Theme.from_toml(f"[{table}]\nx = 1\n")
    assert theme.data[f"{table}.x"] == 1


def test_other_tables_do_not_warn() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert svg.Theme.from_toml("frame = 1\n[layout]\ncolumns = 2\n[brand]\nx = 1\n").data.layout.columns == 2


def test_keys_list_data(theme: svg.Theme) -> None:
    rows = {row.key: row for row in theme.keys("frame")}
    assert (rows["frame.size"].kind, rows["frame.half"].kind, rows["frame.title.show"].kind) == (
        "length", "number", "boolean")
    assert rows["frame.sizes"].kind == "list" and rows["frame.label"].kind == "text"
    assert theme.explain("frame.half").splitlines() == ["frame.half = ={frame.size} / 2 = 960.0  (pack)",
                                                        "  frame.size = 20in  (pack)"]


def test_file_check_reports_data_problems(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_text('[pallete]\nink = "red"\n[frame]\nsize = "20in"\nhalf = "={frame.sise} / 2"\n'
                    'quarter = "={frame.half} / 2"\nBad = 1\n[dimensions]\ngap = "={frame.size} / 80"\n',
                    encoding="utf-8")
    problems = [str(problem) for problem in svg.Theme.check(path)]
    assert problems[0] == "pallete: read as a table of your own; did you mean 'palette'?"
    assert problems[1].startswith("frame.Bad: invalid key 'Bad'")
    assert problems[2].startswith("frame.half: unknown reference {frame.sise}; did you mean {frame.size}")
    assert problems[3:] == ["frame.quarter: uses frame.half, which has an error"]
