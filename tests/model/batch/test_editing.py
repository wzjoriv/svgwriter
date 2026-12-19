"""Batches edited like groups: adding and removing children, flips, per-item verbs, queries and paints."""

import numpy as np
import pytest

import svgwriter as svg


def markup(element):
    return element.to_string(pretty=False, xml_declaration=False)


@pytest.mark.parametrize("edit", [
    lambda b, c: b.append(c),
    lambda b, c: b.add(c),
    lambda b, c: b.extend([c]),
    lambda b, c: b.__iadd__([c]),
])
def test_adding_a_drawn_child_expands_and_draws_it_last(edit):
    dots = svg.batch.circles([10, 30], 20, 6)
    edit(dots, svg.rect(0, 0, 1, 1))
    assert not dots.compact
    assert len(dots) == 3
    assert [item.tag for item in dots] == ["circle", "circle", "rect"]
    assert markup(dots).index("<rect") > markup(dots).rindex("<circle")


def test_insert_and_remove_expand_first():
    dots = svg.batch.circles([10, 30], 20, 6)
    dots.insert(1, svg.rect(0, 0, 1, 1))
    assert [item.tag for item in dots] == ["circle", "rect", "circle"]
    dots.remove(dots[0])
    assert len(dots) == 2


def test_titles_and_animations_keep_the_batch_compact():
    dots = svg.batch.circles([10, 30], 20, 6)
    dots.append(svg.title("dots"))
    assert dots.compact and len(dots) == 2
    assert markup(dots).startswith("<g><title>dots</title><circle")


def test_instance_batches_keep_their_shape_first():
    marks = svg.batch.instances(svg.rect(0, 0, 2, 2), [10, 30], 20)
    marks.append(svg.circle(1, 1, 1))
    assert marks.shape is not None
    assert [item.tag for item in marks.items] == ["use", "use", "circle"]


@pytest.mark.parametrize("compact", [True, False])
@pytest.mark.parametrize("flip", ["flip_x", "flip_y"])
def test_flips_mirror_each_item_like_single_elements(flip, compact):
    bars = svg.batch.rects([0, 20], [0, 5], 10, 2)
    if not compact:
        bars.expand()
    getattr(bars, flip)()
    singles = [getattr(svg.rect(x, y, 10, 2), flip)() for x, y in ((0, 0), (20, 5))]
    assert bars.column("transform").tolist() == [[s.matrix.a, s.matrix.b, s.matrix.c, s.matrix.d, s.matrix.e, s.matrix.f] for s in singles]


def test_color_lists_take_color_objects():
    dots = svg.batch.circles([0, 1], 0, 1, fill=[svg.Color("red"), "blue"])
    assert dots.column("fill").tolist() == ["#ff0000", "#0000ff"]
    dots.set(stroke=(svg.Color("green"), svg.Color("#ff000080")))
    assert dots.column("stroke").tolist() == ["#008000", "#ff0000"]
    assert dots.column("stroke-opacity").round(2).tolist() == [1.0, 0.5]


def test_one_paint_server_per_item_is_refused_clearly():
    shade = svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue"))
    with pytest.raises(TypeError, match="one linearGradient for all its items"):
        svg.batch.circles([0, 1], 0, 1, fill=[shade, shade])
    assert "url(#" in markup(svg.batch.circles([0, 1], 0, 1, fill=shade))


@pytest.mark.parametrize("compact", [True, False])
def test_skew_acts_on_each_item_like_single_elements(compact):
    bars = svg.batch.rects([0, 20], [0, 5], 10, 4)
    if not compact:
        bars.expand()
    bars.skew([10, 30], [0, 20])
    singles = [svg.rect(0, 0, 10, 4).skew(10, 0), svg.rect(20, 5, 10, 4).skew(30, 20)]
    expected = [[s.matrix.a, s.matrix.b, s.matrix.c, s.matrix.d, s.matrix.e, s.matrix.f] for s in singles]
    assert np.allclose(bars.column("transform"), expected)


@pytest.mark.parametrize(("verb", "args"), [
    ("rotate_x", ([10, 20],)), ("rotate_y", ([10, 20],)), ("rotate_z", ([10, 20],)),
    ("translate_z", ([1, 2],)), ("scale_z", ([1, 2],)), ("perspective", ([100, 200],)),
])
def test_three_d_verbs_name_the_per_item_ones_when_given_arrays(verb, args):
    dots = svg.batch.circles([0, 10], 0, 2)
    with pytest.raises(TypeError, match=f"{verb}.*whole batch.*translate, rotate, scale, skew"):
        getattr(dots, verb)(*args)


