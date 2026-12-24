from __future__ import annotations

import shutil
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.errors import FFmpegNotFoundError
from svgwriter.motion.video import Scene


class Orbit(svg.video.Scene):
    width, height, fps, duration = 20, 10, 4, 1.0

    def build(self, doc: svg.Document) -> None:
        self.dot = doc.circle(0, 5, 2)

    def step(self, seconds: float) -> None:
        self.dot.cx = 20 * seconds


def test_defaults() -> None:
    scene = Scene()
    assert (scene.width, scene.height, scene.fps, scene.duration, scene.renderer) == (640, 360, 30, None, "raster")
    assert scene.name == "Scene" and len(scene.document) == 0
    assert repr(Orbit()) == "<Orbit 'Orbit' 20x10 at 4 fps>"


def test_build_runs_once_with_class_size() -> None:
    scene = Orbit()
    assert scene.document is scene.document
    assert scene.document.root.get("viewBox").width == 20


def test_theme_class_attribute_themes_the_built_document() -> None:
    class Night(Scene):
        theme = svg.themes.get("default").dark
        width, height = 40, 30

        def build(self, doc: svg.Document) -> None:
            self.title = doc.text("Hi", x=4, y=20).as_role("title")

    night = Night()
    assert night.document.theme.label == "Default Dark"
    view_box = night.document.root.get("viewBox")
    assert view_box is not None and view_box.width == 40
    with svg.themes.get("paper"):
        assert Scene().document.theme.name == "paper"


def test_frames_call_step_with_absolute_time() -> None:
    scene = Orbit()
    seen = []
    scene.step = lambda seconds: seen.append(seconds)  # type: ignore[method-assign]
    frames = list(scene.frames())
    assert [f.index for f in frames] == [0, 1, 2, 3] and seen == [0, 0.25, 0.5, 0.75]
    assert len(list(scene.frames(fps=2, duration=2))) == 4


def test_render_moves_and_plays_smil() -> None:
    scene = Orbit()
    assert scene.snapshot(0.5).export("png").startswith(b"\x89PNG") and scene.dot.cx == 10
    doc = svg.Document(10, 10)
    doc.circle(5, 5, 1).add(svg.Animate(attribute_name="r", from_=1, to=4, dur=1))
    smil = Scene(doc, name="pulse")
    assert smil.name == "pulse" and len(list(smil.frames())) == 30


def test_duration_required_without_smil() -> None:
    with pytest.raises(ValueError, match="duration"):
        next(Scene(svg.Document(4, 4)).frames())


def test_notebook_display_is_the_animated_svg() -> None:
    doc = svg.Document(10, 10)
    doc.circle(5, 5, 1).animate.fade_in(1)
    scene = Scene(doc)
    assert scene._repr_svg_() == doc._repr_svg_() and "<animate" in scene._repr_svg_()
    assert scene._repr_html_() == doc._repr_html_()


def test_save_defaults_to_name_mp4(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FFmpegNotFoundError):
        Orbit().save(encoder=svg.video.backends.ffmpeg.configure(executable="no-such-ffmpeg-xyz"))
    if shutil.which("ffmpeg"):
        assert Orbit().save() == Path("Orbit.mp4") and (tmp_path / "Orbit.mp4").stat().st_size > 0
        assert Orbit().save("frames.png", renderer="raster").name == "frames_%04d.png"
        assert len(list(tmp_path.glob("frames_*.png"))) == 4


def test_a_document_cannot_replace_a_scene_classes_build():
    with pytest.raises(TypeError, match="defines build"):
        Orbit(svg.Document(20, 10))
    assert Scene(svg.Document(20, 10)).document.root.get("viewBox").width == 20


class _Stacked(svg.video.Scene):
    width, height, duration = 120, 80, 1.0

    def build(self, doc: svg.Document) -> None:
        stack = svg.VStack(svg.text("Ab", font_size=20), svg.text("cd", font_size=10), gap=4)
        stack.matrix = svg.Matrix.translate(10, 10)
        doc += stack


def test_render_settles_layout_like_rasterize():
    import numpy as np

    from svgwriter.model.elements.structure import Pixels

    scene = _Stacked()
    png = np.rint(Pixels.decode(scene.snapshot(0.5).export("png")).rgba() * 255)
    rows = np.where(png[..., 3].max(axis=1) > 0)[0]
    assert rows.min() >= 10 and rows.max() > 30
    expected = np.rint(scene.snapshot(0.5).rasterize() * 255)
    assert np.abs(png[..., 3].astype(float) - expected[..., 3]).max() <= 1


def test_frames_keep_the_transform_of_placed_text() -> None:
    import numpy as np
    import skia

    class Placed(svg.video.Scene):
        width, height, fps, duration = 120, 60, 2, 1.0

        def build(self, doc: svg.Document) -> None:
            doc.rect(0, 0, 120, 60, fill="white")
            top = doc.text("Top", font_size=16)
            top.place(10, 20, at="bottom_left")
            top.animate.fade_in(0.1)
            doc.text("Under", font_size=16).below(top, gap=6, align="left")
            stack = svg.VStack(svg.text("One", font_size=12), svg.text("Two", font_size=12), gap=2)
            stack.place(70, 10, at="top_left")
            doc += stack

    scene = Placed()
    frame = list(scene.frames())[-1]
    pixels = np.frombuffer(frame.data, np.uint8).reshape(frame.height, frame.width, 4)
    still = Placed()
    still.build(document := svg.Document(120, 60))
    expected = document.rasterize(background="white", snapshot=True)
    info = skia.ImageInfo.Make(expected.width(), expected.height(), skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType)
    reference = np.empty((expected.height(), expected.width(), 4), np.uint8)
    expected.readPixels(info, reference, info.minRowBytes())
    assert (reference[..., :3] < 128).any(axis=2).sum() > 100
    assert np.array_equal(pixels[..., :3], reference[..., :3])
