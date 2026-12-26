"""The ``[dimensions]`` table and its schema: units, references, expressions, kinds and their errors."""

from __future__ import annotations

import pytest

import vecscript as vs
from vecscript.errors import ThemeError
from vecscript.model.theme._cycles import CycleError
from vecscript.model.theme._schema import check_typed, read_schema
from vecscript.model.theme.fonts import Fonts

DEFAULT = vs.themes.get("default")


def _values(text: str) -> float:
    raise AssertionError(f"no expression expected, got {text!r}")


def typed(spec: dict, value: object) -> object:
    found = read_schema({"dimensions": {"key": spec}}, "test")["dimensions.key"]
    return check_typed(found, "dimensions.key", value, lambda text, units: _values(text),
                       lambda path: DEFAULT.dimensions[path.removeprefix("dimensions.")], 16.0)


class TestResolution:
    def test_component_keys_follow_the_base_keys(self) -> None:
        soft = DEFAULT.replace(dimensions={"radius": 14, "padding": 20})
        assert soft.dimensions["code.radius"] == 12
        assert soft.dimensions["code.padding"] == 20
        assert soft.dimensions["callout.radius"] == 14

    def test_a_component_key_overrides_alone(self) -> None:
        theme = DEFAULT.replace(dimensions={"code.radius": 1})
        assert theme.dimensions["code.radius"] == 1
        assert theme.dimensions["callout.radius"] == DEFAULT.dimensions["radius"]

    @pytest.mark.parametrize(("written", "value"), [
        ("4pt", 5.3333), ("2em", 28.0), ("1in", 96.0), ("=max(2, {dimensions.gap})", 8),
    ])
    def test_units_and_expressions(self, written: str, value: float) -> None:
        assert DEFAULT.replace(dimensions={"radius": written}).dimensions["radius"] == pytest.approx(value)

    def test_dimension_reads_one_key(self) -> None:
        assert DEFAULT.dimension("code.radius") == DEFAULT.dimensions["code.radius"]
        with pytest.raises(ThemeError, match="code.radius"):
            DEFAULT.dimension("code.radiuss")

    @pytest.mark.parametrize("name", vs.themes.list())
    def test_sides_keep_the_dimensions(self, name: str) -> None:
        theme = vs.themes.get(name)
        for side in (theme.dark, theme.light):
            if side is not None:
                assert dict(side.dimensions) == dict(theme.dimensions)

    def test_dimensions_round_trip_through_toml(self) -> None:
        soft = DEFAULT.replace(name="soft", dimensions={"radius": "3mm", "code.padding": "={dimensions.gap} * 2"})
        text = soft.to_toml()
        assert "[dimensions]" in text
        again = vs.Theme.from_toml(text)
        assert dict(again.dimensions) == dict(soft.dimensions)
        assert "[dimensions]" not in DEFAULT.replace(name="plain").to_toml()


class TestErrors:
    @pytest.mark.parametrize(("dimensions", "message"), [
        ({"radius": -1}, "dimensions.radius: -1 is out of range; use a length 0 or more"),
        ({"chart.bar.gap": 1.5}, "dimensions.chart.bar.gap: 1.5 is out of range; use a ratio from 0 to 0.9"),
        ({"chart.axis.tick_rotation": "1s"}, "'s' is not a unit of an angle in degrees; write it in deg, rad"),
        ({"code.line_height": "4px"}, "'px' is not a unit of a number; write a plain number"),
        ({"radius": "#fff"}, "dimensions.radius: expected a length, got '#fff'"),
        ({"radiuss": 3}, "unknown key 'radiuss'; did you mean 'radius' or 'code.radius' or 'callout.radius'?"),
    ])
    def test_bad_values_name_the_key(self, dimensions: dict, message: str) -> None:
        with pytest.raises(ThemeError) as caught:
            DEFAULT.replace(dimensions=dimensions)
        assert message in str(caught.value)

    def test_cycles_show_the_loop(self) -> None:
        with pytest.raises(CycleError, match=r"dimensions.radius -> dimensions.padding -> dimensions.radius"):
            DEFAULT.replace(dimensions={"radius": "{dimensions.padding}", "padding": "{dimensions.radius}"})

    def test_motion_choice_lists_the_choices(self) -> None:
        with pytest.raises(ThemeError, match="motion.easing: unknown choice 'bouncy'; use one of linear"):
            DEFAULT.replace(motion={"easing": "bouncy"})


