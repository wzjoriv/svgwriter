"""Batches with the rest of svgwriter: rendering, exporters, parsing, themes, animation and interpolation."""

import io
import zipfile

import numpy as np
import pytest

import svgwriter as svg


def scatter(count=40):
    rng = np.random.default_rng(3)
    x, y = rng.uniform(10, 90, (2, count))
    return svg.batch.circles(x, y, 3, fill=svg.batch.colormap("viridis", x), opacity=0.8)


def page(*elements):
    doc = svg.Document(100, 100)
    for element in elements:
        doc += element
    return doc


def test_rendering_keeps_the_batch_compact_and_draws_every_item():
    batch = scatter()
    doc = page(batch)
    drawn = doc.rasterize()
    assert batch.compact
    np.testing.assert_allclose(drawn, page(batch.clone().expand()).rasterize(), atol=1e-6)
    assert drawn[..., 3].sum() > 0


def test_text_batches_render_as_glyphs():
    labels = svg.batch.texts(["one", "two"], x=[10, 50], y=50, font_size=16)
    assert page(labels).rasterize()[..., 3].sum() > 0 and labels.compact


def test_pptx_keeps_one_shape_per_item():
    data = page(scatter(12)).export("pptx")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        slide = archive.read("ppt/slides/slide1.xml").decode()
    assert slide.count("<p:sp>") == 12


@pytest.mark.parametrize("format", ["pdf", "eps", "tikz"])
def test_vector_exports_hold_every_item(format):
    small, large = page(scatter(5)).export(format), page(scatter(50)).export(format)
    assert len(large) > len(small)


def test_parsed_output_has_real_elements():
    batch = svg.batch.instances(svg.rect(0, 0, 2, 2), [10, 20, 30], 5, angle=[0, 10, 20])
    text = page(batch).to_string()
    parsed = svg.io.parse(text)
    assert [e.tag for e in parsed.iter() if e.tag == "use"] == ["use"] * 3
    assert 'xmlns:xlink="http://www.w3.org/1999/xlink"' in text


def test_theme_roles_style_the_batch():
    batch = scatter(3)
    batch.set(fill=None)
    batch.as_role("dot")
    doc = page(batch)
    doc.theme = svg.themes.get("default").dark
    text = doc.to_string()
    assert ".role-dot" in text and 'class="role-dot"' in text


def test_staggered_animation_per_item():
    batch = svg.batch.circles([10, 20, 30], 50, 4)
    batch.animate.fade_in(1, begin=np.array([0, 0.5, 1]), stagger=0.25)
    begins = [item.children[0].get("begin") for item in batch]
    assert begins == ["0s", "0.75s", "1.5s"]
    frame = page(batch).snapshot(0.75)
    assert frame.root.find(svg.Circle).get("opacity") is not None


def test_whole_batch_animates_as_one_unit():
    batch = svg.batch.circles([10, 30, 50], 50, 4)
    assert "whole" in dir(batch.animate)
    batch.animate.whole.spin(2).fade_in(1)
    assert batch.compact and len(batch) == 3
    spin, fade = (child for child in batch.children[:2] if isinstance(child, svg.Element))
    assert (spin.tag, fade.tag, spin.get("from")) == ("animateTransform", "animate", "0 30 50")
    rendered = page(batch).to_string()
    assert rendered.count("<circle") == 3 and rendered.count("<animate") == 2


def test_show_and_hide_take_the_stagger_as_their_moment():
    batch = svg.batch.circles([10, 20], 50, 4)
    batch.animate.appear(at=1, stagger=1)
    assert [item.children[0].get("begin") for item in batch] == ["1s", "2s"]


def test_interpolate_compact_batches_column_by_column():
    start = svg.batch.circles([0, 10], 0, 1, fill=["red", "blue"])
    end = start.clone().set(fill="white", r=[3, 5]).rotate(90).translate(10, 0)
    middle = svg.ops.interpolate(start, end, 0.5)
    assert middle.compact and middle.get("fill") is None
    assert middle.column("r").tolist() == [2.0, 3.0]
    assert middle.column("fill").tolist() == ["#ff8080", "#8080ff"]
    turned = svg.ops.interpolate(start.clone().expand(), end.clone().expand(), 0.5)
    np.testing.assert_allclose(middle.column("transform"), turned.column("transform"), atol=1e-9)
    assert svg.ops.interpolate(start, svg.batch.circles(0, 0, 1), 0.75).column("cx").tolist() == [0.0]


def test_layout_measures_compact_batches():
    stack = svg.HStack(scatter(5), svg.rect(0, 0, 10, 10), gap=5)
    page(stack).to_string()
    assert stack.bbox.width > 10


def test_pptx_keeps_text_batches_editable():
    labels = svg.batch.texts(["alpha", "beta"], x=[10, 50], y=20, font_size=8)
    data = page(labels).export("pptx")
    assert isinstance(data, bytes)
    slide = zipfile.ZipFile(io.BytesIO(data)).read("ppt/slides/slide1.xml").decode()
    assert "<a:t>alpha</a:t>" in slide and "<a:t>beta</a:t>" in slide
    assert labels.compact


def test_batch_lengths_count_in_the_page_unit_like_single_elements():
    page = svg.Document(size="a4")
    dots = page.add(svg.batch.circles([10, 20], 30, "2mm"))
    bars = page.add(svg.batch.rects([0, 5], 0, svg.mm(3), [svg.cm(1), 4]))
    loose = page.add(svg.batch.circles([1, 2], 3, ["1mm", 4]).expand())
    assert dots.column("r").tolist() == [2.0, 2.0] == [page.circle(0, 0, "2mm").get("r")] * 2
    assert bars.column("width").tolist() == [3.0, 3.0] and bars.column("height").tolist() == [10.0, 4.0]
    assert [item.get("r") for item in loose] == [1.0, 4.0]
    screen = svg.Document(50, 50).add(svg.batch.circles([1], 1, "2mm"))
    assert screen.column("r")[0] == pytest.approx(svg.mm(2).to_user_units())


def test_setting_a_column_drops_its_pending_page_length():
    dots = svg.batch.circles([1, 2], 3, "2mm").set(r=[1, 5])
    assert svg.Document(size="a4").add(dots).column("r").tolist() == [1.0, 5.0]
