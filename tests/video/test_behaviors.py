from __future__ import annotations

import inspect
import math

import pytest

import svgwriter as svg
from svgwriter.motion.video.behaviors import bob, breathe, wiggle


def sway(element: svg.Element, seconds: float, *, angle: float = 10.0) -> None:
    element.matrix = element.home.matrix
    element.rotate(angle * math.sin(math.tau * seconds))


@pytest.fixture
def registered():
    assert svg.registry.behavior(sway) is sway
    yield "sway"
    svg.registry.behavior.unregister("sway")


class Stage(svg.Scene):
    width, height, fps, duration = 40, 40, 4, 1.0

    def build(self, doc: svg.Document) -> None:
        self.box = doc.rect(10, 10, 20, 20)


class TestRegistry:
    def test_builtins_are_listed(self) -> None:
        assert {"wiggle", "bob", "breathe"} <= set(svg.registry.behavior.list())
        assert svg.registry.behavior.get("wiggle") is wiggle

    def test_named_and_replace(self) -> None:
        @svg.registry.behavior(name="rock")
        def rocking(element: svg.Element, seconds: float, *, angle: float = 1.0) -> None:
            pass

        try:
            with pytest.raises(ValueError, match="already registered"):
                svg.registry.behavior(name="rock")(rocking)
            assert svg.registry.behavior(name="rock", replace=True)(sway) is sway
            assert svg.registry.behavior.get("rock") is sway
        finally:
            svg.registry.behavior.unregister("rock")

    def test_builtin_needs_replace(self) -> None:
        with pytest.raises(ValueError, match=r"built in"):
            svg.registry.behavior(name="wiggle")(sway)
        with pytest.raises(KeyError, match="built in"):
            svg.registry.behavior.unregister("wiggle")

    @pytest.mark.parametrize("function", [
        lambda element: None,
        lambda element, *, seconds=0: None,
        lambda element, seconds, size: None,
        lambda element, seconds, *, size: None,
    ])
    def test_signature_is_checked(self, function) -> None:
        with pytest.raises(TypeError, match="def bad"):
            svg.registry.behavior(name="bad")(function)
        assert "bad" not in svg.registry.behavior.list()

    def test_names_shared_with_animations(self) -> None:
        with pytest.raises(ValueError, match="animation preset"):
            svg.registry.behavior(name="fade_in")(sway)
        with pytest.raises(ValueError, match="is a behavior"):
            svg.registry.animation(name="wiggle")(lambda motion: motion)
        with pytest.raises(ValueError, match="identifiers"):
            svg.registry.behavior(name="_hidden")(sway)


class TestAttach:
    def test_typed_attach_records_home_once(self) -> None:
        scene = Stage()
        assert scene.attach(scene.box, sway, angle=5) is scene.box
        home = scene.box.home
        scene.attach(scene.box, bob)
        assert scene.box.home is home and home is not scene.box and home.get("x") == 10

    def test_run_in_order_before_update(self) -> None:
        calls: list[tuple[str, float]] = []

        class Logged(Stage):
            def build(self, doc: svg.Document) -> None:
                super().build(doc)
                self.attach(self.box, lambda el, t: calls.append(("first", t)))
                self.attach(self.box, lambda el, t, *, tag="second": calls.append((tag, t)), tag="other")

            def update(self, seconds: float) -> None:
                calls.append(("update", seconds))

        list(Logged().frames(fps=2))
        assert calls == [("first", 0.0), ("other", 0.0), ("update", 0.0),
                         ("first", 0.5), ("other", 0.5), ("update", 0.5)]

    def test_by_name_in_a_scene(self, registered: str) -> None:
        scene = Stage()
        assert scene.box.animate.sway(angle=30).element is scene.box
        scene.render_png(0.25)
        assert scene.box.matrix.decompose().angle == pytest.approx(30)
        assert "sway" in dir(scene.box.animate)

    def test_by_name_in_build(self) -> None:
        class Built(Stage):
            def build(self, doc: svg.Document) -> None:
                super().build(doc)
                self.box.animate.bob(height=6)

        scene = Built()
        scene.render_png(0.5)
        assert scene.box.matrix.f == pytest.approx(-6)

    def test_bound_signature_hides_the_element_and_time(self) -> None:
        bound = svg.rect(0, 0, 1, 1).animate.bob
        assert list(inspect.signature(bound).parameters) == ["height", "period"]
        assert bound.__name__ == "bob" and bound.__doc__ == bob.__doc__

    def test_hover_is_not_a_behavior_name(self) -> None:
        assert "hover" not in svg.registry.behavior.list()

    def test_by_name_outside_a_scene(self) -> None:
        with pytest.raises(ValueError, match="runs in a scene"):
            svg.rect(0, 0, 4, 4).animate.wiggle()
        with pytest.raises(ValueError, match="runs in a scene"):
            svg.Document(10, 10).rect(0, 0, 4, 4).animate.wiggle()

    def test_unknown_name_suggests(self) -> None:
        with pytest.raises(AttributeError, match="'wiggle'"):
            svg.rect(0, 0, 1, 1).animate.wigle()

    def test_home_needs_a_behavior(self) -> None:
        with pytest.raises(ValueError, match="no home yet"):
            _ = svg.rect(0, 0, 1, 1).home


class TestBuiltins:
    def test_no_drift(self) -> None:
        scene = Stage()
        scene.attach(scene.box, wiggle, angle=20, period=1)
        scene.attach(scene.box, breathe, amount=0.5, period=1)
        for seconds in (0.3, 0.7, 0.3):
            scene.render_png(seconds)
        first = scene.box.matrix
        scene.render_png(0.3)
        assert scene.box.matrix.isclose(first)
        scene.render_png(0.0)
        assert scene.box.matrix.is_identity

    def test_turns_about_the_centre(self) -> None:
        scene = Stage()
        scene.attach(scene.box, wiggle, angle=90, period=4)
        scene.render_png(1.0)
        assert scene.box.matrix.map(20, 20).x == pytest.approx(20)
        assert scene.box.matrix.decompose().angle == pytest.approx(90)
