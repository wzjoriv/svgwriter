from __future__ import annotations

import inspect
import math
import sys

import pytest

import svgwriter as svg
from svgwriter.motion.video.per_frame import bob, breathe, wiggle


def sway(element: svg.types.Drawable, seconds: float, *, angle: float = 10.0) -> None:
    element.matrix = element.home.matrix
    element.rotate(angle * math.sin(math.tau * seconds))


@pytest.fixture
def registered():
    assert svg.registry.animation(sway, per_frame=True) is sway
    yield "sway"
    svg.registry.animation.unregister("sway")
    del sway.per_frame


class Stage(svg.video.Scene):
    width, height, fps, duration = 40, 40, 4, 1.0

    def build(self, doc: svg.Document) -> None:
        self.box = doc.rect(10, 10, 20, 20)


class TestRegistry:
    def test_builtins_are_listed(self) -> None:
        assert {"wiggle", "bob", "breathe", "fade_in"} <= set(svg.registry.animation.list())
        assert svg.registry.animation.get("wiggle") is wiggle and wiggle.per_frame is True

    def test_named_and_replace(self) -> None:
        @svg.registry.animation(name="rock", per_frame=True)
        def rocking(element: svg.types.Drawable, seconds: float, *, angle: float = 1.0) -> None:
            pass

        def rolling(element: svg.types.Drawable, seconds: float, *, angle: float = 1.0) -> None:
            pass

        try:
            assert rocking.per_frame is True
            with pytest.raises(ValueError, match="already registered"):
                svg.registry.animation(name="rock", per_frame=True)(rocking)
            assert svg.registry.animation(name="rock", replace=True, per_frame=True)(rolling) is rolling
            assert svg.registry.animation.get("rock") is rolling
        finally:
            svg.registry.animation.unregister("rock")

    def test_builtin_needs_replace(self) -> None:
        with pytest.raises(ValueError, match=r"built in"):
            svg.registry.animation(name="wiggle")(lambda motion: motion)
        with pytest.raises(KeyError, match="built in"):
            svg.registry.animation.unregister("wiggle")

    @pytest.mark.parametrize("function", [
        lambda element: None,
        lambda element, *, seconds=0: None,
        lambda element, seconds, size: None,
        lambda element, seconds, *, size: None,
    ])
    def test_signature_is_checked(self, function) -> None:
        with pytest.raises(TypeError, match="def bad"):
            svg.registry.animation(name="bad", per_frame=True)(function)
        assert "bad" not in svg.registry.animation.list()

    def test_keyframe_shape_is_not_per_frame(self) -> None:
        with pytest.raises(TypeError, match=r"def bad\(motion"):
            svg.registry.animation(name="bad")(lambda motion, seconds: None)
        with pytest.raises(ValueError, match="identifiers"):
            svg.registry.animation(name="_hidden", per_frame=True)(lambda element, seconds: None)

    def test_entry_point_declares_per_frame(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from importlib import metadata

        from svgwriter._internal._presets import AnimationPresets

        def drift(element: svg.types.Drawable, seconds: float, *, speed: float = 1.0) -> None:
            element.matrix = element.home.matrix
            element.translate(speed * seconds)

        drift.per_frame = True  # type: ignore[attr-defined]
        module = type(sys)("drift_plugin")
        module.drift = drift  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "drift_plugin", module)
        points = [metadata.EntryPoint("drift", "drift_plugin:drift", "svgwriter.animation")]
        monkeypatch.setattr(metadata, "entry_points", lambda group: points if group == "svgwriter.animation" else [])
        animations = AnimationPresets("animation")
        assert animations.get("drift") is drift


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

            def step(self, seconds: float) -> None:
                calls.append(("update", seconds))

        list(Logged().frames(fps=2))
        assert calls == [("first", 0.0), ("other", 0.0), ("update", 0.0),
                         ("first", 0.5), ("other", 0.5), ("update", 0.5)]

    def test_by_name_in_a_scene(self, registered: str) -> None:
        scene = Stage()
        assert scene.box.animate.sway(angle=30).element is scene.box
        scene.snapshot(0.25).export("png")
        assert scene.box.matrix.decompose().angle == pytest.approx(30)
        assert "sway" in dir(scene.box.animate)

    def test_by_name_in_build(self) -> None:
        class Built(Stage):
            def build(self, doc: svg.Document) -> None:
                super().build(doc)
                self.box.animate.bob(height=6)

        scene = Built()
        scene.snapshot(0.5).export("png")
        assert scene.box.matrix.f == pytest.approx(-6)

    def test_bound_signature_hides_the_element_and_time(self) -> None:
        bound = svg.rect(0, 0, 1, 1).animate.bob
        assert list(inspect.signature(bound).parameters) == ["height", "period"]
        assert bound.__name__ == "bob" and bound.__doc__ == bob.__doc__

    def test_hover_is_not_an_animation_name(self) -> None:
        assert "hover" not in svg.registry.animation.list()

    def test_by_name_outside_a_scene(self) -> None:
        with pytest.raises(ValueError, match=r"runs only in a Scene: call it .* inside the Scene's build\(\), or use a SMIL animation"):
            svg.rect(0, 0, 4, 4).animate.wiggle()
        with pytest.raises(ValueError, match=r"runs only in a Scene: call it .* inside the Scene's build\(\), or use a SMIL animation"):
            svg.Document(10, 10).rect(0, 0, 4, 4).animate.wiggle()

    def test_unknown_name_suggests(self) -> None:
        with pytest.raises(svg.errors.UnknownNameError, match="unknown animation 'wigle'; did you mean 'wiggle'"):
            svg.rect(0, 0, 1, 1).animate.wigle()

    def test_home_needs_a_per_frame_animation(self) -> None:
        with pytest.raises(ValueError, match="no home yet"):
            _ = svg.rect(0, 0, 1, 1).home


