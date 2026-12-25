"""Batches: broadcasting, colors, markup equal to element-by-element output, expansion and editing."""

import numpy as np
import pytest

import vecscript as vs

SEED = 7
RNG = np.random.default_rng(SEED)


@pytest.fixture(autouse=True)
def _fresh_rng(monkeypatch):
    """Every test draws the same numbers, whatever ran before it on the worker (xdist, -k, reordering)."""
    monkeypatch.setitem(globals(), "RNG", np.random.default_rng(SEED))


def looped(batch):
    """The same items made one by one with the element classes, in a group like the batch's ``<g>``."""
    group = vs.Group(attributes=dict(batch.attributes))
    for item in batch.clone().items:
        group.add(item.clone())
    return group


def pixels(element):
    doc = vs.Document(120, 120)
    doc += element.clone()
    return doc.rasterize()


@pytest.mark.parametrize("make", [
    lambda: vs.batch.circles(RNG.uniform(0, 99, 20), RNG.uniform(0, 99, 20), RNG.uniform(1, 3, 20)),
    lambda: vs.batch.points(np.arange(5.5, step=0.5), -1.25, 3, fill="red"),
    lambda: vs.batch.rects(RNG.uniform(0, 99, 8), 2, 5.5, [[1], [2]], rx=1, stroke="navy"),
    lambda: vs.batch.lines(0, 0, RNG.normal(size=6), RNG.normal(size=6), stroke_width=[1, 2, 3, 1, 2, 3]),
    lambda: vs.batch.polygons([RNG.uniform(0, 9, (k, 2)) for k in (1, 2, 7)]),
    lambda: vs.batch.polylines([RNG.uniform(0, 9, (k, 2)) for k in (3, 4)], fill="none", stroke="black"),
    lambda: vs.batch.ellipses(RNG.uniform(0, 99, 6), 50, RNG.uniform(1, 9, 6), [[2], [4]][0], fill="teal"),
    lambda: vs.batch.texts(["a", "b & c", "<d>"], x=[0, 10, 20], y=5, font_size=7, text_anchor="middle"),
])
def test_compact_markup_matches_elements_made_one_by_one(make):
    batch = make()
    assert batch.to_string(pretty=False) == looped(batch).to_string(pretty=False)
    assert batch.to_string() == batch.clone().expand().to_string()


@pytest.mark.parametrize("make", [
    lambda: vs.batch.instances(vs.rect(0, 0, 4, 2, id="tile"), [20, 60], 30, angle=[0, 45], scale=3),
    lambda: vs.batch.circles(RNG.uniform(10, 99, 9), 50, 6, fill=["red", "blue", "green"] * 3).rotate(30).scale(
        [1, 2, 1] * 3),
    lambda: vs.batch.texts(["ab", "cd"], x=[20, 60], y=50, font_size=20).rotate([0, 90]),
])
def test_compact_and_expanded_batches_draw_the_same(make):
    batch = make()
    # The two forms compose the same transforms in a different float order, so a pixel exactly on an
    # edge can flip; allow a few such pixels (0.01%) and no visible difference otherwise.
    differing = np.abs(pixels(batch) - pixels(batch.clone().expand())) > 0.05
    assert differing.mean() < 1e-4


def test_arguments_broadcast_with_numpy_rules():
    x, y = np.meshgrid(np.arange(4), np.arange(3))
    batch = vs.batch.circles(x, y, np.arange(4), fill=vs.batch.colormap("viridis", x))
    assert len(batch) == 12
    assert batch.column("r").tolist() == np.broadcast_to(np.arange(4), (3, 4)).ravel().tolist()
    with pytest.raises(ValueError, match="do not broadcast"):
        vs.batch.circles([1, 2, 3], [1, 2], 1)


