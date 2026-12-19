from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

import svgwriter as svg
from svgwriter._internal._component import COMPONENTS
from svgwriter._internal._presets import SHAPES
from svgwriter.model.elements.core import _adding


class TestPaths:
    def test_a_shape_is_drawn_added_and_returned(self) -> None:
        doc = svg.Document(100, 100)
        star = doc.paths.star(50, 50, 20, fill="gold")
        assert star.parent is doc.root
        assert str(star.d) == str(svg.paths.star(50, 50, 20).d)

    def test_classes_and_drawing_components_are_reached(self) -> None:
        doc = svg.Document(100, 100)
        assert type(doc.paths.Star(10)) is svg.paths.Star
        assert doc.paths.dot(1, 1).tag == "circle"
        assert {"Star", "RoundedRect", "dot", "rounded_rect"} <= set(dir(doc.paths))
        assert not {"parametric", "drawing", "list", "get", "swatches"} & set(dir(doc.paths))

    def test_groups_and_the_insertion_point_take_the_shape(self) -> None:
        doc = svg.Document(100, 100)
        group = doc.group()
        heart = group.paths.heart(5)
        assert heart.parent is group
        with doc.group() as inner:
            assert doc.paths.cross(4).parent is inner

    def test_shapes_registered_later_show_up(self) -> None:
        @svg.registry.shape
        def disc(cx: float, cy: float, r: float, **kwargs: Any) -> svg.Circle:
            return svg.Circle(cx, cy, r, **kwargs)

        try:
            doc = svg.Document(10, 10)
            assert doc.paths.disc(1, 1, 1).parent is doc.root
            assert "disc" in dir(doc.paths)
        finally:
            SHAPES.unregister("disc")

    def test_unknown_names_suggest(self) -> None:
        with pytest.raises(svg.errors.UnknownNameError, match="star"):
            _ = svg.Document(10, 10).paths.stra

    def test_the_wrapper_keeps_the_signature(self) -> None:
        import inspect

        doc = svg.Document(10, 10)
        assert "outer" in inspect.signature(doc.paths.star).parameters
        assert inspect.signature(doc.paths.Star).return_annotation == "Star"

    def test_typed_names_cover_the_builtins(self) -> None:
        text = Path(_adding.__file__).read_text(encoding="utf-8")
        body = text[text.index("class AddedPaths"):text.index("class AddedComponents")]
        typed = set(re.findall(r"^        (?:def )?(\w+)(?:: | = staticmethod\(|\()", body, re.M))
        assert typed == set(svg.Document(1, 1).paths.__dir__())


class TestComponents:
    def test_a_component_is_made_added_and_returned(self) -> None:
        doc = svg.Document(200, 100)
        stack = doc.components.VStack(gap=4)
        assert type(stack) is svg.VStack and stack.parent is doc.root
        assert doc.components.star(5).parent is doc.root

    def test_dotted_namespaces(self) -> None:
        doc = svg.Document(200, 100)
        bars = doc.components.charts.Bar({"Q1": 12, "Q2": 18})
        assert type(bars) is svg.charts.Bar and bars.parent is doc.root
        assert "Bar" in dir(doc.components.charts)

    def test_components_registered_later_show_up(self) -> None:
        @svg.component("badge")
        def badge(text: str = "new") -> svg.Text:
            return svg.Text(text)

        try:
            doc = svg.Document(10, 10)
            assert doc.components.badge("hi").parent is doc.root
        finally:
            COMPONENTS.unregister("badge")

    def test_saved_components_reopen_from_the_view(self) -> None:
        doc = svg.Document(100, 100)
        doc.components.RoundedRect(0, 0, 50, 20, corner_radius=4)
        again = svg.Document.from_string(doc.to_string())
        assert type(again.root[-1]) is svg.paths.RoundedRect

    def test_browsing_functions_are_not_components(self) -> None:
        doc = svg.Document(10, 10)
        assert not {"list", "get", "swatches", "component", "_ComponentGroup"} & set(dir(doc.components))
        with pytest.raises(AttributeError, match="not a component"):
            _ = doc.components.list
