from __future__ import annotations

import warnings
from importlib import metadata

import pytest

import svgwriter as svg
from svgwriter._internal._registry import Registry
from svgwriter.formats._format import FORMATS


def _points(*items: tuple[str, str]) -> list[metadata.EntryPoint]:
    return [metadata.EntryPoint(name, value, "svgwriter.widget") for name, value in items]


class TestRegistry:
    def test_decorator_forms_and_lookups(self) -> None:
        widgets: Registry[object] = Registry("widget")

        @widgets.register
        def knob() -> None: ...

        @widgets(name="slider")
        def anything() -> None: ...

        widgets.register(len, name="count")
        assert widgets.list() == ["knob", "slider", "count"] and widgets.get("slider") is anything
        assert "knob" in widgets and len(widgets) == 3 and "count" in repr(widgets)
        assert widgets.unregister("count") is len and "count" not in widgets

    def test_taken_names_and_replacements(self) -> None:
        widgets: Registry[object] = Registry("widget")
        widgets.add_builtin("knob", print)
        with pytest.raises(ValueError, match=r"widget 'knob' is already registered by builtins.print \(built in\)"):
            widgets.register(len, name="knob")
        widgets.register(len, name="knob", replace=True)
        assert widgets.get("knob") is len
        widgets.unregister("knob")
        assert widgets.get("knob") is print
        with pytest.raises(KeyError, match="built in; replace it"):
            widgets.unregister("knob")

    def test_unknown_names(self) -> None:
        widgets: Registry[object] = Registry("widget")
        widgets.register(print, name="slider")
        with pytest.raises(svg.errors.UnknownNameError, match="unknown widget 'slidr'; did you mean 'slider'") as raised:
            widgets.get("slidr")
        assert isinstance(raised.value, KeyError) and isinstance(raised.value, ValueError)
        assert str(raised.value).startswith("unknown")
        with pytest.raises(TypeError, match="has no name"):
            widgets.register(3)

    def test_builtins_load_lazily(self) -> None:
        loaded = []
        widgets: Registry[object] = Registry("widget", lambda: loaded.append(widgets.register(print, name="knob")))
        assert not loaded
        assert widgets.list() == ["knob"] and widgets.state() == {}
        with pytest.raises(KeyError, match="built in"):
            widgets.unregister("knob")

    def test_entry_points(self, monkeypatch: pytest.MonkeyPatch) -> None:
        widgets: Registry[object] = Registry("widget")
        points = _points(("count", "builtins:len"), ("broken", "no_such_module:thing"))
        monkeypatch.setattr(metadata, "entry_points", lambda group: points if group == widgets.group else [])
        assert widgets.group == "svgwriter.widget"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            assert widgets.get("count") is len
            assert widgets.list() == ["count"] and widgets.find("missing") is None
        assert len(caught) == 1 and "widget plugin 'broken'" in str(caught[0].message)

    def test_builtin_lookups_skip_entry_points(self, monkeypatch: pytest.MonkeyPatch) -> None:
        widgets: Registry[object] = Registry("widget")
        widgets.add_builtin("knob", print)
        monkeypatch.setattr(metadata, "entry_points", pytest.fail)
        assert widgets.get("knob") is print

    def test_every_registry_has_the_same_methods(self) -> None:
        registries = [*svg.registry.KINDS.values(), svg.themes, FORMATS, svg.renderers, svg.project.presets]
        for registry in registries:
            assert isinstance(registry, Registry) and registry.group == f"svgwriter.{registry.kind}" or \
                registry is svg.project.presets
            names = registry.list()
            assert names and registry.get(names[0]) is not None or registry is svg.registry.font
        assert svg.project.presets.group == "svgwriter.project_preset"


def test_top_level_typos_suggest() -> None:
    with pytest.raises(AttributeError, match="did you mean 'circle'"):
        svg.circel  # noqa: B018


def _registries() -> list[Registry[object]]:
    from svgwriter.tools.cli import commands

    return [*svg.registry.KINDS.values(), svg.themes, FORMATS, svg.renderers, commands, svg.project.presets]


@pytest.mark.parametrize("registry", _registries(), ids=lambda registry: registry.kind)
def test_unknown_names_raise_one_error_with_one_message(registry: Registry[object]) -> None:
    with pytest.raises(svg.errors.UnknownNameError) as raised:
        registry.get("zzz_unknown")
    message = str(raised.value)
    assert message.startswith(f"unknown {registry.kind} 'zzz_unknown'") and message.endswith(f"({registry.adds} adds one)")
    assert isinstance(raised.value, KeyError) and isinstance(raised.value, ValueError)
    assert isinstance(raised.value, AttributeError)


def test_every_access_style_raises_the_same_error() -> None:
    element = svg.rect(0, 0, 1, 1)
    expected = "unknown effect 'neonn'; did you mean 'neon'? (svg.registry.effect adds one)"
    for lookup in (lambda: element.effect.neonn, lambda: element.effect("neonn"), lambda: svg.registry.effect.get("neonn"),
                   lambda: svg.effects.neonn):
        with pytest.raises(svg.errors.UnknownNameError) as raised:
            lookup()
        assert str(raised.value) == expected
    with pytest.raises(AttributeError, match="did you mean 'glow'"):
        svg.filters.glowy  # noqa: B018
    with pytest.raises(KeyError, match="unknown theme 'drak'; did you mean 'dark'"):
        svg.themes.get("drak")
    assert not hasattr(element.effect, "neonn") and getattr(svg.filters, "glowy", None) is None


def test_accessors_list_presets_not_plumbing() -> None:
    names = dir(svg.rect(0, 0, 1, 1).effect)
    assert "neon" in names and "apply" in names and "registry" not in names and "target" not in names
