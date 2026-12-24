from __future__ import annotations

import warnings
from importlib import metadata

import pytest

import svgwriter as svg
from svgwriter._internal._presets import KINDS
from svgwriter._internal._registry import Registry
from svgwriter.formats._format import FORMATS

pytestmark = pytest.mark.pure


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

    def test_built_ins_remember_the_module_that_registered_them(self) -> None:
        widgets: Registry[object] = Registry("widget")
        widgets._add_builtin("knob", 3.5)
        assert widgets.origins == {"knob": __name__}
        with pytest.raises(ValueError, match=rf"widget 'knob' is already registered by {__name__} \(built in\)"):
            widgets.register(2.5, name="knob")
        widgets.register(1.5, name="dial")
        widgets.seal()
        assert widgets.origins["dial"] == __name__

    def test_library_data_entries_name_their_module(self) -> None:
        with pytest.raises(ValueError, match=r"size 'a4' is already registered by svgwriter\.model\.units\.sizes \(built in\)"):
            svg.registry.size("a4", 1, 1)

    def test_taken_names_and_replacements(self) -> None:
        widgets: Registry[object] = Registry("widget")
        widgets._add_builtin("knob", print)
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
        widgets._add_builtin("knob", print)
        monkeypatch.setattr(metadata, "entry_points", pytest.fail)
        assert widgets.get("knob") is print

    def test_every_registry_has_the_same_methods(self) -> None:
        for kind, registry in _kinds().items():
            assert isinstance(registry, Registry) and registry.adds == f"svg.registry.{kind}"
            assert registry.group == f"svgwriter.{kind}"
            for method in ("register", "list", "get", "find", "unregister"):
                assert callable(getattr(registry, method))
            names = registry.list()
            assert names and registry.get(names[0]) is not None or registry is svg.registry.font

    def test_every_registry_lives_under_svg_registry(self) -> None:
        found = set(map(id, _kinds().values()))
        for registry in (*KINDS.values(), FORMATS, svg.registry.theme, svg.registry.renderer,
                         svg.registry.project_preset):
            assert id(registry) in found
        assert {"format", "theme", "renderer", "project_preset", "event", "converter"} <= set(_kinds())
        assert {"format", "theme", "renderer", "project_preset"} <= set(dir(svg.registry))

    def test_catalogs_look_up_but_do_not_register(self) -> None:
        for catalog, registry in ((svg.themes, svg.registry.theme), (svg.renderers, svg.registry.renderer),
                                    (svg.Project.presets, svg.registry.project_preset)):
            assert catalog.list() == registry.list() and not hasattr(catalog, "register")
            assert catalog.get(catalog.list()[0]) is registry.get(registry.list()[0])
        assert svg.themes.paper is svg.themes.get("paper") and "paper" in dir(svg.themes)
        with pytest.raises(svg.errors.UnknownNameError, match="did you mean 'paper'"):
            svg.themes.papr  # noqa: B018
        assert not hasattr(svg.formats, "register") and not hasattr(svg.formats, "unregister")


def test_top_level_typos_suggest() -> None:
    with pytest.raises(AttributeError, match="did you mean 'circle'"):
        svg.circel  # noqa: B018


def _kinds() -> dict[str, Registry[object]]:
    """Every registry under ``svg.registry`` by kind."""
    return {name: getattr(svg.registry, name) for name in svg.registry.list()}


def _registries() -> list[Registry[object]]:
    return list(_kinds().values())


@pytest.mark.parametrize("registry", _registries(), ids=lambda registry: registry.kind)
def test_unknown_names_raise_one_error_with_one_message(registry: Registry[object]) -> None:
    with pytest.raises(svg.errors.UnknownNameError) as raised:
        registry.get("zzz_unknown")
    message = str(raised.value)
    assert message.startswith(f"unknown {registry.kind} 'zzz_unknown'") and message.endswith(f"({registry.adds} adds one)")
    assert isinstance(raised.value, KeyError) and isinstance(raised.value, ValueError)
    assert not isinstance(raised.value, AttributeError)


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
    with pytest.raises(KeyError, match="unknown theme 'papr'; did you mean 'paper'"):
        svg.themes.get("papr")
    assert not hasattr(element.effect, "neonn") and getattr(svg.filters, "glowy", None) is None


def test_accessors_list_presets_not_plumbing() -> None:
    names = dir(svg.rect(0, 0, 1, 1).effect)
    assert "neon" in names and "apply" in names and "registry" not in names and "target" not in names


@pytest.mark.parametrize("make", [lambda: svg.Callout("x", shape="zzz"), lambda: svg.paths.callout(0, 0, 1, 1, tail=(5, 5), shape="zzz")])
def test_unknown_callout_shape_lists_every_preset(make) -> None:
    with pytest.raises(svg.errors.UnknownNameError) as raised:
        make()
    assert all(repr(name) in str(raised.value) for name in svg.registry.callout.list())


def test_large_registry_suggests_without_listing_every_name() -> None:
    assert "one of" not in svg.registry.effect._unknown("neonn")


@pytest.mark.parametrize("lookup", [lambda: svg.registry.icon.get("hart"), lambda: svg.registry.filter.get("glw"),
                                    lambda: svg.rect(0, 0, 1, 1, filter="glw"), lambda: svg.colors.get("tomatoe")],
                         ids=["icon", "filter", "filter-keyword", "color"])
def test_a_name_lookup_is_no_attribute_error(lookup) -> None:
    with pytest.raises(svg.errors.UnknownNameError) as caught:
        lookup()
    assert isinstance(caught.value, (KeyError, ValueError)) and not isinstance(caught.value, AttributeError)


@pytest.mark.parametrize(("owner", "name"), [(lambda: svg.icons, "hart"), (lambda: svg.filters, "glw"),
                                             (lambda: svg.colors, "tomatoe"), (lambda: svg.components, "nope"),
                                             (lambda: svg.rect(0, 0, 1, 1).effect, "neonn"),
                                             (lambda: svg.text("a").animate, "fade_inn"), (lambda: svg.themes, "nah")],
                         ids=["icons", "filters", "colors", "components", "effect", "animate", "themes"])
def test_a_name_read_as_an_attribute_is_a_member_error(owner, name: str) -> None:
    catalog = owner()
    assert not hasattr(catalog, name) and getattr(catalog, name, None) is None
    with pytest.raises(svg.errors.UnknownMemberError, match="did you mean|unknown"):
        getattr(catalog, name)


def test_a_property_looking_a_name_up_does_not_hide_the_error() -> None:
    class Holder:
        @property
        def shape(self) -> object:
            return svg.registry.callout.get("missing")

    with pytest.raises(svg.errors.UnknownNameError):
        getattr(Holder(), "shape", None)
