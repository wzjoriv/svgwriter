import pytest

import svgwriter as svg


def _set(begin: str, end: str | None = None, attribute: str = "fill", to: str = "red") -> svg.Element:
    options = {"end": end} if end else {}
    return svg.elements.Set(attribute_name=attribute, to=to, begin=begin, **options)


def _doc() -> tuple[svg.Document, svg.Element, svg.Element]:
    doc = svg.Document(100, 40)
    left = doc.rect(0, 0, 50, 40, id="left", fill="blue")
    right = doc.rect(50, 0, 50, 40, id="right", fill="blue")
    return doc, left, right


def test_without_events_an_event_begin_never_starts():
    doc, left, _ = _doc()
    left.add(_set("click"))
    assert doc.snapshot(10)[0].get("fill") == "blue"


@pytest.mark.parametrize("where", ["left", "#left", (10, 10)])
def test_an_event_by_id_or_point_starts_the_animation(where):
    doc, left, _ = _doc()
    left.add(_set("click"))
    assert doc.snapshot(10, events=[(where, "click", 1)])[0].get("fill") == "red"
    assert doc.snapshot(0.5, events=[(where, "click", 1)])[0].get("fill") == "blue"


def test_the_element_object_and_an_offset():
    doc, left, right = _doc()
    right.add(_set("left.click+2s"))
    shown = [doc.snapshot(t, events=[(left, "click", 1)])[1].get("fill") for t in (2.5, 3.5)]
    assert shown == ["blue", "red"]


def test_registered_names_map_to_svg_events_and_a_click_also_presses():
    doc, left, right = _doc()
    left.add(_set("mouseover"))
    right.add(_set("left.mousedown"))
    shown = doc.snapshot(5, events=[("left", "hover", 1), ("left", "click", 2)])
    assert (shown[0].get("fill"), shown[1].get("fill")) == ("red", "red")


def test_events_bubble_to_ancestors_but_not_to_siblings():
    doc = svg.Document(100, 40)
    group = doc.add(svg.Group(id="g"))
    inner = group.add(svg.rect(0, 0, 10, 10, id="inner"))
    other = doc.rect(20, 0, 10, 10, id="other")
    inner.add(_set("g.click", attribute="stroke"))
    other.add(_set("click"))
    shown = doc.snapshot(5, events=[("inner", "click", 1)])
    assert shown[0][0].get("stroke") == "red" and shown[1].get("fill") is None


def test_end_events_stop_the_animation():
    doc, left, _ = _doc()
    left.add(_set("mouseover", "mouseout"))
    events = [("left", "mouseover", 1), ("left", "mouseout", 2)]
    assert [doc.snapshot(t, events=events)[0].get("fill") for t in (1.5, 3)] == ["red", "blue"]


def test_a_point_moves_the_pointer_so_the_last_element_sees_it_leave():
    doc, left, right = _doc()
    left.add(_set("mouseover", "mouseout"))
    right.add(_set("mouseover", "mouseout"))
    shown = doc.snapshot(5, events=[((10, 10), "mousemove", 1), ((60, 10), "mousemove", 2)])
    assert (shown[0].get("fill"), shown[1].get("fill")) == ("blue", "red")


def test_a_mouseout_at_a_point_leaves_the_element_there_and_the_one_under_the_pointer():
    doc, left, right = _doc()
    left.add(_set("mouseover", "mouseout"))
    right.add(_set("mouseover", "mouseout"))
    over = [((10, 10), "mouseover", 1)]
    assert doc.snapshot(3, events=over)[0].get("fill") == "red"
    assert doc.snapshot(3, events=[*over, ((10, 10), "mouseout", 2)])[0].get("fill") == "blue"
    moved = doc.snapshot(3, events=[*over, ((60, 10), "mouseout", 2)])
    assert (moved[0].get("fill"), moved[1].get("fill")) == ("blue", "blue")


