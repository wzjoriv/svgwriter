from __future__ import annotations

import inspect
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._component import COMPONENTS
from svgwriter.model.attributes.names import KNOWN_ATTRIBUTES, svg_name
from svgwriter.model.elements import Element
from svgwriter.model.elements.core._constants import KEYWORD_KINDS
from svgwriter.model.elements.core._forward import forward_common


def _classes() -> list[type[Element]]:
    found = {svg.Element.lookup(tag) for tag in svg.Element.registered()}
    for name in COMPONENTS:
        maker = COMPONENTS.find(name, plugins=False)
        if isinstance(maker, type) and issubclass(maker, Element) and maker.__module__.startswith("svgwriter."):
            found.add(maker)
    return sorted((cls for cls in found if cls is not None), key=lambda cls: (cls.__module__, cls.__qualname__))


CLASSES = _classes()
SHARED = frozenset(inspect.signature(forward_common).parameters)
SAMPLE: dict[str, tuple[Any, ...]] = {
    "Alert": ("Saved",), "Arc": (0, 0, 4, 4), "Area": ([1, 2],), "Arrow": (0, 0, 4, 4), "Bar": ([1, 2],),
    "Breadcrumbs": (["a", "b"],), "ChatBubble": ("hi",), "CodeBlock": ("x = 1",), "ColorProfile": ("sRGB",), "Cross": (0, 0, 4),
    "Donut": ([1, 2],), "Gear": (0, 0, 4), "Grid": (2,), "HKern": (-10,), "Heart": (0, 0, 4),
    "Histogram": ([1, 2, 2],), "Kbd": (["Ctrl", "C"],), "KeyValueList": ({"a": "1"},), "Legend": (["a"],),
    "Line": ([1, 2],), "Model3D": (svg.scene3d.box(),), "Note": ("hi", 0, 0), "Pie": ([1, 2],), "PptxText": ([],), "RegularPolygon": (0, 0, 4, 5),
    "RoundedRect": (0, 0, 4, 4), "Scatter": ([1, 2], [1, 2]), "Spiral": (0, 0, 2, 1, 4), "Star": (0, 0, 4),
    "Stat": ("12",), "Steps": (["a", "b"],), "Table": ([["a"]],), "Tabs": (["a", "b"],), "TextBlock": ("hi",),
    "Timeline": ([("2020", "a")],), "Title": ("hi",), "VKern": (5,), "Wave": (0, 0, 10, 2, 5),
}
"""Values for the required parameters of the classes that have some."""
SKIPPED = {"View3D"}
"""Classes whose required arguments are objects too large to build here; `test_every_class_is_checked` lists them."""


def _respellings(cls: type) -> list[tuple[str, str]]:
    """Each attribute parameter of *cls* with another spelling: the dedicated ones and one shared one."""
    names = {p.name for p in inspect.signature(cls).parameters.values() if p.kind in KEYWORD_KINDS}
    return [(name, svg_name(name)) for name in sorted(names)
            if svg_name(name) != name and svg_name(name) in KNOWN_ATTRIBUTES
            and (name not in SHARED or name == "fill_opacity")]


CASES = [(cls, name, spelled) for cls in CLASSES if cls.__name__ not in SKIPPED for name, spelled in _respellings(cls)]


def test_every_class_is_checked() -> None:
    required = {cls.__name__ for cls in CLASSES if any(
        p.default is p.empty and p.kind in (*KEYWORD_KINDS, p.POSITIONAL_ONLY)
        for p in inspect.signature(cls).parameters.values())}
    assert required - SKIPPED <= set(SAMPLE), f"add sample arguments for {sorted(required - SKIPPED - set(SAMPLE))}"
    assert len(CLASSES) > 100 and {"FeGaussianBlur", "LinearGradient", "Pattern", "Marker", "Text", "Svg"} <= {
        cls.__name__ for cls in CLASSES}


@pytest.mark.parametrize(("cls", "name", "spelled"), CASES,
                         ids=[f"{cls.__name__}-{spelled}" for cls, _, spelled in CASES])
