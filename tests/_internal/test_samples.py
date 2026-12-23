"""Registered samples: each shape, path effect and callout outline previews from its own sample arguments."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter._internal._presets._samples import sample_of
from svgwriter._internal._previews import _registry_sample

REGISTRIES = [svg.registry.shape, svg.registry.path_effect, svg.registry.callout]


@pytest.mark.parametrize(("registry", "name"), [(registry, name) for registry in REGISTRIES for name in registry.list()],
                         ids=lambda value: value if isinstance(value, str) else value.kind)
def test_every_preview_draws_something(registry, name: str) -> None:
    box = _registry_sample(registry, name).visual_bbox
    assert box is not None and box.width > 1 and box.height > 1


def test_entries_without_defaults_declare_samples() -> None:
    for name in ("rounded_rect", "callout", "grid", "spiral", "wave", "regular_polygon", "arrow", "ribbon"):
        assert sample_of(svg.registry.shape.get(name)), name
    assert sample_of(svg.registry.path_effect.get("stamp")) and sample_of(svg.registry.path_effect.get("round_corners"))


def test_registering_with_a_sample() -> None:
    @svg.registry.shape(sample={"x": 0, "y": 0, "side": 60})
    def tile(x, y, side, **kwargs):
        return svg.rect(x, y, side, side, **kwargs)

    @svg.registry.path_effect(sample={"dx": 8})
    def nudge(data, dx):
        return data.transformed(svg.Matrix.translate(dx, 0))

    @svg.registry.callout(sample={"tail": "right"})
    def plain(box, tail):
        return svg.rect(box.x, box.y, box.width, box.height)

    assert _registry_sample(svg.registry.shape, "tile").get("width") == 60
    assert _registry_sample(svg.registry.path_effect, "nudge").bbox.width > 0
    assert _registry_sample(svg.registry.callout, "plain").tail == "right"
    with pytest.raises(TypeError, match="mapping"):
        svg.registry.path_effect(sample=[1, 2])(lambda data: data)  # type: ignore[arg-type]


def test_round_corners_is_a_path_effect_like_the_method() -> None:
    square = svg.rect(0, 0, 40, 40, fill="none", stroke="black")
    assert str(square.path_effect("round_corners", 6).d) == str(square.round_corners(6).d)
