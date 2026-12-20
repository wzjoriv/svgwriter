from __future__ import annotations

from typing import Any

import pytest

import svgwriter as svg


def rise(motion: svg.types.Motion, *, height: float = 8.0, duration: float = 1.0, begin: float = 0.0) -> svg.types.Motion:
    motion.translate(0, -height, duration=duration / 2, begin=begin)
    return motion.translate(0, height, duration=duration / 2, begin=begin + duration / 2)


@pytest.fixture
def registered():
    assert svg.registry.animation(rise) is rise
    yield "rise"
    svg.registry.animation.unregister("rise")


class TestAnimationPreset:
    def test_apply_without_registering(self) -> None:
        dot = svg.circle(0, 0, 2)
        motion = dot.animate.pipe(rise, height=4, begin=1).fade_in()
        assert isinstance(motion, svg.types.Motion) and motion.element is dot
        assert [child.tag for child in dot.children] == ["animateTransform", "animateTransform", "animate"]
        assert dot.children[1].get("begin") == "1.5s"

    def test_none_return_still_chains(self) -> None:
        def quiet(motion: svg.types.Motion, *, dx: float = 1.0) -> None:
            motion.translate(dx, 0)

        dot = svg.circle(0, 0, 2)
        assert dot.animate.pipe(quiet).element is dot

    def test_by_name(self, registered: str) -> None:
        dot = svg.circle(0, 0, 2)
        assert dot.animate.rise(height=4).element is dot and len(dot.children) == 2
        assert "rise" in svg.registry.animation.list() and "rise" in dir(dot.animate)
        assert dot.animate.rise.__name__ == "rise" and svg.registry.animation.get("rise") is rise

    def test_builtins_are_listed(self) -> None:
        names = svg.registry.animation.list()
        assert {"fade_in", "spin", "bounce", "morph"} <= set(names)
        assert not {"pipe", "stagger"} & set(names)

    def test_named_decorator(self) -> None:
        @svg.registry.animation(name="hop")
        def jump(motion: svg.types.Motion, *, height: float = 2.0) -> svg.types.Motion:
            return motion.translate(0, -height)

        try:
            assert callable(jump)
            assert svg.rect(0, 0, 1, 1).animate.hop().element.children[0].tag == "animateTransform"
        finally:
            svg.registry.animation.unregister("hop")

    def test_stagger_uses_user_presets(self, registered: str) -> None:
        group = svg.Group()
        group += [svg.circle(0, 0, 1), svg.circle(5, 0, 1)]
        group.animate.stagger("rise", step=0.5, height=2)
        assert group.children[1].children[0].get("begin") == "0.5s"

    def test_snapshot_plays_it(self) -> None:
        doc = svg.Document(20, 20)
        doc.circle(10, 10, 2).animate.pipe(rise, height=6)
        assert doc.snapshot(0.5).root.to_string() != doc.snapshot(0).root.to_string()

    @pytest.mark.parametrize("function", [
        lambda: None,
        lambda motion, height=2: motion,
        lambda motion, *more: motion,
    ])
    def test_signature_checked(self, function) -> None:
        with pytest.raises(TypeError, match="animation 'bad'"):
            svg.registry.animation(name="bad")(function)
        assert "bad" not in svg.registry.animation.list()

    def test_options_without_defaults_must_be_given(self) -> None:
        @svg.registry.animation(name="flash")
        def flash(motion: svg.types.Motion, *, color: str, **timing: Any) -> svg.types.Motion:
            return motion.tween("fill", "black", color, **timing)

        try:
            dot = svg.circle(0, 0, 2)
            dot.animate("flash", color="gold", begin=1)
            animation = dot.find(svg.Animate)
            assert animation is not None and (animation.get("to"), animation.get("begin")) == ("gold", "1s")
            with pytest.raises(TypeError, match="color"):
                dot.animate("flash")
        finally:
            svg.registry.animation.unregister("flash")

    def test_var_keyword_allowed(self) -> None:
        svg.registry.animation(name="forward")(lambda motion, **timing: motion.fade_in(**timing))
        svg.registry.animation.unregister("forward")

    def test_taken_names_name_their_owner(self, registered: str) -> None:
        with pytest.raises(ValueError, match=r"'spin' is already registered by svgwriter\..*spin \(built in\)"):
            svg.registry.animation(name="spin")(rise)
        with pytest.raises(ValueError, match=r"'rise' is already registered by .*rise; pass replace=True"):
            svg.registry.animation(rise)
        for name in ("two words", "_hidden", "3d", "pipe", "stagger"):
            with pytest.raises(ValueError, match="identifiers"):
                svg.registry.animation(name=name)(rise)

    def test_replace_user_and_builtin(self, registered: str) -> None:
        def taller(motion: svg.types.Motion, *, height: float = 20.0) -> svg.types.Motion:
            return rise(motion, height=height)

        svg.registry.animation(name="rise", replace=True)(taller)
        assert svg.registry.animation.get("rise") is taller

        def slow_spin(motion: svg.types.Motion, *, duration: float = 9.0) -> svg.types.Motion:
            return svg.types.Motion.spin(motion, duration)

        svg.registry.animation(name="spin", replace=True)(slow_spin)
        try:
            dot = svg.circle(0, 0, 2)
            dot.animate.spin()
            assert dot.children[0].get("dur") == "9s"
        finally:
            svg.registry.animation.unregister("spin")
        dot = svg.circle(0, 0, 2)
        dot.animate.spin()
        assert dot.children[0].get("dur") != "9s"

    def test_unknown_name_suggests(self, registered: str) -> None:
        motion = svg.rect(0, 0, 1, 1).animate
        with pytest.raises(AttributeError, match="did you mean 'rise'"):
            motion.risee()
        with pytest.raises(AttributeError, match="did you mean 'fade_in'"):
            motion.fadein()
        assert not hasattr(motion, "nothing_like_it")

    def test_unregister_unknown(self) -> None:
        with pytest.raises(KeyError, match="unknown animation"):
            svg.registry.animation.unregister("never")
        with pytest.raises(KeyError, match="built in"):
            svg.registry.animation.unregister("fade_in")
