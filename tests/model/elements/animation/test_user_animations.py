from __future__ import annotations

from typing import Any

import pytest

import vecscript as vs


def my_rise(motion: vs.types.Motion, *, height: float = 8.0, duration: float = 1.0, begin: float = 0.0) -> vs.types.Motion:
    motion.translate(0, -height, duration=duration / 2, begin=begin)
    return motion.translate(0, height, duration=duration / 2, begin=begin + duration / 2)


@pytest.fixture
def registered():
    assert vs.registry.animation(my_rise) is my_rise
    yield "my_rise"
    vs.registry.animation.unregister("my_rise")


class TestAnimationPreset:
    def test_apply_without_registering(self) -> None:
        dot = vs.circle(0, 0, 2)
        motion = dot.animate.pipe(my_rise, height=4, begin=1).fade_in()
        assert isinstance(motion, vs.types.Motion) and motion.element is dot
        assert [child.tag for child in dot.children] == ["animateTransform", "animateTransform", "animate"]
        assert dot.children[1].get("begin") == "1.5s"

    def test_none_return_still_chains(self) -> None:
        def quiet(motion: vs.types.Motion, *, dx: float = 1.0) -> None:
            motion.translate(dx, 0)

        dot = vs.circle(0, 0, 2)
        assert dot.animate.pipe(quiet).element is dot

    def test_by_name(self, registered: str) -> None:
        dot = vs.circle(0, 0, 2)
        assert dot.animate.my_rise(height=4).element is dot and len(dot.children) == 2
        assert "my_rise" in vs.registry.animation.list() and "my_rise" in dir(dot.animate)
        assert dot.animate.my_rise.__name__ == "my_rise" and vs.registry.animation.get("my_rise") is my_rise

    def test_builtins_are_listed(self) -> None:
        names = vs.registry.animation.list()
        assert {"fade_in", "spin", "bounce", "morph"} <= set(names)
        assert not {"pipe", "stagger"} & set(names)

    def test_named_decorator(self) -> None:
        @vs.registry.animation(name="hop")
        def jump(motion: vs.types.Motion, *, height: float = 2.0) -> vs.types.Motion:
            return motion.translate(0, -height)

        try:
            assert callable(jump)
            assert vs.rect(0, 0, 1, 1).animate.hop().element.children[0].tag == "animateTransform"
        finally:
            vs.registry.animation.unregister("hop")

    def test_stagger_uses_user_presets(self, registered: str) -> None:
        group = vs.Group()
        group += [vs.circle(0, 0, 1), vs.circle(5, 0, 1)]
        group.animate.stagger("my_rise", step=0.5, height=2)
        assert group.children[1].children[0].get("begin") == "0.5s"

    def test_snapshot_plays_it(self) -> None:
        doc = vs.Document(20, 20)
        doc.circle(10, 10, 2).animate.pipe(my_rise, height=6)
        assert doc.snapshot(0.5).root.to_string() != doc.snapshot(0).root.to_string()

    @pytest.mark.parametrize("function", [
        lambda: None,
        lambda motion, height=2: motion,
        lambda motion, *more: motion,
    ])
    def test_signature_checked(self, function) -> None:
        with pytest.raises(TypeError, match="animation 'bad'"):
            vs.registry.animation(name="bad")(function)
        assert "bad" not in vs.registry.animation.list()

    def test_options_without_defaults_must_be_given(self) -> None:
        @vs.registry.animation(name="my_flash")
        def my_flash(motion: vs.types.Motion, *, color: str, **timing: Any) -> vs.types.Motion:
            return motion.tween("fill", "black", color, **timing)

        try:
            dot = vs.circle(0, 0, 2)
            dot.animate("my_flash", color="gold", begin=1)
            animation = dot.find(vs.Animate)
            assert animation is not None and (animation.get("to"), animation.get("begin")) == ("gold", "1s")
            with pytest.raises(TypeError, match="color"):
                dot.animate("my_flash")
        finally:
            vs.registry.animation.unregister("my_flash")

    def test_var_keyword_allowed(self) -> None:
        vs.registry.animation(name="forward")(lambda motion, **timing: motion.fade_in(**timing))
        vs.registry.animation.unregister("forward")

    def test_taken_names_name_their_owner(self, registered: str) -> None:
        with pytest.raises(ValueError, match=r"'spin' is already registered by vecscript\..*spin \(built in\)"):
            vs.registry.animation(name="spin")(my_rise)
        with pytest.raises(ValueError, match=r"'my_rise' is already registered by .*my_rise; pass replace=True"):
            vs.registry.animation(my_rise)
        for name in ("two words", "_hidden", "3d", "pipe", "stagger"):
            with pytest.raises(ValueError, match="identifiers"):
                vs.registry.animation(name=name)(my_rise)

    def test_replace_user_and_builtin(self, registered: str) -> None:
        def taller(motion: vs.types.Motion, *, height: float = 20.0) -> vs.types.Motion:
            return my_rise(motion, height=height)

        vs.registry.animation(name="my_rise", replace=True)(taller)
        assert vs.registry.animation.get("my_rise") is taller

        def slow_spin(motion: vs.types.Motion, *, duration: float = 9.0) -> vs.types.Motion:
            return vs.types.Motion.spin(motion, duration)

        vs.registry.animation(name="spin", replace=True)(slow_spin)
        try:
            dot = vs.circle(0, 0, 2)
            dot.animate.spin()
            assert dot.children[0].get("dur") == "9s"
        finally:
            vs.registry.animation.unregister("spin")
        dot = vs.circle(0, 0, 2)
        dot.animate.spin()
        assert dot.children[0].get("dur") != "9s"

    def test_unknown_name_suggests(self, registered: str) -> None:
        motion = vs.rect(0, 0, 1, 1).animate
        with pytest.raises(AttributeError, match="did you mean 'my_rise'"):
            motion.my_risee()
        with pytest.raises(AttributeError, match="did you mean 'fade_in'"):
            motion.fadein()
        assert not hasattr(motion, "nothing_like_it")

    def test_unregister_unknown(self) -> None:
        with pytest.raises(KeyError, match="unknown animation"):
            vs.registry.animation.unregister("never")
        with pytest.raises(KeyError, match="built in"):
            vs.registry.animation.unregister("fade_in")