class TestKinds:
    @pytest.mark.parametrize(("spec", "value", "result"), [
        ({"kind": "ratio"}, "25%", 0.25),
        ({"kind": "duration"}, "250ms", 0.25),
        ({"kind": "angle"}, "0.5turn", 180.0),
        ({"kind": "integer", "min": 1}, 3, 3),
        ({"kind": "length"}, "1em", 16.0),
        ({"kind": "length"}, "{dimensions.radius}", 8),
        ({"kind": "choice", "choices": ["round", "square"]}, "round", "round"),
        ({"kind": "list", "items": "length", "length": [2, 2]}, [1, "2px"], [1, 2.0]),
    ])
    def test_values_of_each_kind(self, spec: dict, value: object, result: object) -> None:
        found = typed(spec, value)
        assert found == result if isinstance(result, str) else found == pytest.approx(result)

    @pytest.mark.parametrize(("spec", "value", "message"), [
        ({"kind": "integer"}, 2.5, "expected a whole number, got 2.5"),
        ({"kind": "list", "items": "length", "length": [2, 2]}, [1], "expected 2 to 2 items, got 1"),
        ({"kind": "list", "items": "length"}, [1, "x"], "dimensions.key.2: expected a length, got 'x'"),
        ({"kind": "choice", "choices": ["round", "square"]}, "rnd", "unknown choice 'rnd'"),
        ({"kind": "ratio", "min": 0, "max": 1}, "150%", "1.5 is out of range"),
        ({"kind": "duration"}, True, "expected a number of seconds, got True"),
    ])
    def test_wrong_values_of_each_kind(self, spec: dict, value: object, message: str) -> None:
        with pytest.raises(ThemeError) as caught:
            typed(spec, value)
        assert message in str(caught.value)

    @pytest.mark.parametrize(("table", "message"), [
        ({"dimensions": {"key": {"kind": "size"}}}, "kind must be one of"),
        ({"dimensions": {"key": {"kind": "length", "mni": 0}}}, "unknown field 'mni'"),
        ({"dimensions": {"key": {"kind": "list"}}}, "a list names the kind of its items"),
        ({"dimensions": {"key": {"kind": "choice"}}}, "a choice lists its choices"),
        ({"dimension": {"key": {"kind": "length"}}}, "unknown section 'dimension'"),
    ])
    def test_bad_schema(self, table: dict, message: str) -> None:
        with pytest.raises(ThemeError, match=message):
            read_schema(table, "test")


class TestKeys:
    def test_keys_show_written_value_and_origin(self) -> None:
        row = vs.themes.paper.keys("dimensions.code.radius")[0]
        assert (row.written, row.value, row.origin, row.kind) == ("={dimensions.radius} - 2", 6, "library/code",
                                                                  "length")
        assert row.is_formula and row.note

    def test_keys_name_the_theme_that_sets_a_key(self) -> None:
        soft = DEFAULT.replace(name="soft", dimensions={"radius": 14})
        assert soft.keys("dimensions.radius")[0].origin == "soft"
        assert soft.keys("dimensions.code.radius")[0].value == 12

    def test_prefix_keeps_one_section(self) -> None:
        assert {row.key.split(".")[0] for row in DEFAULT.keys("motion")} == {"motion"}
        assert DEFAULT.keys("palette.primary")[0].kind == "color"

    def test_explain_walks_the_references(self) -> None:
        assert DEFAULT.explain("dimensions.code.radius").splitlines() == [
            "dimensions.code.radius = ={dimensions.radius} - 2 = 6  (library/code)",
            "  dimensions.radius = 8  (default)",
        ]

    def test_explain_suggests_close_keys(self) -> None:
        with pytest.raises(ThemeError, match="did you mean"):
            DEFAULT.explain("dimensions.code.radiuss")


class TestCheck:
    def test_every_problem_at_once(self, tmp_path) -> None:
        path = tmp_path / "brand.toml"
        path.write_text('[palette]\nprimary = "#ff"\naccent = "{palette.primary}"\n'
                        '[dimensions]\nradiuss = 3\nradius = -1\n', encoding="utf-8")
        found = [str(problem) for problem in vs.Theme.check(path)]
        assert "palette.primary: invalid hex color: '#ff'" in found
        assert "palette.accent: uses palette.primary, which has an error" in found
        assert any(line.startswith("dimensions.radiuss: unknown key; did you mean 'radius'") for line in found)
        assert any(line.startswith("dimensions.radius: -1 is out of range") for line in found)

    def test_a_role_problem_names_the_property_path_once(self, tmp_path) -> None:
        path = tmp_path / "brand.toml"
        path.write_text('[roles.box]\nfil = "red"\n', encoding="utf-8")
        (problem,) = vs.Theme.check(path)
        assert problem.key == "roles.box.fil"
        assert str(problem) == "roles.box.fil: unknown property 'fil'; did you mean 'fill' or 'filter'?"

    def test_a_good_file_has_no_problems(self, tmp_path) -> None:
        path = tmp_path / "soft.toml"
        DEFAULT.replace(name="soft", dimensions={"radius": 14}).save(path)
        assert vs.Theme.check(path) == []

    def test_bad_toml(self, tmp_path) -> None:
        path = tmp_path / "broken.toml"
        path.write_text("[palette\n", encoding="utf-8")
        assert len(vs.Theme.check(path)) == 1

    def test_package_keys_are_refused(self, tmp_path) -> None:
        path = tmp_path / "brand.toml"
        path.write_text('[schema.dimensions]\nradius = {kind = "length"}\n', encoding="utf-8")
        assert any("only the built-in theme files use it" in str(problem) for problem in vs.Theme.check(path))


class TestBuiltinFiles:
    def test_default_fonts_match_fonts_defaults(self) -> None:
        assert DEFAULT.fonts.to_dict() == Fonts().to_dict()

    @pytest.mark.parametrize(("name", "dark", "light"), [
        ("default", "Default Dark", "Default"), ("paper", "Noir", "Paper"), ("dracula", "Dracula", "Alucard"),
        ("one", "One Dark", "One Light"), ("print", "Default Dark", "Print"),
    ])
    def test_side_labels(self, name: str, dark: str, light: str) -> None:
        theme = vs.themes.get(name)
        assert (theme.dark.label, theme.light.label) == (dark, light)
        assert theme.side("dark") is theme.dark and theme.side("light") is theme.light

    @pytest.mark.parametrize("name", vs.themes.list())
    def test_every_family_has_a_label_and_both_sides(self, name: str) -> None:
        theme = vs.themes.get(name)
        assert theme.label
        assert not theme.side("light").is_dark
        assert theme.side("dark").is_dark
