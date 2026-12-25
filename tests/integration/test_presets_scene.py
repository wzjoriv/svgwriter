"""Every preset kind in one scene with layout and theme roles; baking it and exporting it to PowerPoint."""

import warnings
from typing import Any

import pytest

import vecscript as vs

SLIDE_PX = 40


@pytest.fixture
def presets():
    @vs.registry.shape(role="accent")
    def integration_badge(cx: float, cy: float, r: float, **kwargs: Any) -> vs.Circle:
        return vs.circle(cx, cy, r, **kwargs)

    @vs.registry.animation
    def integration_pop(motion: vs.types.Motion, *, duration: float = 1.0) -> vs.types.Motion:
        return motion.fade_in(duration)

    @vs.registry.animation(per_frame=True)
    def integration_slide(element: vs.types.Drawable, seconds: float, *, dx: float = SLIDE_PX) -> None:
        element.matrix = element.home.matrix
        element.translate(dx * seconds, 0)

    vs.registry.size("integration-card", 320, 180)
    yield integration_badge
    for kind, name in (("shape", "integration_badge"), ("animation", "integration_pop"),
                       ("animation", "integration_slide"), ("size", "integration-card")):
        getattr(vs.registry, kind).unregister(name)


def scene(badge):
    class Card(vs.video.Scene):
        size = "integration-card"
        fps = 4
        duration = 1.0

        def build(self, doc: vs.Document) -> None:
            doc.theme = vs.themes.get("default").dark
            label = vs.text("Hi", font_size=12).as_role("text")
            self.card = vs.HStack(badge(0, 0, 10), label, gap=6, padding=8, fill="surface")
            doc += self.card
            label.animate.integration_pop(duration=0.5)
            self.card.animate.integration_slide()

    return Card()


def test_presets_meet_in_one_scene(presets):
    card = scene(presets)
    doc = card.document
    assert (float(doc.root.get("width")), doc.theme.label) == (320, "Default Dark")
    assert card.card[0].classes == ["role-accent"]
    assert card.snapshot(0.5).export("png")[:4] == b"\x89PNG"


def test_baking_keeps_layout_roles_and_motion(presets):
    card = scene(presets)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        baked = card.bake()
    text = baked.to_string()
    assert baked.theme.label == "Default Dark"
    assert all(f".role-{role}" in text for role in ("surface", "accent", "text"))
    assert "<animateTransform" in text and 'attributeName="opacity"' in text
    group = baked.snapshot(1.0).root.find(vs.Group)
    assert group.matrix.map(0, 0).x == pytest.approx(SLIDE_PX)


def test_powerpoint_of_the_baked_scene_keeps_the_effects(presets, tmp_path):
    pptx = pytest.importorskip("pptx")
    path = tmp_path / "card.pptx"
    scene(presets).save(path)
    slide = pptx.Presentation(str(path)).slides[0]
    xml = slide._element.xml
    assert "p:timing" in xml and "<p:animMotion" in xml and "<p:animEffect" in xml
    assert len(slide.shapes) >= 3