@pytest.mark.parametrize(("fill", "expected", "alpha"), [
    (["red", "#00ff00"], ["#ff0000", "#00ff00"], None),
    (np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]), ["#ff0000", "#0000ff"], None),
    (np.array([[255, 0, 0, 255], [0, 0, 255, 51]]), ["#ff0000", "#0000ff"], [1.0, 0.2]),
    ([vs.Color.from_string("#00000080"), "white"], ["#000000", "#ffffff"], [128 / 255, 1.0]),
])
def test_color_columns(fill, expected, alpha):
    batch = vs.batch.circles([0, 1], 0, 1, fill=fill)
    assert batch.column("fill").tolist() == expected
    if alpha is None:
        assert "fill-opacity" not in batch.item_attributes
    else:
        assert batch.column("fill_opacity").tolist() == pytest.approx(alpha)


def test_one_value_for_all_sits_on_the_group_when_inherited():
    batch = vs.batch.circles([0, 1], 0, 1, fill="teal", opacity=0.5, stroke_dasharray=[2, 1])
    assert batch.attributes["fill"] == "teal" and batch.get("stroke-dasharray") == [2, 1]
    assert batch.get("opacity") is None and batch.column("opacity").tolist() == [0.5, 0.5]


def test_colormaps():
    assert vs.batch.colormap("grays", [0, 1, 2]).rgb.tolist() == [[0, 0, 0], [0.5, 0.5, 0.5], [1, 1, 1]]
    assert vs.batch.colormap("magma", [5], vmin=0, vmax=1)[0].rgb == pytest.approx(vs.Color.from_string("#fcfdbf").rgba[:3])
    assert set(vs.colors.colormaps.list()) >= {"viridis", "plasma", "inferno", "magma", "cividis", "turbo"}
    with pytest.raises(ValueError, match="viridis"):
        vs.batch.colormap("rainbow", [1])


def test_the_colormap_list_moved_to_the_colormaps_catalog():
    with pytest.raises(AttributeError, match=r"svg\.colors\.colormaps\.list\(\)"):
        vs.batch.colormaps  # noqa: B018


def test_a_colormap_takes_a_colormap_and_keeps_the_shape_of_the_values():
    colormap = vs.colors.Colormap(["black", "white"], stops=[-10, 30], space="srgb")
    colors = vs.batch.colormap(colormap, [[0, 5], [10, 15]], vmin=0, vmax=10)
    assert isinstance(colors, vs.Color) and colors.shape == (2, 2) and colors.rgb.shape == (2, 2, 3)
    assert colors[0, 1].rgb == pytest.approx((0.5, 0.5, 0.5))
    assert colors.hex.tolist() == colormap.rescale(0, 10).at([[0, 5], [10, 15]]).hex.tolist()
    flat = vs.batch.colormap("viridis", [4, 4, 4])
    assert flat.shape == (3,) and flat.rgb.tolist() == [list(vs.colors.colormaps.viridis.colors[0].rgb)] * 3


def test_a_colormap_of_your_own_colors_spaces_them_evenly():
    colormap = vs.batch.colormap(["black", "#ff0000", "white"], [0, 5, 10, 20], vmax=10)
    assert colormap.rgb.tolist() == [[0, 0, 0], [1, 0, 0], [1, 1, 1], [1, 1, 1]]
    assert vs.batch.colormap((vs.colors.navy, "navy"), [3]).rgb.tolist() == [list(vs.colors.navy.rgb)]
    with pytest.raises(ValueError, match="at least two"):
        vs.batch.colormap(["red"], [1])


def test_unknown_keywords_are_rejected():
    with pytest.raises(TypeError, match="fil"):
        vs.batch.circles(0, 0, 1, fil="red")


def test_indexing_expands_and_edits_stick():
    batch = vs.batch.circles([0, 10, 20], 0, 2, fill=["red", "green", "blue"])
    batch[1].r = 9
    batch[-1].fill = "black"
    assert not batch.compact and len(batch) == 3
    assert [item.r for item in batch] == [2.0, 9, 2.0]
    assert batch[1:] == batch.items[1:]
    assert '<circle cx="20" cy="0" r="2" fill="black"/>' in batch.to_string()


