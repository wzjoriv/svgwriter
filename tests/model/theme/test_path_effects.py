from __future__ import annotations

import warnings

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError

LIGHT = svg.themes.get("default")


def _rough(**options: object) -> svg.Theme:
    effect = {"name": "roughen", **options} if options else "roughen"
    return LIGHT.replace(roles={"box": {"path_effect": effect}})


def test_role_path_effect_redraws_shapes_at_output_and_restores() -> None:
    doc = svg.Document(100, 60, theme=_rough(deviation=2))
    box = doc.rect(10, 10, 50, 30, id="card").as_role("box")
    box.add(svg.Title("tip"))
    text = doc.to_string()
    assert '<path id="card" d="M' in text and "<rect" not in text and "<title>tip</title>" in text
    assert doc.root[-1] is box and box.tag == "rect" and box.children[0].parent is box


def test_path_effect_matches_the_element_method() -> None:
    doc = svg.Document(100, 60, theme=_rough(seed=4))
    rect = doc.rect(10, 10, 50, 30).as_role("box")
    expected = str(rect.path_effect("roughen", seed=4).d)
    assert f'd="{expected}"' in doc.to_string()


def test_shapes_get_their_own_seed_and_text_is_left_alone() -> None:
    doc = svg.Document(200, 60, theme=_rough())
    doc.rect(10, 10, 50, 30).as_role("box")
    doc.rect(110, 10, 50, 30).as_role("box").translate(-100, 0)
    doc.text("hi", x=0, y=50).as_role("box")
    paths = [element for element in svg.io.parse(doc.to_string()).iter() if element.tag == "path"]
    assert len(paths) == 2 and str(paths[0].d) != str(paths[1].d)
    assert "<text" in doc.to_string()


def test_path_effect_lengths_follow_the_page() -> None:
    doc = svg.Document(size="a6", theme=_rough(segment="4mm", deviation=0, seed=1))
    rect = doc.rect(10, 10, 40, 20).as_role("box")
    assert f'd="{rect.path_effect("roughen", 4, 0, seed=1).d}"' in doc.to_string()


def test_validation_suggests_names_and_options() -> None:
    with pytest.raises(ThemeError, match=r"roles.box.path-effect: unknown path effect 'roughn'; did you mean 'roughen'"):
        LIGHT.replace(roles={"box": {"path_effect": "roughn"}})
    with pytest.raises(ThemeError, match=r"has no option 'deviaton'; did you mean 'deviation'"):
        _rough(deviaton=2)
    with pytest.raises(ThemeError, match=r"path-effect: this table has no name key, so it looks like a child role; .*"
                                         r"like \{name = \"roughen\", deviation = 2\}"):
        LIGHT.replace(roles={"box": {"path_effect": {"deviation": 2}}})
    with pytest.raises(ThemeError, match="state cannot add an effect"):
        LIGHT.replace(roles={"button": {"fill": "red"}, "button.hover": {"path_effect": "roughen"}})
    from svgwriter.model.theme.sheet import themed_properties

    with pytest.raises(ThemeError, match="a path effect belongs in a theme role"):
        themed_properties(LIGHT, "hover", {"path-effect": "{palette.x}"})


def test_accessor_equality_none_and_file_round_trip() -> None:
    theme = _rough(deviation=2)
    assert dict(theme.path_effect("box")) == {"name": "roughen", "deviation": 2}
    assert theme.replace(roles={"box": {"path_effect": "none"}}).path_effect("box") is None
    assert theme != LIGHT and theme == _rough(deviation=2)
    text = theme.to_toml()
    assert 'path-effect = {name = "roughen", deviation = 2}' in text
    assert svg.Theme.from_toml(text) == theme
    kept = svg.Theme.from_toml('[roles.box]\npath_effect = "roughen"  # wobbly\n')
    assert kept.path_effect("box")["name"] == "roughen"
    assert kept.replace(palette={"primary": "red"}).to_toml().count("roughen") == 1


def test_sketch_theme_renders_rough_outlines() -> None:
    sketch = svg.themes.get("sketch")
    assert sketch.path_effect("box")["name"] == "roughen" and sketch.path_effect("text") is None
    assert "stroke-dasharray" in sketch.style("grid")
    doc = svg.Document(160, 100, theme="sketch")
    doc.rect(10, 10, 60, 40).as_role("box")
    doc.circle(110, 30, 20).as_role("shape")
    doc.line(0, 90, 160, 90).as_role("grid")
    doc.text("Plan", x=10, y=80).as_role("title")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        text = doc.to_string()
        image = doc.rasterize()
    assert text.count("<path") == 2 and "<line" in text and "cursive" in text
    assert image.shape[:2] == (100, 160)
