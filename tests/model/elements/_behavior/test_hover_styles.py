import numpy as np
import pytest

import svgwriter as svg


def test_hover_rules_are_written_while_saving_only():
    doc = svg.Document(width=40, height=20)
    button = doc.rect(0, 0, 40, 20, fill="teal").interact.hover(fill="tomato")
    text = doc.to_string()
    assert f"#{button.id}:hover {{ fill:tomato !important }}" in text
    assert all(child.get("id") != "svgwriter-hover" for child in doc.root.children)


def test_hover_beats_roles_and_still_output_shows_the_resting_state():
    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 40, 20, fill="#008080").as_role("box").interact.hover(fill="#ff0000")
    assert np.asarray(doc.rasterize())[5, 5, 0] == 0


def test_calls_add_to_the_hover_style_and_clones_keep_their_own():
    one = svg.circle(0, 0, 5).interact.hover(fill="red")
    two = one.clone().interact.hover(stroke="blue")
    doc = svg.Document(width=20, height=20)
    doc += one
    assert "stroke:blue" not in doc.to_string()
    one.interact.hover(opacity=0.5)
    assert "fill:red !important;opacity:0.5 !important" in doc.to_string()
    assert two is not one


def test_geometry_cannot_change_on_hover():
    with pytest.raises(ValueError, match="not a presentation property"):
        svg.circle(0, 0, 5).interact.hover(r=8)


def test_hover_theme_references_follow_the_document_theme():
    doc = svg.Document(10, 10)
    doc.circle(5, 5, 2, id="h").interact.hover(fill="{palette.accent}", stroke="={palette.primary}")
    assert "#h:hover { fill:#fbbf24 !important;stroke:#0f766e !important }" in doc.to_string()
    doc.theme = svg.themes.get("default").dark
    text = doc.to_string()
    assert "{palette" not in text and "fill:#fbbf24" not in text


def test_hover_filter_element_joins_defs_whether_placed_before_or_after():
    doc = svg.Document(width=40, height=20)
    doc.rect(0, 0, 10, 10, id="a").interact.hover(filter=svg.filters.glow())
    early = svg.rect(0, 0, 5, 5, id="b")
    early.interact.hover(filter=svg.filters.glow())
    doc.add(early)
    copy = early.clone()
    doc.add(copy)
    text = doc.to_string()
    for element_id in ("a", "b", copy.id):
        ref = text.split(f"#{element_id}:hover {{ filter:url(#")[1].split(")")[0]
        assert doc.get_element_by_id(ref).tag == "filter"
        assert doc.get_element_by_id(ref).parent.tag == "defs"
