"""``vs.registry``: every kind reachable by name, with the same register, list, get and unregister."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

import vecscript as vs
from vecscript._internal._presets import KINDS


def _animation(motion: vs.types.Motion, *, height: float = 8) -> vs.types.Motion:
    return motion.translate(0, -height)


def _element(**options: Any) -> vs.Element:
    return vs.rect(0, 0, 4, 4, **options)


def _definition(**options: Any) -> vs.Element:
    return vs.LinearGradient(**options)


def _effect(element: vs.Element) -> vs.Element:
    return element


def _interaction(element: vs.Element) -> None:
    element.interact.hover(stroke="gold")


def _path_effect(data: vs.PathData) -> vs.PathData:
    return data


class _Converter(vs.formats.Converter):
    def to(self, document: vs.Document) -> str:
        return "converted"


def _shape_3d(**options: Any) -> Any:
    return vs.scene3d.box(**options)


def _material() -> Any:
    return vs.scene3d.Flat("teal")


class _MeshFormat(vs.scene3d.MeshFormat):
    extensions = (".zz3d",)


class _MapProvider(vs.geo.MapProvider):
    attribution = "test"


def _renderer_3d(job: Any) -> Any:
    return vs.scene3d.renderers.RenderResult([vs.rect(0, 0, job.width, job.height)])


ENTRIES: dict[str, Any] = {
    "animation": _animation, "shape": _element, "pattern": _definition,
    "filter": _definition, "gradient": _definition, "marker": _definition, "effect": _effect,
    "interaction": _interaction, "path_effect": _path_effect, "converter": _Converter,
    "shape3d": _shape_3d, "material": _material, "mesh_format": _MeshFormat, "renderer3d": _renderer_3d,
    "map_provider": _MapProvider,
}
"""A sample entry per decorator kind (sizes, fonts, events and interpolators register differently)."""


def test_every_kind_is_reachable_by_name() -> None:
    assert set(KINDS) == {*ENTRIES, "size", "font", "interpolator", "event"}
    for kind, registry in KINDS.items():
        assert getattr(vs.registry, kind) is registry and registry.kind == kind
        assert registry.adds == f"vs.registry.{kind}" and registry.group == f"vecscript.{kind}"
    assert "registry" in vs.__all__ and "registry" in dir(vs)


def test_every_kind_has_one_tag() -> None:
    tags = ("components", "presets", "effects", "platform")
    tagged = [kind for tag in tags for kind in vs.registry.list(tag)]
    assert sorted(tagged) == vs.registry.list() == sorted(set(tagged))
    assert set(vs.registry.list()) == set(dir(vs.registry)) - {"list"}
    with pytest.raises(vs.errors.UnknownNameError, match="the tags are 'components'"):
        vs.registry.list("colours")


def test_the_old_name_is_gone() -> None:
    with pytest.raises(AttributeError):
        vs.preset  # noqa: B018
    assert "preset" not in dir(vs)


@pytest.mark.parametrize("kind", list(ENTRIES))
def test_decorator_and_call_forms(kind: str) -> None:
    registry = getattr(vs.registry, kind)
    entry = ENTRIES[kind]
    decorated = registry(name="zz_decorated")(entry)
    called = registry.register(entry, name="zz_called")
    try:
        assert {"zz_decorated", "zz_called"} <= set(registry.list())
        assert registry.get("zz_decorated") is not None and "zz_called" in registry
        assert decorated is not None and called is not None
    finally:
        registry.unregister("zz_decorated")
        registry.unregister("zz_called")
    assert "zz_called" not in registry.list()
    with pytest.raises(vs.errors.UnknownNameError, match=rf"\(vs\.registry\.{kind} adds one\)"):
        registry.get("zz_called")


def test_events_register_by_call() -> None:
    event = vs.registry.event("zz-tap", svg_event="click")
    try:
        assert event == vs.types.Event("zz-tap", "click") and vs.registry.event.get("zz-tap") is event
    finally:
        vs.registry.event.unregister("zz-tap")


def test_sizes_register_by_call() -> None:
    vs.registry.size("zz-card", 30, 20)
    try:
        assert "zz-card" in vs.registry.size.list() and vs.registry.size.get("zz-card") is not None
    finally:
        vs.registry.size.unregister("zz-card")


@pytest.mark.parametrize("kind", list(ENTRIES))
def test_plugins_load_from_entry_points(kind: str, entry_point: Callable[..., None]) -> None:
    registry = getattr(vs.registry, kind)
    entry_point(registry, "zz_plugin", ENTRIES[kind])
    try:
        assert "zz_plugin" in registry.list() and registry.get("zz_plugin") is not None
    finally:
        registry.unregister("zz_plugin")


def test_the_namespace_lists_only_the_registries() -> None:
    names = set(dir(vs.registry))
    assert names == {*KINDS, "list", "callout", "clipboard_format", "component", "format", "project_preset", "renderer", "theme", "color_space",
                     "profile", "colormap", "icon", "video_backend"}
    assert all(name.islower() for name in names)
