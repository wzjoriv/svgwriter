"""``doc.draw_on(target)``: one entry point for every live target, dispatched through ``svg.registry.converter``."""

from __future__ import annotations

import io
import re

import numpy as np
import pytest

import svgwriter as svg

CONVERTERS = svg.registry.converter


def _scene() -> svg.Document:
    doc = svg.Document(200, 100)
    doc.rect(0, 0, 200, 100, fill="lightyellow")
    doc.circle(50, 50, 30, fill="teal", stroke="black", stroke_width=4, stroke_dasharray="6 3",
               stroke_linecap="round", opacity=0.5)
    doc.text("Hi", x=100, y=60, font_size=20, text_anchor="middle", font_weight="bold", font_family="serif")
    return doc


@pytest.fixture
def plt():
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as pyplot

    yield pyplot
    pyplot.close("all")


class Tape:
    """A stand-in target that records what is drawn on it."""

    def __init__(self) -> None:
        self.drawn: list[tuple[float, float]] = []


class TapeConverter(svg.formats.Converter):
    def draws_on(self, target: object) -> bool:
        return isinstance(target, Tape)

    def draw_on(self, document, target, *, scale=1.0):
        target.drawn.append((document.root.width * scale, document.root.height * scale))
        return len(target.drawn)


def test_custom_targets_register_as_converters():
    CONVERTERS.register(TapeConverter, name="zz_tape")
    try:
        tape = Tape()
        assert svg.Document(40, 20).draw_on(tape, scale=2) == 1
        assert tape.drawn == [(80.0, 40.0)]
        assert "zz_tape" in CONVERTERS.drawers() and CONVERTERS.drawer(tape) is CONVERTERS.get("zz_tape")
        with pytest.raises(TypeError, match="size"):
            svg.Document(40, 20).draw_on(tape, size=2)
    finally:
        CONVERTERS.unregister("zz_tape")
    assert CONVERTERS.drawer(Tape()) is None


def test_unknown_target_lists_the_drawing_converters():
    with pytest.raises(TypeError, match=re.escape("no converter draws on builtins.object; converters that draw: "
                                                  "matplotlib, skia (svg.registry.converter adds one)")):
        svg.Document(4, 2).draw_on(object())
    assert not svg.formats.Converter().drawing and CONVERTERS.get("skia").drawing
    with pytest.raises(TypeError, match="draws on nothing"):
        CONVERTERS.get("numpy").draw_on(svg.Document(4, 2), object())


def test_matplotlib_artists_are_native(plt):
    from matplotlib.patches import PathPatch
    from matplotlib.text import Text

    fig, ax = plt.subplots()
    artists = _scene().draw_on(ax, extent=(0, 200, 0, 100), keep_aspect=False)
    assert [type(artist) for artist in artists] == [PathPatch, PathPatch, Text]
    background, circle, text = artists
    assert background.get_path().get_extents().bounds == pytest.approx((0, 0, 200, 100))
    assert circle.get_facecolor()[3] == pytest.approx(0.5) and circle.get_capstyle() == "round"
    assert circle.get_linestyle() not in ("-", "solid") and 4 in circle.get_path().codes
    # placed where the renderer starts the run, in the font file it resolves (not a family name)
    assert text.get_text() == "Hi" and text.get_ha() == "left" and text.get_va() == "baseline"
    assert 80 < text.get_position()[0] < 100 and text.get_position()[1] == pytest.approx(40)
    assert text.get_fontproperties().get_file().endswith((".ttf", ".otf"))
    assert all(artist.axes is ax for artist in artists)


def test_matplotlib_extent_flips_y_and_keeps_the_aspect(plt):
    fig, ax = plt.subplots()
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.set_aspect("equal")
    doc = svg.Document(200, 100)
    doc.rect(0, 0, 20, 10, fill="red")
    [corner] = doc.draw_on(ax, extent=(0, 10, 0, 10))
    # 200 x 100 page in a 10 x 10 box keeps 2:1, centered: y from 2.5 to 7.5
    assert corner.get_path().get_extents().bounds == pytest.approx((0, 7, 1, 0.5))
    [stretched] = doc.draw_on(ax, extent=(0, 10, 0, 10), keep_aspect=False)
    assert stretched.get_path().get_extents().bounds == pytest.approx((0, 9, 1, 1))


def test_matplotlib_default_extent_fills_the_current_limits(plt):
    fig, ax = plt.subplots()
    ax.set_xlim(-1, 1)
    ax.set_ylim(5, 1)  # inverted: the page's top is the axes' top
    [whole] = svg.Document.from_object(svg.rect(0, 0, 10, 10, fill="red")).draw_on(ax, keep_aspect=False)
    assert whole.get_path().get_extents().bounds == pytest.approx((-1, 1, 2, 4))
    assert ax.get_xlim() == (-1, 1) and ax.get_ylim() == (5, 1)


def test_matplotlib_explicit_extent_autoscales_to_include_it(plt):
    fig, ax = plt.subplots()
    svg.Document.from_object(svg.rect(0, 0, 10, 5)).draw_on(ax, extent=(0, 40, 0, 20), keep_aspect=False)
    low, high = ax.get_xlim()
    assert low <= 0 and high >= 40


