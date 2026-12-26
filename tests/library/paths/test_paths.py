from __future__ import annotations

from typing import Any
import numpy as np

import pytest

import vecscript as vs
from vecscript import paths as builder

pytestmark = pytest.mark.pure


class TestPresets:
    def test_presets(self) -> None:
        assert builder.dashed_line(0, 0, 5, 5).get("stroke-dasharray") == (4, 2)
        assert 'stroke-dasharray="4 2"' in str(builder.dashed_line(0, 0, 1, 1))
        assert builder.dashed_line(0, 0, 1, 1, stroke_dasharray="1").style["stroke-dasharray"] == "1"
        assert builder.dot(3, 4).get("r") == 2 and builder.dot(3, 4).classes == ["role-dot"]

    def test_presets_follow_the_document_theme(self) -> None:
        for theme in (vs.themes.get("default"), vs.themes.get("default").dark):
            doc = vs.Document(20, 20, theme=theme)
            doc += [vs.rect(1, 1, 18, 18).as_role("outline"), builder.dashed_line(0, 10, 20, 10), builder.dot(10, 10)]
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
        doc = vs.Document(80, 40)
        doc += shape
        accent = vs.themes.get("default").style("accent")
        assert doc.root.children[-1].computed("fill") == accent["fill"]

    def test_as_role_keeps_the_callers_paint_and_later_roles_add_up(self) -> None:
        wave = builder.wave(0, 10, 60, amplitude=4, wavelength=20, fill="none", stroke="red").as_role("box")
        assert wave.classes == ["role-box"] and wave.style["fill"] == "none" and wave.style["stroke"] == "red"
        wave.as_role("accent")
        assert wave.classes == ["role-box", "role-accent"]
        assert vs.rect(0, 0, 1, 1).as_role("box").as_role("accent").classes == ["role-box", "role-accent"]

    def test_duplicates_of_the_aliases_are_gone(self) -> None:
        for name in ("rect", "circle", "document", "linear_gradient"):
            assert not hasattr(builder, name)


class TestRegistry:
    def test_builtin_shapes(self) -> None:
        assert {"star", "polygon", "gear", "arrow"} <= set(vs.registry.shape.list())
        star = vs.registry.shape.get("star")(50, 50, 40, fill="gold")
        assert len(star.points) == 10
        assert star.style["fill"] == "gold" and star.classes == ["role-shape"]
        assert builder.star.__name__ == "star"
        assert builder.star.__wrapped__ is not None  # type: ignore[attr-defined]
        assert len(vs.registry.shape.get("polygon")(0, 0, 5, sides=5).points) == 5
        assert len(vs.Polygon.regular(0, 0, 5).points) == 6
        assert len(builder.gear(0, 0, 10, teeth=8).points) == 32
        assert builder.arrow(0, 0, 10, 0).get("fill") == "none"
        assert builder.arrow(0, 0, 10, 0).classes == ["role-arrow-line"]

    def test_unthemed_plugin(self) -> None:
        @vs.registry.shape(name="test-plain", role=None)
        def plain(**kwargs: Any) -> vs.Rect:
            return vs.Rect(0, 0, 1, 1, **kwargs)

        try:
            assert plain(fill="red").get("fill") == "red" and plain().classes == []
        finally:
            vs.registry.shape.unregister("test-plain")

    def test_plugin_registration_and_validation(self) -> None:
        @vs.registry.shape(name="test-bad")
        def bad() -> vs.Element:
            return "nope"  # type: ignore[return-value]

        @vs.registry.shape(name="test-ok")
        def ok(size: float, **kwargs: object) -> vs.Rect:
            return vs.Rect.square(size, **kwargs)

        try:
            assert "test-ok" in vs.registry.shape.list() and len(vs.registry.shape.list()) >= 6
            assert ok(3).get("width") == 3
            with pytest.raises(TypeError):
                bad()
            with pytest.raises(ValueError, match="already registered by .*ok; pass replace=True"):
                vs.registry.shape(name="test-ok")(ok)
            with pytest.raises(KeyError, match="unknown shape 'nothing'"):
                vs.registry.shape.get("nothing")
        finally:
            vs.registry.shape.unregister("test-ok")
            vs.registry.shape.unregister("test-bad")

    def test_replace_builtin_and_restore(self) -> None:
        original = vs.registry.shape.get("star")
        with pytest.raises(ValueError, match=r"star \(built in\)"):
            vs.registry.shape(name="star")(vs.Rect.square)

        @vs.registry.shape(name="star", replace=True)
        def square_star(cx: float, cy: float, r: float, **kwargs: Any) -> vs.Rect:
            return vs.Rect(cx - r, cy - r, 2 * r, 2 * r, **kwargs)

        try:
            assert vs.registry.shape.get("star")(0, 0, 1).tag == "rect"
        finally:
            vs.registry.shape.unregister("star")
        assert vs.registry.shape.get("star") is original
        with pytest.raises(KeyError, match="built in"):
            vs.registry.shape.unregister("star")

    def test_unknown_kind(self) -> None:
        with pytest.raises(AttributeError, match="nope"):
            vs.registry.nope.list()


class TestDrawing:
    def test_drawing_decorator(self) -> None:
        @vs.drawing(50, 40, id="pic")
        def picture(doc: vs.Document, color: str, *, radius: float = 5) -> None:
            doc.add(vs.Circle(25, 20, radius, fill=color))

        doc = picture("red", radius=8)
        assert isinstance(doc, vs.Document)
        assert doc.root.id == "pic"
        assert doc.root.find(vs.Circle).get("r") == 8  # type: ignore[union-attr]
        assert picture.__name__ == "picture"

    def test_drawing_takes_size_or_nothing(self) -> None:
        @vs.drawing(size=(30, 20))
        def sized(doc: vs.Document) -> None:
            doc.rect(0, 0, 5, 5)

        @vs.drawing
        def bare(doc: vs.Document, r: float = 4) -> None:
            doc.circle(10, 10, r)

        assert str(sized().root.get("width")) == "30" and str(sized().root.get("height")) == "20"
        doc = bare(r=6)
        assert isinstance(doc, vs.Document) and doc.root.get("width") is None
        assert doc.root.find(vs.Circle).get("r") == 6  # type: ignore[union-attr]
        assert bare.__name__ == "bare"
        with pytest.raises(TypeError, match="either size= or width"):
            vs.drawing(10, 10, size="a4")(lambda doc: None)()




@pytest.mark.parametrize("teeth,root", [(8, 0.75), (10, 0.75), (26, 0.9)])
def test_gear_teeth_stand_out_from_the_root(teeth, root):
    points = np.asarray(vs.paths.gear(100.0, teeth).points)
    reach = np.hypot(points[:, 0], points[:, 1]).reshape(teeth, 4)
    np.testing.assert_allclose(reach, np.tile([100, 100, 100 * root, 100 * root], (teeth, 1)))
    np.testing.assert_allclose(points[0, 0], points[1, 0])
    np.testing.assert_allclose(points[0, 1], -points[1, 1])