class TestBuiltins:
    def test_no_drift(self) -> None:
        scene = Stage()
        scene.attach(scene.box, wiggle, angle=20, period=1)
        scene.attach(scene.box, breathe, amount=0.5, period=1)
        for seconds in (0.3, 0.7, 0.3):
            scene.snapshot(seconds).export("png")
        first = scene.box.matrix
        scene.snapshot(0.3).export("png")
        assert scene.box.matrix.isclose(first)
        scene.snapshot(0.0).export("png")
        assert scene.box.matrix.is_identity

    def test_turns_about_the_center(self) -> None:
        scene = Stage()
        scene.attach(scene.box, wiggle, angle=90, period=4)
        scene.snapshot(1.0).export("png")
        assert scene.box.matrix.map(20, 20).x == pytest.approx(20)
        assert scene.box.matrix.decompose().angle == pytest.approx(90)


def widen(element: svg.types.Drawable, progress: float, *, extra: float = 10.0) -> None:
    element.width = 20 + extra * progress


class TestProgress:
    def width(self, scene: svg.video.Scene, seconds: float) -> float:
        return float(str(scene.snapshot(seconds).root[-1].get("width")))

    def test_detected_once_at_registration(self) -> None:
        from svgwriter._internal._presets import takes_progress

        assert takes_progress(widen) and not takes_progress(sway)
        svg.registry.animation(widen, per_frame=True)
        try:
            assert widen.progress is True
        finally:
            svg.registry.animation.unregister("widen")

    def test_default_duration_and_clamping(self) -> None:
        scene = Stage()
        scene.attach(scene.box, widen)
        assert [self.width(scene, t) for t in (0.0, 0.5, 1.0, 3.0)] == [20.0, 25.0, 30.0, 30.0]

    def test_begin_duration_and_ease(self) -> None:
        scene = Stage()
        scene.attach(scene.box, widen, begin=0.5, duration=0.25, ease="ease-in")  # type: ignore[call-arg]
        assert self.width(scene, 0.0) == 20.0 and self.width(scene, 0.5) == 20.0
        assert 20.0 < self.width(scene, 0.625) < 25.0
        assert self.width(scene, 0.75) == self.width(scene, 1.0) == 30.0

    def test_options_pass_through(self) -> None:
        scene = Stage()
        scene.attach(scene.box, widen, extra=40)
        assert self.width(scene, 1.0) == 60.0

    def test_by_name_shows_the_keywords(self) -> None:
        svg.registry.animation(widen, per_frame=True)
        try:
            scene = Stage()
            motion = scene.box.animate.widen(duration=0.5)
            assert list(inspect.signature(motion.widen).parameters) == ["extra", "begin", "duration", "ease"]
            assert self.width(scene, 0.5) == 30.0
        finally:
            svg.registry.animation.unregister("widen")

    def test_seconds_animations_keep_duration_as_an_option(self) -> None:
        def slide(element: svg.types.Drawable, seconds: float, *, duration: float = 1.0) -> None:
            element.width = 20 + duration * seconds

        scene = Stage()
        scene.attach(scene.box, slide, duration=4)
        assert self.width(scene, 0.5) == 22.0


class TestSnapshotProgress:
    def test_equals_seconds(self) -> None:
        a, b = Stage(), Stage()
        a.attach(a.box, widen)
        b.attach(b.box, widen)
        assert a.snapshot(progress=0.5).root[-1].get("width") == b.snapshot(0.5).root[-1].get("width")

    def test_both_or_neither_raises(self) -> None:
        with pytest.raises(ValueError, match="seconds or progress"):
            Stage().snapshot(1.0, progress=0.5)
        with pytest.raises(ValueError, match="seconds or progress"):
            Stage().snapshot()

    def test_out_of_range_and_no_duration(self) -> None:
        with pytest.raises(ValueError, match="0 to 1"):
            Stage().snapshot(progress=1.5)

        class Open(svg.video.Scene):
            width, height = 10, 10

        with pytest.raises(ValueError, match="duration"):
            Open().snapshot(progress=0.5)
