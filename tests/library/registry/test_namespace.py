"""``svg.registry``: every kind reachable by name, with the same register, list, get and unregister."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._presets import KINDS


def _animation(motion: svg.types.Motion, *, height: float = 8) -> svg.types.Motion:
    return motion.translate(0, -height)


def _element(**options: Any) -> svg.Element:
    return svg.rect(0, 0, 4, 4, **options)


def _definition(**options: Any) -> svg.Element:
    return svg.LinearGradient(**options)


def _effect(element: svg.Element) -> svg.Element:
    return element


def _interaction(element: svg.Element) -> None:
    element.interact.hover(stroke="gold")


def _path_effect(data: svg.PathData) -> svg.PathData:
    return data


class _Converter(svg.formats.Converter):
    def to(self, document: svg.Document) -> str:
        return "converted"


def _shape_3d(**options: Any) -> Any:
    return svg.scene3d.box(**options)


def _material() -> Any:
    return svg.scene3d.Flat("teal")


class _MeshFormat(svg.scene3d.MeshFormat):
    extensions = (".zz3d",)


def _renderer_3d(job: Any) -> Any:
    return svg.scene3d.renderers.RenderResult([svg.rect(0, 0, job.width, job.height)])


ENTRIES: dict[str, Any] = {
    "animation": _animation, "shape": _element, "pattern": _definition,
    "filter": _definition, "gradient": _definition, "marker": _definition, "effect": _effect,
    "interaction": _interaction, "path_effect": _path_effect, "converter": _Converter,
    "shape3d": _shape_3d, "material": _material, "mesh_format": _MeshFormat, "renderer3d": _renderer_3d,
}
"""A sample entry per decorator kind (sizes, fonts, events and interpolators register differently)."""


def test_every_kind_is_reachable_by_name() -> None:
    assert set(KINDS) == {*ENTRIES, "size", "font", "interpolator", "event"}
    for kind, registry in KINDS.items():
        assert getattr(svg.registry, kind) is registry and registry.kind == kind
        assert registry.adds == f"svg.registry.{kind}" and registry.group == f"svgwriter.{kind}"
    assert "registry" in svg.__all__ and "registry" in dir(svg)


def test_every_kind_has_one_tag() -> None:
    tags = ("components", "presets", "effects", "platform")
    tagged = [kind for tag in tags for kind in svg.registry.list(tag)]
    assert sorted(tagged) == svg.registry.list() == sorted(set(tagged))
    assert set(svg.registry.list()) == set(dir(svg.registry)) - {"list"}
    with pytest.raises(svg.errors.UnknownNameError, match="the tags are 'components'"):
        svg.registry.list("colours")


def test_the_old_name_is_gone() -> None:
    with pytest.raises(AttributeError):
        svg.preset  # noqa: B018
    assert "preset" not in dir(svg)


@pytest.mark.parametrize("kind", list(ENTRIES))
def test_decorator_and_call_forms(kind: str) -> None:
    registry = getattr(svg.registry, kind)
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
    with pytest.raises(svg.errors.UnknownNameError, match=rf"\(svg\.registry\.{kind} adds one\)"):
        registry.get("zz_called")


def test_events_register_by_call() -> None:
    event = svg.registry.event("zz-tap", svg_event="click")
    try:
        assert event == svg.types.Event("zz-tap", "click") and svg.registry.event.get("zz-tap") is event
    finally:
        svg.registry.event.unregister("zz-tap")


def test_sizes_register_by_call() -> None:
    svg.registry.size("zz-card", 30, 20)
    try:
        assert "zz-card" in svg.registry.size.list() and svg.registry.size.get("zz-card") is not None
    finally:
        svg.registry.size.unregister("zz-card")


@pytest.mark.parametrize("kind", list(ENTRIES))
def test_plugins_load_from_entry_points(kind: str, entry_point: Callable[..., None]) -> None:
    registry = getattr(svg.registry, kind)
    entry_point(registry, "zz_plugin", ENTRIES[kind])
    try:
        assert "zz_plugin" in registry.list() and registry.get("zz_plugin") is not None
    finally:
        registry.unregister("zz_plugin")


def test_the_namespace_lists_only_the_registries() -> None:
    names = set(dir(svg.registry))
    assert names == {*KINDS, "list", "callout", "clipboard_format", "component", "format", "project_preset", "renderer", "theme", "color_space",
                     "profile", "colormap", "icon", "video_backend"}
    assert all(name.islower() for name in names)