def test_svg_spelling_of_a_parameter_names_it(cls: type, name: str, spelled: str) -> None:
    with pytest.raises(TypeError) as raised:
        cls(*SAMPLE.get(cls.__name__, ()), **{spelled: "7"})
    assert str(raised.value) == f"{cls.__name__}() got {spelled}='7'; use {name}='7'"


def test_std_deviation_in_svg_spelling_is_not_lost() -> None:
    with pytest.raises(TypeError, match=r"^FeGaussianBlur\(\) got stdDeviation=3; use std_deviation=3$"):
        svg.elements.FeGaussianBlur(stdDeviation=3)
    assert str(svg.elements.FeGaussianBlur(std_deviation=3)) == '<feGaussianBlur stdDeviation="3"/>'


def test_attributes_a_parameter_writes_over_raise() -> None:
    with pytest.raises(TypeError, match=r"attributes=\{'stdDeviation': 3\}, which the std_deviation parameter"):
        svg.elements.FeGaussianBlur(attributes={"stdDeviation": 3})
    with pytest.raises(TypeError, match=r"use num_octaves=3$"):
        svg.elements.FeTurbulence(attributes={"numOctaves": 3})
    assert svg.Symbol(attributes={"viewBox": "0 0 4 2"}).view_box == svg.ViewBox(0, 0, 4, 2)


def test_two_spellings_of_one_attribute_raise() -> None:
    with pytest.raises(TypeError, match=r"use stroke_width=2"):
        svg.rect(0, 0, 1, 1, stroke_width=1, **{"stroke-width": 2})  # pyright: ignore[reportArgumentType]
    with pytest.raises(TypeError, match=r"^Rect\(\) got path_length= and pathLength=, which both set pathLength; give one$"):
        svg.rect(0, 0, 1, 1, path_length=10, pathLength=20)


def test_attributes_without_a_parameter_take_either_spelling() -> None:
    assert svg.rect(0, 0, 1, 1, pathLength=10).get("pathLength") == 10
    assert svg.rect(0, 0, 1, 1, path_length=10).get("pathLength") == 10


@pytest.mark.parametrize("assign", [
    lambda el: setattr(el, "viewBox", (0, 0, 4, 2)),
    lambda el: setattr(el, "view_box", (0, 0, 4, 2)),
    lambda el: el.set("viewBox", (0, 0, 4, 2)),
    lambda el: el.set("view_box", "0 0 4 2"),
    lambda el: el.attributes.__setitem__("viewBox", (0, 0, 4, 2)),
], ids=["attribute-svg", "attribute-python", "set-svg", "set-python", "attributes"])
def test_view_box_set_after_construction_matches_the_parameter(assign: Any) -> None:
    element = svg.Symbol()
    assign(element)
    assert element.view_box == svg.Symbol(view_box=(0, 0, 4, 2)).view_box
    assert element.viewBox == element.view_box
    assert str(element) == '<symbol viewBox="0 0 4 2"/>'


@pytest.mark.parametrize("assign", [
    lambda el: setattr(el, "stdDeviation", 3),
    lambda el: setattr(el, "std_deviation", 3),
    lambda el: el.set("stdDeviation", 3),
    lambda el: el.update(std_deviation=3),
], ids=["attribute-svg", "attribute-python", "set", "update"])
def test_std_deviation_set_after_construction_matches_the_parameter(assign: Any) -> None:
    element = svg.elements.FeGaussianBlur()
    assign(element)
    assert str(element) == str(svg.elements.FeGaussianBlur(std_deviation=3))


@pytest.mark.parametrize("on", [True, False])
def test_stitch_tiles_set_after_construction_writes_the_svg_keyword(on: bool) -> None:
    element = svg.elements.FeTurbulence()
    element.stitch_tiles = on
    assert element.get("stitchTiles") == ("stitch" if on else "noStitch")
    assert svg.elements.FeTurbulence(stitch_tiles=True).get("stitchTiles") == "stitch"
