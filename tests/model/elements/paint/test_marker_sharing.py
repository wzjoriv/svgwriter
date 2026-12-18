"""Equal definitions are written once; markers are named by their preset."""

import pytest

import svgwriter as svg


def _count(doc, tag):
    return doc.to_string().count(f"<{tag} ")


def test_the_same_marker_preset_on_three_lines_is_one_definition():
    doc = svg.Document(100, 20)
    for y in (2, 5, 8):
        doc.line(0, y, 10, y, stroke="black", marker_end=svg.markers.arrow())
    assert _count(doc, "marker") == 1
    assert doc.to_string().count('marker-end="url(#marker1)"') == 3


def test_markers_that_differ_stay_separate():
    doc = svg.Document(100, 20)
    doc.line(0, 2, 10, 2, stroke="black", marker_end=svg.markers.arrow())
    doc.line(0, 5, 10, 5, stroke="black", marker_end=svg.markers.arrow(color="red"))
    doc.line(0, 8, 10, 8, stroke="black", marker_end=svg.markers.arrow(8))
    doc.line(0, 9, 10, 9, stroke="black", marker_start=svg.markers.dot())
    assert _count(doc, "marker") == 4


def test_a_marker_with_an_id_given_by_hand_is_kept():
    doc = svg.Document(100, 20)
    doc.line(0, 2, 10, 2, stroke="black", marker_end=svg.markers.arrow(id="a"))
    doc.line(0, 5, 10, 5, stroke="black", marker_end=svg.markers.arrow(id="b"))
    assert _count(doc, "marker") == 2


def test_one_marker_object_used_twice_is_still_one_definition():
    doc = svg.Document(100, 20)
    head = svg.markers.arrow()
    doc.line(0, 2, 10, 2, stroke="black", marker_end=head)
    doc.line(0, 5, 10, 5, stroke="black", marker_end=head)
    assert _count(doc, "marker") == 1


def test_gradients_patterns_and_filters_share_when_equal():
    doc = svg.Document(40, 20)
    for x in (0, 10, 20):
        doc.rect(x, 0, 10, 10, fill=svg.LinearGradient.horizontal("red", "blue"), filter=svg.filters.blur(2))
        doc.rect(x, 10, 10, 10, fill=svg.patterns.hatch(gap=2, stroke_width=0.5))
    assert _count(doc, "linearGradient") == 1
    assert _count(doc, "filter") == 1
    assert _count(doc, "pattern") == 1
    assert doc.to_string().count("url(#") == 9


def test_a_different_gradient_is_not_merged():
    doc = svg.Document(40, 20)
    doc.rect(0, 0, 10, 10, fill=svg.LinearGradient.horizontal("red", "blue"))
    doc.rect(10, 0, 10, 10, fill=svg.LinearGradient.horizontal("red", "green"))
    assert _count(doc, "linearGradient") == 2


def test_a_marker_shared_by_two_documents_is_written_in_both():
    head = svg.markers.arrow()
    for _ in range(2):
        doc = svg.Document(20, 10)
        doc.line(0, 5, 10, 5, stroke="black", marker_end=head)
        assert _count(doc, "marker") == 1
        assert "url(#marker" in doc.to_string()


@pytest.mark.parametrize("name", ["arrow", "open_arrow", "dot", "bar", "diamond", "square"])
def test_a_preset_name_stands_for_the_marker(name):
    by_name = svg.Document(40, 10)
    by_name.line(0, 5, 10, 5, stroke="black", marker_end=name)
    by_call = svg.Document(40, 10)
    by_call.line(0, 5, 10, 5, stroke="black", marker_end=getattr(svg.markers, name)(color="black"))
    assert by_name.to_string() == by_call.to_string()


def test_preset_names_work_for_every_marker_attribute_and_share():
    doc = svg.Document(40, 10)
    doc.line(0, 5, 10, 5, stroke="black", marker_start="dot", marker_mid="dot", marker_end="arrow")
    doc.polyline([(0, 0), (5, 5), (9, 0)], stroke="black", marker="dot")
    assert _count(doc, "marker") == 2


def test_references_and_keywords_are_kept():
    line = svg.line(0, 0, 1, 1, marker_end="url(#a)", marker_start="none")
    assert line.get("marker-end") == "url(#a)"
    assert line.get("marker-start") == "none"


def test_an_unknown_marker_name_suggests_the_closest():
    with pytest.raises(svg.errors.UnknownNameError, match="did you mean 'arrow'"):
        svg.line(0, 0, 1, 1, marker_end="arow")


def test_a_marker_preset_name_takes_the_line_stroke_and_still_shares():
    doc = svg.Document(100, 30)
    for y, color in ((5, "red"), (15, "blue"), (25, "red")):
        doc.line(0, y, 90, y, stroke=color, stroke_width=4, marker_end="arrow")
    doc.to_string()  # the colors are settled when the document is written
    heads = [marker[0] for marker in doc.root.find_all(svg.Marker)]
    assert [head.fill.hex for head in heads] == ["#ff0000", "#0000ff"]
    pixels = doc.rasterize(background="white")
    assert pixels[15, 88][2] > 0.8 > pixels[15, 88][0] and pixels[5, 88][0] > 0.8 > pixels[5, 88][2]


def test_a_marker_preset_keeps_its_theme_colour_without_a_plain_stroke():
    doc = svg.Document(100, 20)
    doc.line(0, 5, 90, 5, marker_end="arrow")
    doc.line(0, 9, 90, 9, stroke="none", marker_end="arrow", stroke_width=2)
    doc.line(0, 2, 10, 2, stroke="red", marker_end=svg.markers.arrow(color="green"))
    assert _count(doc, "marker") == 2
    assert doc.root.find_all(svg.Marker)[0][0].classes == ["role-arrow-head"]


def test_a_marker_preset_name_follows_a_stroke_changed_later():
    doc = svg.Document(100, 40)
    red = doc.line(0, 5, 90, 5, stroke="red", stroke_width=4, marker_start="arrow", marker_end="arrow")
    later = doc.line(0, 20, 90, 20, stroke="red", stroke_width=4, marker_end="arrow")
    glowing = doc.line(0, 35, 90, 35, stroke="teal", stroke_width=4, marker_end="arrow")
    later.stroke = "blue"
    glowing.effect("neon", animate=False)
    doc.to_string()
    fills = [line.get("marker-end").element[0].fill.hex for line in (red, later, glowing)]
    assert fills == ["#ff0000", "#0000ff", "#fbbf24"]
    assert red.get("marker-start").element is red.get("marker-end").element
    assert _count(doc, "marker") == 3
    later.stroke = "red"  # back to red: shares the red head again, the blue one is dropped
    assert _count(doc, "marker") == 2
    pixels = doc.snapshot(0).rasterize(background="white")
    assert pixels[20, 92][0] > 0.8 > pixels[20, 92][2]


def test_a_named_arrow_at_the_start_points_away_from_the_line():
    doc = svg.Document(100, 20)
    doc.line(20, 10, 90, 10, stroke="blue", stroke_width=4, marker_start="arrow")
    pixels = doc.rasterize(background="white")
    assert pixels[10, 16][2] > 0.8 > pixels[10, 16][0]  # the tip reaches past the start, leftwards