def test_three_d_verbs_with_one_value_turn_the_group():
    dots = svg.batch.circles([0, 10], 0, 2).rotate_x(60)
    assert dots.compact
    assert "transform" in dots.attributes


@pytest.mark.parametrize("query", [
    lambda root: root.find_all("circle"),
    lambda root: root.find_all(svg.Circle),
    lambda root: list(root.iter("circle")),
    lambda root: [root.find("circle")] * 2,
])
def test_queries_find_the_items_of_compact_batches(query):
    doc = svg.Document(50, 50)
    dots = doc.add(svg.batch.circles([10, 30], 20, 6))
    found = query(doc.root)
    assert len(found) == 2 and all(item.tag == "circle" for item in found)
    assert not dots.compact
    found[0].r = 9
    assert dots[0].r == 9


def test_queries_for_other_elements_keep_batches_compact():
    doc = svg.Document(50, 50)
    dots = doc.add(svg.batch.circles([10, 30], 20, 6))
    doc.add(svg.rect(0, 0, 5, 5))
    assert len(doc.root.find_all("rect")) == 1
    assert doc.root.find(svg.Text) is None
    assert sum(1 for _ in doc.root.iter()) >= 3
    assert dots.compact


def test_lengths_as_shared_attributes_are_written():
    dots = svg.batch.circles([0, 1], 0, 1, opacity=svg.percent(50))
    assert all('opacity="50%"' in item for item in dots.item_markup())


def test_unit_strings_place_geometry_like_lengths():
    by_text = svg.batch.circles(["2mm", 5], "1in", "3px")
    by_length = svg.batch.circles([svg.mm(2), 5], svg.inch(1), 3)
    assert by_text.item_markup() == by_length.item_markup()


def test_text_positions_are_keywords_like_single_texts():
    with pytest.raises(TypeError):
        svg.batch.texts(["a"], [0], 0)  # pyright: ignore[reportCallIssue]
    assert svg.batch.texts(["a", "b"], x=[0, 5]).item_markup() == ['<text x="0" y="0">a</text>',
                                                                 '<text x="5" y="0">b</text>']


def test_union_merges_items_and_to_path_joins_them():
    tiles = svg.batch.rects([0, 5, 30], 0, 10, 10, fill="teal").translate(1, 0)
    merged = tiles.union()
    joined = tiles.to_path()
    assert tiles.compact
    assert merged.exact_bbox.width == joined.exact_bbox.width == 40
    assert len(list(merged.d.subpaths())) == 2 and len(list(joined.d.subpaths())) == 3
    assert joined.get("fill") == "teal"


def test_union_of_many_outlines_matches_pairwise_union():
    import svgwriter.ops as ops

    dots = [svg.circle(i * 3, 0, 2) for i in range(9)]
    assert ops.exact_bbox(ops.union(*dots)) == ops.exact_bbox(dots[0].union(*dots[1:]))
    assert len(list(ops.union(*dots).subpaths())) == 1


def test_instances_pick_one_of_several_shapes_per_copy():
    shapes = [svg.rect(0, 0, 4, 4), svg.circle(10, 10, 3), svg.paths.star(0, 0, 5, 2)]
    marks = svg.batch.instances(shapes, [0, 20, 40, 60], 5, scale=[1, 2, 1, 1], pick=[2, 0, 1, 2])
    assert len(marks.shapes) == 3 and marks.compact
    compact = markup(marks)
    assert compact.count("<use") == 4 and compact.count("<rect") == 1
    links = [use.href for use in marks.clone()]
    assert links == [marks.shapes[i].iri for i in (2, 0, 1, 2)]
    drawn = []
    for copy in (marks.clone(), marks.clone().expand()):
        doc = svg.Document(80, 20)
        doc.add(copy)
        drawn.append(doc.rasterize())
    np.testing.assert_allclose(*drawn, atol=1e-6)
    for use, x in zip(marks.clone().expand().items, [0, 20, 40, 60], strict=True):
        assert use.bbox.center.x == pytest.approx(x)


def test_instances_with_one_shape_and_bad_picks():
    single = svg.batch.instances(svg.rect(0, 0, 4, 4), [0, 10], 0, pick=0)
    shape = single.shape
    assert shape is not None
    assert single.item_markup()[0].startswith(f'<use xlink:href="#{shape.id}"')
    with pytest.raises(ValueError, match="pick must be a position"):
        svg.batch.instances([svg.rect(0, 0, 1, 1)], [0, 1], 0, pick=[0, 3])
