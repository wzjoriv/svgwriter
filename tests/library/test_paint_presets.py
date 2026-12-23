"""Every built-in pattern, gradient and marker builds, is listed, survives saving and reopening, and paints pixels."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg

GRADIENTS = svg.gradients.list()
MARKERS = svg.markers.list()

NEW_PATTERNS = ("herringbone", "honeycomb", "triangles", "bricks", "plaid", "scales", "argyle", "crosses", "turbulence",
                "paper", "clouds", "marble", "wood", "grain")
NEW_GRADIENTS = ("sunrise", "sky", "aurora", "fire", "forest", "neon", "pastel", "glass", "radial")
NEW_MARKERS = ("swept_arrow", "hollow_arrow", "harpoon", "ring", "hollow_diamond", "cross", "crow_foot")


def _painted(paint: svg.Element) -> tuple[svg.Document, np.ndarray]:
    doc = svg.Document(60, 40)
    doc.rect(0, 0, 60, 40, fill=paint)
    return doc, doc.rasterize(background="gray")


@pytest.mark.parametrize(("catalog", "names"), [(svg.patterns, NEW_PATTERNS), (svg.gradients, NEW_GRADIENTS),
                                                (svg.markers, NEW_MARKERS)])
def test_the_new_presets_are_listed_and_reachable(catalog: object, names: tuple[str, ...]) -> None:
    listed = catalog.list()  # type: ignore[attr-defined]
    for name in names:
        assert name in listed and name in dir(catalog)
        assert getattr(catalog, name) is catalog.get(name)  # type: ignore[attr-defined]


@pytest.mark.parametrize("name", svg.patterns.list())
def test_every_pattern_paints_and_reopens(name: str) -> None:
    paint = svg.patterns.get(name)()
    assert paint.tag == "pattern"
    doc, pixels = _painted(paint)
    assert pixels[..., :3].std() > 0.005, "the pattern paints something"
    reopened = svg.Document.from_string(doc.to_string())
    assert reopened.root.defs[0].tag == "pattern"
    assert np.abs(reopened.rasterize(background="gray") - pixels).max() < 0.02


@pytest.mark.parametrize("name", GRADIENTS)
def test_every_gradient_paints_and_reopens(name: str) -> None:
    paint = svg.gradients.get(name)()
    doc, pixels = _painted(paint)
    assert pixels[..., :3].std() > 0.005
    reopened = svg.Document.from_string(doc.to_string())
    assert reopened.root.defs[0].tag == paint.tag
    assert np.abs(reopened.rasterize(background="gray") - pixels).max() < 0.02


@pytest.mark.parametrize("name", MARKERS)
def test_every_marker_draws_on_a_line_and_reopens(name: str) -> None:
    doc = svg.Document(80, 40)
    doc.polyline([(10, 30), (40, 10), (70, 30)], fill="none", stroke="black", stroke_width=2,
                 marker_start=svg.markers.get(name)(), marker_end=svg.markers.get(name)())
    bare = svg.Document(80, 40)
    bare.polyline([(10, 30), (40, 10), (70, 30)], fill="none", stroke="black", stroke_width=2)
    pixels = doc.rasterize(background="white")
    assert (pixels[..., 0] < 0.5).sum() > (bare.rasterize(background="white")[..., 0] < 0.5).sum()
    reopened = svg.Document.from_string(doc.to_string())
    assert np.abs(reopened.rasterize(background="white") - pixels).max() < 0.02


@pytest.mark.parametrize("name", ["pastel", "radial"])
def test_theme_gradients_follow_the_current_theme(name: str) -> None:
    with svg.themes.get("default").light:
        light = svg.gradients.get(name)()
    with svg.themes.get("default").dark:
        dark = svg.gradients.get(name)()
    assert str(light) != str(dark)


def _stop_color(stop: object) -> svg.Color:
    assert isinstance(stop, svg.Element)
    color = stop.get("stop-color")
    assert isinstance(color, svg.Color)
    return color


def _stop_opacity(stop: object) -> float:
    assert isinstance(stop, svg.Element)
    opacity = stop.get("stop-opacity")
    assert isinstance(opacity, (int, float))
    return float(opacity)


def test_colored_gradients_take_their_colors() -> None:
    assert _stop_color(svg.gradients.neon("red")[0]).hex == "#ff0000"
    assert _stop_color(svg.gradients.pastel("red", "blue")[0]).is_light
    assert svg.gradients.radial("gold")[-1].get("stop-opacity") == 0
    assert svg.gradients.radial("gold", cx=0.2).get("cx") == 0.2
    glass = svg.gradients.glass("#ffeedd")
    assert {_stop_color(stop).hex for stop in glass} == {"#ffeedd"}
    assert all(0 < _stop_opacity(stop) < 1 for stop in glass)


def test_lazy_presets_load_on_first_lookup() -> None:
    registry = svg.registry.gradient
    assert "sunrise" in registry.list() and registry.get("sunrise") is svg.gradients.sunrise
    assert "sunrise" in registry.builtins and "sunrise" not in registry.user
