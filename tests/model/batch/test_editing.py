"""Batches edited like groups: adding and removing children, flips, per-item verbs, queries and paints."""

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