def test_pointer_events_and_visibility_decide_what_a_point_hits():
    doc = svg.Document(100, 40)
    below = doc.rect(0, 0, 50, 40, fill="blue")
    hollow = doc.rect(0, 0, 50, 40, fill="none", stroke="black", stroke_width=4)
    hidden = doc.rect(0, 0, 50, 40, fill="green", visibility="hidden")
    for shape in (below, hollow, hidden):
        shape.add(_set("click", attribute="opacity", to="0.5"))

    def hits(x: float, y: float) -> list[bool]:
        return [s.get("opacity") == "0.5" for s in doc.snapshot(5, events=[((x, y), "click", 1)])]

    assert hits(25, 20) == [True, False, False]  # the unfilled middle and the hidden rect let it through
    assert hits(1, 20) == [False, True, False]  # on the stroke
    hidden.set("pointer-events", "fill")
    assert hits(25, 20) == [False, False, True]


def test_a_point_on_a_use_reaches_the_element_it_shows():
    doc = svg.Document(100, 40)
    source = doc.defs.add(svg.rect(0, 0, 10, 10, id="src", fill="red"))
    source.add(_set("click", to="blue"))
    doc.add(svg.Use.of(source, x=40))
    assert doc.snapshot(5, events=[((45, 5), "click", 1)]).get_element_by_id("src").get("fill") == "blue"
    assert doc.snapshot(5, events=[((5, 5), "click", 1)]).get_element_by_id("src").get("fill") == "red"


def test_hover_style_shows_while_the_pointer_is_over():
    doc, left, _ = _doc()
    left.interact.hover(fill="tomato")
    assert doc.snapshot(3, events=[((10, 10), "mousemove", 1)])[0].get("fill") == "tomato"
    assert doc.snapshot(3, events=[((10, 10), "mousemove", 1), ((60, 10), "mousemove", 2)])[0].get("fill") == "blue"


def test_unknown_events_and_ids_fail_clearly():
    doc, _, _ = _doc()
    with pytest.raises(svg.errors.UnknownNameError):
        doc.snapshot(1, events=[("left", "clik", 0)])
    with pytest.raises(KeyError, match="nowhere"):
        doc.snapshot(1, events=[("nowhere", "click", 0)])
    with pytest.raises(ValueError, match="not in this document"):
        doc.snapshot(1, events=[(svg.rect(0, 0, 1, 1), "click", 0)])


def test_following_a_link_to_an_animation_begins_it():
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
        '<rect id="box" width="10" height="10" fill="white">'
        '<animate id="fade" attributeName="fill" to="blue" begin="indefinite" dur="2s" fill="freeze"/></rect>'
        '<a xlink:href="#fade"><rect x="20" width="10" height="10"/></a></svg>')
    assert doc.snapshot(5).get_element_by_id("box").get("fill") == "white"
    assert doc.snapshot(5, events=[((25, 5), "click", 1)]).get_element_by_id("box").get("fill") == "blue"


@pytest.mark.parametrize(("time", "height"), [(1.0, "15"), (3.0, "35"), (10.0, "40")])
def test_accumulate_sum_builds_on_each_repeat(time, height):
    doc = svg.Document(40, 40)
    bar = doc.rect(0, 0, 10, 0)
    bar.add(svg.Animate(attribute_name="height", from_=10, to=20, dur=2, repeat_count=2, fill="freeze",
                           accumulate="sum"))
    assert doc.snapshot(time)[0].get("height") == height


def test_motion_goes_on_top_of_an_animated_transform():
    doc = svg.Document(200, 200)
    box = doc.rect(0, 0, 10, 10)
    box.add(svg.AnimateMotion(values="0,0;0,100", dur=1, fill="freeze"))
    box.add(svg.AnimateTransform(attribute_name="transform", type="scale", from_=1, to=2, dur=1, fill="freeze"))
    assert doc.snapshot(5)[0].matrix.map(10, 10) == pytest.approx((20, 120))


def test_a_begin_that_loops_on_its_own_end_repeats():
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="red"><set id="blink" attributeName="fill" to="blue" '
        'begin="0s; blink.end + 1s" dur="1s"/></rect><rect fill="red"><set attributeName="fill" to="green" '
        'begin="blink.end" dur="0.5s"/></rect></svg>')
    assert [doc.snapshot(t)[0].get("fill") for t in (0.5, 1.5, 2.5, 3.5, 100.5)] == ["blue", "red", "blue", "red", "blue"]
    assert [doc.snapshot(t)[1].get("fill") for t in (3.2, 3.7, 99.2)] == ["green", "red", "green"]
