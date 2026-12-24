from __future__ import annotations

from typing import Any

import pytest

import svgwriter as svg
from svgwriter import paths as builder

pytestmark = pytest.mark.pure


class TestPresets:
    def test_presets(self) -> None:
        assert builder.dashed_line(0, 0, 5, 5).get("stroke-dasharray") == (4, 2)
        assert 'stroke-dasharray="4 2"' in str(builder.dashed_line(0, 0, 1, 1))
        assert builder.dashed_line(0, 0, 1, 1, stroke_dasharray="1").style["stroke-dasharray"] == "1"
        assert builder.dot(3, 4).get("r") == 2 and builder.dot(3, 4).classes == ["role-dot"]

    def test_presets_follow_the_document_theme(self) -> None:
        for theme in (svg.themes.get("default"), svg.themes.get("default").dark):
            doc = svg.Document(20, 20, theme=theme)
            doc += [svg.rect(1, 1, 18, 18).as_role("outline"), builder.dashed_line(0, 10, 20, 10), builder.dot(10, 10)]
            doc += builder.star(10, 10, 5, stroke="red")
            text = doc.to_string()
            for role in ("outline", "line", "dot", "shape"):
                assert str(theme.to_css([role])) in text

    @pytest.mark.parametrize("make", [
        lambda: builder.rounded_rect(0, 0, 40, 20, corner_radius=4),
        lambda: builder.wave(0, 10, 60, amplitude=4, wavelength=20),
        lambda: builder.wave([0, 30], 10, 60, amplitude=4, wavelength=20).clone(),
        lambda: builder.star(10, 10, 5),
    ])
    def test_as_role_replaces_the_builder_role_and_its_paint(self, make) -> None:
        shape = make()
        assert len(shape.classes) == 1
        shape.as_role("accent")
        assert shape.classes == ["role-accent"] and not shape.has("fill") and not shape.style
        doc = svg.Document(80, 40)
        doc += shape
        accent = svg.themes.get("default").style("accent")
        assert doc.root.children[-1].computed("fill") == accent["fill"]

    def test_as_role_keeps_the_callers_paint_and_later_roles_add_up(self) -> None:
        wave = builder.wave(0, 10, 60, amplitude=4, wavelength=20, fill="none", stroke="red").as_role("box")
        assert wave.classes == ["role-box"] and wave.style["fill"] == "none" and wave.style["stroke"] == "red"
        wave.as_role("accent")
        assert wave.classes == ["role-box", "role-accent"]
        assert svg.rect(0, 0, 1, 1).as_role("box").as_role("accent").classes == ["role-box", "role-accent"]

    def test_duplicates_of_the_aliases_are_gone(self) -> None:
        for name in ("rect", "circle", "document", "linear_gradient"):
            assert not hasattr(builder, name)


class TestRegistry:
    def test_builtin_shapes(self) -> None:
        assert {"star", "polygon", "gear", "arrow"} <= set(svg.registry.shape.list())
        star = svg.registry.shape.get("star")(50, 50, 40, fill="gold")
        assert len(star.points) == 10
        assert star.style["fill"] == "gold" and star.classes == ["role-shape"]
        assert builder.star.__name__ == "star"
        assert builder.star.__wrapped__ is not None  # type: ignore[attr-defined]
        assert len(svg.registry.shape.get("polygon")(0, 0, 5, sides=5).points) == 5
        assert len(svg.Polygon.regular(0, 0, 5).points) == 6
        assert len(builder.gear(0, 0, 10, teeth=8).points) == 32
        assert builder.arrow(0, 0, 10, 0).get("fill") == "none"
        assert builder.arrow(0, 0, 10, 0).classes == ["role-arrow-line"]

    def test_unthemed_plugin(self) -> None:
        @svg.registry.shape(name="test-plain", role=None)
        def plain(**kwargs: Any) -> svg.Rect:
            return svg.Rect(0, 0, 1, 1, **kwargs)

        try:
            assert plain(fill="red").get("fill") == "red" and plain().classes == []
        finally:
            svg.registry.shape.unregister("test-plain")

    def test_plugin_registration_and_validation(self) -> None:
        @svg.registry.shape(name="test-bad")
        def bad() -> svg.Element:
            return "nope"  # type: ignore[return-value]

        @svg.registry.shape(name="test-ok")
        def ok(size: float, **kwargs: object) -> svg.Rect:
            return svg.Rect.square(size, **kwargs)

        try:
            assert "test-ok" in svg.registry.shape.list() and len(svg.registry.shape.list()) >= 6
            assert ok(3).get("width") == 3
            with pytest.raises(TypeError):
                bad()
            with pytest.raises(ValueError, match="already registered by .*ok; pass replace=True"):
                svg.registry.shape(name="test-ok")(ok)
            with pytest.raises(KeyError, match="unknown shape 'nothing'"):
                svg.registry.shape.get("nothing")
        finally:
            svg.registry.shape.unregister("test-ok")
            svg.registry.shape.unregister("test-bad")

    def test_replace_builtin_and_restore(self) -> None:
        original = svg.registry.shape.get("star")
        with pytest.raises(ValueError, match=r"star \(built in\)"):
            svg.registry.shape(name="star")(svg.Rect.square)

        @svg.registry.shape(name="star", replace=True)
        def square_star(cx: float, cy: float, r: float, **kwargs: Any) -> svg.Rect:
            return svg.Rect(cx - r, cy - r, 2 * r, 2 * r, **kwargs)

        try:
            assert svg.registry.shape.get("star")(0, 0, 1).tag == "rect"
        finally:
            svg.registry.shape.unregister("star")
        assert svg.registry.shape.get("star") is original
        with pytest.raises(KeyError, match="built in"):
            svg.registry.shape.unregister("star")

    def test_unknown_kind(self) -> None:
        with pytest.raises(AttributeError, match="nope"):
            svg.registry.nope.list()


class TestDrawing:
    def test_drawing_decorator(self) -> None:
        @svg.drawing(50, 40, id="pic")
        def picture(doc: svg.Document, color: str, *, radius: float = 5) -> None:
            doc.add(svg.Circle(25, 20, radius, fill=color))

        doc = picture("red", radius=8)
        assert isinstance(doc, svg.Document)
        assert doc.root.id == "pic"
        assert doc.root.find(svg.Circle).get("r") == 8  # type: ignore[union-attr]
        assert picture.__name__ == "picture"

    def test_drawing_takes_size_or_nothing(self) -> None:
        @svg.drawing(size=(30, 20))
        def sized(doc: svg.Document) -> None:
            doc.rect(0, 0, 5, 5)

        @svg.drawing
        def bare(doc: svg.Document, r: float = 4) -> None:
            doc.circle(10, 10, r)

        assert str(sized().root.get("width")) == "30" and str(sized().root.get("height")) == "20"
        doc = bare(r=6)
        assert isinstance(doc, svg.Document) and doc.root.get("width") is None
        assert doc.root.find(svg.Circle).get("r") == 6  # type: ignore[union-attr]
        assert bare.__name__ == "bare"
        with pytest.raises(TypeError, match="either size= or width"):
            svg.drawing(10, 10, size="a4")(lambda doc: None)()