def test_set_per_item_and_shared():
    batch = vs.batch.rects([0, 10], 0, 5, 5, fill=["red", "blue"])
    batch.set(fill="gold", width=[1, 2])
    assert batch.attributes["fill"] == "gold" and "fill" not in batch.item_attributes
    assert batch.column("width").tolist() == [1.0, 2.0]
    batch.set(width=None)
    assert "width" not in batch.item_attributes
    batch.expand().set(fill=["red", "blue"], opacity=0.5)
    assert [(item.get("fill"), item.opacity) for item in batch] == [("#ff0000", 0.5), ("#0000ff", 0.5)]
    batch.set(fill="black")
    assert batch.attributes["fill"] == "black" and all(item.get("fill") is None for item in batch)
    with pytest.raises(ValueError, match="one value per item"):
        batch.set(stroke_width=[1, 2, 3])


@pytest.mark.parametrize("about", [None, (5, 5)])
def test_vectorized_transforms_match_element_transforms(about):
    batch = vs.batch.rects(RNG.uniform(0, 50, 6), RNG.uniform(0, 50, 6), 4, 2)
    elements = batch.clone().expand()
    for target in (batch, elements):
        target.translate(np.arange(6), 1).rotate(np.arange(6) * 15, about=about).scale([1, 2, 1, 2, 1, 2], about=about)
    assert batch.compact
    np.testing.assert_allclose(batch.column("transform"), elements.column("transform"), atol=1e-9)
    assert batch.bbox == pytest.approx(elements.bbox)


def test_text_and_instance_items_turn_about_their_anchor_in_both_states():
    labels = vs.batch.texts(["a", "b"], x=[0, 10], y=5).rotate(90)
    np.testing.assert_allclose(labels.column("transform"), labels.clone().expand().column("transform"))
    copies = vs.batch.instances(vs.circle(0, 0, 1), [5, 9], 1).scale(2)
    assert copies.bbox == pytest.approx(vs.BBox(3, -1, 8, 4))
    copies.expand().rotate(30)
    assert copies.bbox.height > 4


@pytest.mark.parametrize("extra", [
    lambda: vs.Animate(attribute_name="opacity", values="1;0", dur=1),
    lambda: vs.Title("blinking"),
])
def test_a_compact_batch_with_an_animation_or_title_keeps_its_box_in_layouts(extra):
    blinking = vs.batch.rects([0, 6], 0, 4, 20)
    blinking.add(extra())
    assert blinking.compact and blinking.visual_bbox == pytest.approx(vs.BBox(0, 0, 10, 20))
    row = vs.HStack(blinking, vs.rect(0, 0, 5, 5), gap=2)
    assert row[1].bbox.x == pytest.approx(12)


def test_clones_share_nothing_mutable():
    batch = vs.batch.circles([0, 1], 0, 1)
    copy = batch.clone().set(r=[5, 6]).translate(1)
    assert batch.column("r").tolist() == [1.0, 1.0] and float(batch.column("transform")[0, 4]) == 0.0
    assert copy.column("r").tolist() == [5.0, 6.0]
    with pytest.raises(ValueError, match="read-only"):
        batch.column("cx")[0] = 3


def test_empty_batch():
    batch = vs.batch.circles([], [], 1)
    assert len(batch) == 0 and batch.bbox.empty
    assert batch.to_string(pretty=False, xml_declaration=False) == "<g/>"


def test_translate_lengths_count_in_the_page_unit():
    doc = vs.Document(100 * vs.mm, 50 * vs.mm)
    dots = doc.add(vs.batch.circles([0, 10], 0, 1)).translate(vs.mm(5), [vs.mm(1), 2])
    assert dots.column("transform")[:, 4:].tolist() == [[5.0, 1.0], [5.0, 2.0]]
