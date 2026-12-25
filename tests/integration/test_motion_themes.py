"""Interpolating and morphing themed elements; SMIL and behaviors playing together."""

import pytest

import vecscript as vs

SPEED = 20
FADE = 1.0


def test_interpolate_between_themed_elements_switches_roles_halfway():
    a = vs.rect(0, 0, 10, 10).as_role("shape")
    b = vs.rect(20, 0, 20, 10).as_role("accent")
    early, late = vs.ops.interpolate(a, b, 0.25), vs.ops.interpolate(a, b, 0.75)
    assert (early.classes, late.classes) == (["role-shape"], ["role-accent"])
    assert early.get("width") == pytest.approx(12.5)
    doc = vs.Document(50, 20, color_scheme="dark")
    doc += late
    assert ".role-accent" in doc.to_string()


def test_morph_between_themed_shapes_keeps_the_role():
    doc = vs.Document(60, 20, color_scheme="dark")
    square = doc.add(vs.rect(0, 0, 10, 10).as_role("shape").to_path())
    start = str(square.get("d"))
    square.animate.morph(vs.circle(30, 5, 5).to_path(), 2)
    middle = doc.snapshot(1.0).root.find(vs.Path)
    assert middle.classes == ["role-shape"] and str(middle.get("d")) != start
    assert ".role-shape" in doc.snapshot(1.0).to_string()


def test_per_frame_and_smil_play_together():
    @vs.registry.animation(per_frame=True)
    def integration_drift(element: vs.types.Drawable, seconds: float, *, speed: float = SPEED) -> None:
        element.matrix = element.home.matrix
        element.translate(speed * seconds, 0)

    class Both(vs.video.Scene):
        width, height, fps, duration = 100, 40, 4, 2.0

        def build(self, doc: vs.Document) -> None:
            self.box = doc.rect(0, 10, 10, 10).as_role("shape")
            self.box.animate.fade_in(FADE)
            self.box.animate.integration_drift()

    try:
        baked = Both().bake()
        frame = baked.snapshot(0.5)
        box = frame.root.find(vs.Rect)
        assert float(box.get("opacity")) == pytest.approx(0.5)
        assert box.bbox.x == pytest.approx(SPEED * 0.5)
        assert ".role-shape" in frame.to_string()
    finally:
        vs.registry.animation.unregister("integration_drift")
