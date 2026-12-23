"""Every registered shape and component saves and reopens as the same class, writing the same SVG again."""

from __future__ import annotations

import warnings
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._component import COMPONENTS, maker_of
from svgwriter._internal._presets import SHAPES

SAMPLES: dict[str, tuple[tuple[Any, ...], dict[str, Any]]] = {
    "arrow": ((0, 0, 40, 0), {}),
    "callout": ((0, 0, 100, 40), {"tail": (20, 70)}),
    "grid": ((0, 0, 40, 40), {"rows": 4, "columns": 4}),
    "polygon": ((25, 25, 20, 6), {}),
    "regular_polygon": ((25, 25, 20, 6), {}),
    "rounded_rect": ((0, 0, 80, 40), {"radius": (8, 8, 0, 0)}),
    "spiral": ((0, 0), {"turns": 3, "start_radius": 1, "end_radius": 20}),
    "wave": ((0, 0, 60), {"amplitude": 6, "wavelength": 20}),
    **{name: ((0, 0, 80, 40), {}) for name in ("ribbon", "page", "cylinder", "decision", "parallelogram")},
}
"""Arguments for the shapes that are not drawn from a center and a size."""


def reopened(element: svg.Element) -> tuple[str, svg.Document]:
    doc = svg.Document(200, 200)
    doc.add(element)
    element.set("id", "it")
    text = doc.to_string()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return text, svg.Document.from_string(text)


@pytest.mark.parametrize("name", SHAPES.list())
def test_every_shape_round_trips(name: str) -> None:
    args, kwargs = SAMPLES.get(name, ((25, 25, 10), {}))
    shape = SHAPES.get(name)(*args, **kwargs)
    text, back = reopened(shape)
    assert type(back["it"]) is type(shape)
    assert back.to_string() == text


BUILT_IN_COMPONENTS = [name for name in COMPONENTS.list() if not name.startswith("test.")]
"""Components svgwriter ships; ``test.*`` ones that other test modules register at import are left out."""


@pytest.mark.parametrize("name", BUILT_IN_COMPONENTS)
def test_every_component_round_trips(name: str) -> None:
    made = COMPONENTS.preview(name)
    assert made is not None, f"component {name!r} has no preview to test with"
    text, back = reopened(made)
    again = back["it"]
    assert type(again) is type(made)
    assert maker_of(again) is maker_of(made)
    assert back.to_string() == text


def test_plain_copies_keep_inkscape_data_and_drop_svgwriters() -> None:
    doc = svg.Document(100, 100)
    layer = doc.layer("Background")
    star = layer.add(svg.paths.Star(20, 20, 10, id="star", inkscape_label="Logo"))
    end = layer.add(svg.paths.RoundedRect(60, 60, 20, 20, corner_radius=4, id="end"))
    layer.add(svg.Connector(star, end, id="wire"))
    text = doc.plain().to_string()
    assert "svgwriter:" not in text
    for kept in ('inkscape:groupmode="layer"', 'inkscape:label="Background"', 'inkscape:label="Logo"',
                 "inkscape:connector-type", 'sodipodi:type="star"'):
        assert kept in text
    back = svg.Document.from_string(text)
    assert type(back["star"]) is svg.paths.Star and type(back["wire"]) is svg.Connector
    assert type(back["end"]) is svg.Path
