"""What a scene shows in a notebook: the animation, or the moment the user moved it to."""

import svgwriter as svg


class Slide(svg.Scene):
    width, height, fps, duration = 40, 10, 4, 1.0

    def build(self, doc):
        self.box = doc.rect(0, 0, 10, 10)

    def update(self, seconds):
        self.box.x = 30 * seconds


class Faster(Slide):
    def update(self, seconds):
        super().update(seconds * 2)


def test_fresh_scene_shows_the_animation():
    scene = Slide()
    assert scene.time is None and "<animate" in scene._repr_svg_()


def test_manual_update_shows_that_moment():
    scene = Slide()
    scene.update(0.5)
    markup = scene._repr_svg_()
    assert scene.time == 0.5 and "<animate" not in markup and 'x="15"' in markup


def test_at_and_time_hold_and_none_plays_again():
    scene = Slide()
    scene.at(1.0)
    assert scene.time == 1.0
    scene.time = 0.0
    assert scene.box.x == 0 and scene.time == 0.0
    scene.time = None
    assert "<animate" in scene._repr_svg_()


def test_rendering_does_not_hold_a_moment():
    scene = Faster()
    list(scene.frames())
    scene.bake()
    scene.render_png(0.5)
    assert scene.time is None
    scene.update(0.25)
    assert scene.time == 0.25 and scene.box.x == 15