def test_matplotlib_figure_target_draws_in_figure_fractions(plt):
    fig = plt.figure(figsize=(4, 2))
    artists = _scene().draw_on(fig)
    assert fig.axes == [] and all(artist in fig.artists for artist in artists)
    assert artists[0].get_path().get_extents().bounds == pytest.approx((0, 0, 1, 1))


def test_matplotlib_clip_paths_and_transforms(plt):
    fig, ax = plt.subplots()
    doc = svg.Document(100, 100)
    # the clip is in the rect's own coordinates, so it moves with it: a circle around (80, 20) on the page
    doc.rect(0, 0, 40, 40, fill="orange", stroke="black").translate(60, 0).clip(svg.circle(20, 20, 10))
    [clipped] = doc.draw_on(ax, extent=(0, 100, 0, 100), keep_aspect=False)
    # the whole outline is kept (a baked-in clip would stroke the clip's edge); the clip path cuts it
    assert clipped.get_path().get_extents().bounds == pytest.approx((60, 60, 40, 40))
    region = clipped.get_clip_path()
    assert region is not None
    box = region.get_transformed_path_and_affine()[0].get_extents()
    assert box.bounds == pytest.approx((70, 70, 20, 20), abs=0.5)


def test_matplotlib_gradients_images_and_effects_become_pictures(plt):
    from matplotlib.image import AxesImage

    fig, ax = plt.subplots()
    doc = svg.Document(100, 100)
    doc.rect(10, 10, 80, 30, fill=svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue")))
    doc.add(np.ones((4, 4, 4)))
    doc.circle(20, 80, 8, fill="red").effect("drop_shadow")
    with pytest.warns(svg.errors.ExportLossWarning, match="drawing onto matplotlib: 1 element with filters"):
        artists = doc.draw_on(ax, extent=(0, 100, 0, 100), keep_aspect=False)
    assert [type(artist) for artist in artists] == [AxesImage, AxesImage, AxesImage]
    gradient = artists[0].get_array()
    assert gradient[0, 0, 0] > 0.9 and gradient[0, -1, 2] > 0.9  # the renderer's own picture of the paint
    with pytest.warns(svg.errors.ExportLossWarning, match="1 filter dropped"):
        dropped = doc.draw_on(ax, fallback="drop")
    assert [type(artist).__name__ for artist in dropped] == ["AxesImage", "AxesImage", "PathPatch"]


def test_matplotlib_pdf_stays_vector(plt):
    fig, ax = plt.subplots()
    doc = _scene()
    for index in range(40):
        doc.circle(5 * index, 50, 4, fill="navy")
    doc.draw_on(ax)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="pdf")
    data = buffer.getvalue()
    assert b"/Subtype /Image" not in data and len(data) < 60_000


def test_matplotlib_option_errors(plt):
    fig, ax = plt.subplots()
    with pytest.raises(TypeError, match="extent"):
        _scene().draw_on(ax, extent=(0, 1))
    with pytest.raises(ValueError, match="fallback"):
        _scene().draw_on(ax, fallback="blur")
    with pytest.raises(TypeError, match="flip"):
        _scene().draw_on(ax, flip=True)


def test_to_matplotlib_makes_a_figure_sized_to_the_document(plt):
    from matplotlib.figure import Figure

    figure = _scene().to_object("matplotlib")
    assert isinstance(figure, Figure)
    assert tuple(figure.get_size_inches()) == pytest.approx((2.0, 1.0))
    assert figure.axes == []
    kinds = {type(a).__name__ for a in figure.artists}
    assert {"PathPatch", "Text"} <= kinds

    physical = svg.Document(210 * svg.mm, 297 * svg.mm).to_object("matplotlib")
    assert tuple(physical.get_size_inches()) == pytest.approx((210 / 25.4, 297 / 25.4))


def test_to_matplotlib_saves_vector_pdf(plt):
    buffer = io.BytesIO()
    _scene().to_object("matplotlib").savefig(buffer, format="pdf")
    assert buffer.getvalue().startswith(b"%PDF") and b"/Subtype /Image" not in buffer.getvalue()


def test_to_matplotlib_options_pass_through(plt):
    doc = _scene()
    doc.rect(0, 0, 10, 10, filter="blur")
    figure = doc.to_object("matplotlib", fallback="drop", zorder=7)
    assert all(a.get_zorder() == 7 for a in [a for a in figure.artists if type(a).__name__ == "PathPatch"])
    assert not figure.images and not any("Image" in type(a).__name__ for a in figure.artists)
    with pytest.raises(TypeError):
        doc.to_object("matplotlib", colour="red")


@pytest.mark.parametrize("rendering, interpolation", [(None, "bilinear"), ("pixelated", "nearest")])
def test_images_onto_axes_are_smoothed_like_the_renderer(plt, rendering, interpolation) -> None:
    doc = svg.Document(40, 40)
    doc.add(svg.Image(np.zeros((4, 4, 3)), 0, 0, 40, 40, image_rendering=rendering))
    fig, ax = plt.subplots()
    [picture] = doc.draw_on(ax, extent=(0, 40, 0, 40))
    assert picture.get_interpolation() == interpolation
    plt.close(fig)
