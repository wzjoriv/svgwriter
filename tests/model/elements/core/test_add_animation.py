from __future__ import annotations

import svgwriter as svg


def test_plus_equals_puts_the_animation_inside_the_shape():
    doc = svg.Document(60, 60)
    ball = doc.circle(30, 50, 6, id="ball")
    spin = svg.Animate(attribute_name="cy", values=[50, 10, 50], dur=1)
    ball += spin
    assert doc.root.get_element_by_id("ball") is ball
    assert spin.parent is ball and ball.parent is doc.root


def test_the_animation_moves_the_shape():
    doc = svg.Document(60, 60)
    ball = doc.circle(30, 50, 6, id="ball")
    ball += svg.Animate(attribute_name="cy", from_=50, to=10, dur=1)
    assert float(doc.snapshot(0.5).root.get_element_by_id("ball").get("cy")) == 30


def test_plus_returns_a_shape_holding_the_animations():
    dot = svg.circle(1, 1, 1)
    grown = dot + [svg.elements.Set(attribute_name="r", to=3, begin=1), svg.Animate(attribute_name="cx", to=5, dur=1)]
    assert grown.tag == "circle" and [child.tag for child in grown] == ["set", "animate"]


def test_plus_keeps_a_shape_in_a_tree_where_it_is():
    doc = svg.Document(10, 10)
    dot = doc.circle(1, 1, 1)
    copy = dot + svg.elements.Set(attribute_name="r", to=3)
    assert copy is not dot and len(dot) == 0


def test_other_elements_still_group():
    assert (svg.circle(1, 1, 1) + svg.text("x")).tag == "g"
    mixed = svg.circle(1, 1, 1) + [svg.elements.Set(attribute_name="r", to=3), svg.text("x")]
    assert mixed.tag == "g"
