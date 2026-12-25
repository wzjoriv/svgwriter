"""The box of a layout: always there, drawn when styled, a radius per corner and a stroke width per side, and their exports."""

import warnings
import zipfile
from io import BytesIO

import pytest

import svgwriter as svg


def square(size: float = 10) -> svg.Rect:
    return svg.rect(0, 0, size, size)


def reopen(element: svg.Element) -> svg.Element:
    doc = svg.Document(200, 200)
    doc.add(element)
    with warnings.catch_warnings():
        warnings.simplefilter("error", svg.errors.ComponentWarning)
        return svg.Document.from_string(doc.to_string())[0]


class TestCornerRadius:
    def test_four_radii_make_the_box_a_path(self):
        card = svg.VStack(square(30), padding=5, fill="white", corner_radius=(8, 8, 0, 0))
        assert card.box.tag == "path"
        assert card.box.bbox == svg.BBox(0, 0, 40, 40)
        assert "A8 8" in card.box.get("d")

    @pytest.mark.parametrize("radius", [4, (4, 4, 4, 4), [4, 4, 4, 4]])
    def test_equal_radii_keep_the_rect(self, radius):
        card = svg.VStack(square(), fill="white", corner_radius=radius)
        assert card.box.tag == "rect"
        assert card.box.rx == 4

    def test_switching_shape_keeps_edits_and_slot(self):
        card = svg.VStack(square(), padding=2, fill="white", corner_radius=4)
        card.box.stroke_dasharray = "2 1"
        card.corner_radius = (4, 0, 4, 0)
        assert card.box.tag == "path"
        assert card.box.stroke_dasharray == "2 1"
        assert card.children[0] is card.box and len(card) == 1
        card.corner_radius = 3
        assert card.box.tag == "rect" and card.box.rx == 3 and card.box.stroke_dasharray == "2 1"
        assert card.box.bbox == svg.BBox(0, 0, 14, 14)

    def test_radius_follows_the_layout_size(self):
        card = svg.VStack(square(), fill="white", corner_radius=(2, 2, 0, 0))
        card.add(square(30))
        assert card.box.bbox == svg.BBox(0, 0, 30, 40)

    @pytest.mark.parametrize("radius", [(1, 2), (1, 2, 3), "wide"])
    def test_bad_radius_raises(self, radius):
        with pytest.raises(ValueError):
            svg.VStack(square(), fill="white", corner_radius=radius)

    def test_saves_and_reopens(self):
        back = reopen(svg.VStack(square(), fill="white", corner_radius=(6, 6, 0, 0)))
        assert back.corner_radius == (6, 6, 0, 0)
        assert back.box.tag == "path"
        assert len(back) == 1

    def test_callout_takes_one_radius(self):
        with pytest.raises(ValueError, match="callout"):
            svg.Callout("Hi", corner_radius=(4, 4, 0, 0))


class TestSideWidths:
    def test_side_widths_draw_a_border_part(self):
        row = svg.VStack(square(20), fill="white", stroke="navy", stroke_width=(0, 0, 2, 0))
        border = row.parts.border
        assert str(border.fill) == "navy"
        assert row.box.get("stroke") == "none"
        assert border.bbox == svg.BBox(0, 0, 20, 21)

    def test_border_is_never_content(self):
        row = svg.HStack(square(), square(), stroke="black", stroke_width=(1, 2))
        assert len(row) == 2 and list(row) == row.slots
        assert all(child.tag == "rect" for child in row.slots)
        row.slots[0].to_back()
        assert row.children[1] is row.parts.border

    def test_parent_measures_the_border(self):
        tab = svg.VStack(square(), stroke="black", stroke_width=(0, 0, 4, 0))
        after = square()
        svg.VStack(tab, after)
        assert after.bbox.y == 12

    @pytest.mark.parametrize("width", [2, (2, 2), (2, 2, 2, 2)])
    def test_equal_widths_stroke_the_box(self, width):
        card = svg.VStack(square(), stroke="black", stroke_width=width)
        assert card.box.stroke_width == 2
        assert "border" not in list(card.parts)

    def test_border_goes_with_the_stroke(self):
        card = svg.VStack(square(), fill="white", stroke="black", stroke_width=(1, 0))
        card.stroke = None
        assert list(card.parts) == ["box"] and len(card.children) == 2
        card.stroke = "red"
        card.fill = card.stroke = None
        assert not card.has_box and len(card.children) == 1

    def test_clone_clear_and_reopen_keep_the_border(self):
        card = svg.VStack(square(), fill="white", stroke="black", stroke_width=(0, 0, 3, 0), corner_radius=(4, 4, 0, 0))
        card.parts.border.opacity = 0.5
        twin = card.clone()
        assert twin.parts.border is not card.parts.border and twin.parts.border.parent is twin
        card.clear()
        assert len(card) == 0 and list(card.parts) == ["box", "border"]
        back = reopen(twin)
        assert back.stroke_width == (0, 0, 3, 0)
        assert back.parts.border.opacity == 0.5

    def test_bad_width_raises(self):
        with pytest.raises(ValueError):
            svg.VStack(square(), stroke="black", stroke_width=(1, 2, 3))


class TestAlwaysThere:
    def test_an_unstyled_box_covers_the_layout_and_is_not_drawn_or_saved(self):
        card = svg.VStack(square(30), padding=5)
        assert card.box.bbox == svg.BBox(0, 0, 40, 40) and card.box.parent is None
        assert not card.has_box and len(card.children) == 1 and "parts" not in (card.to_params() or {})
        doc = svg.Document(100, 100)
        doc.add(card)
        assert doc.to_string().count("<rect") == 1
        card.add(square())
        assert card.box.bbox == svg.BBox(0, 0, 40, 50) and not card.has_box

    @pytest.mark.parametrize("style", [{"fill": "#eef"}, {"stroke": "navy"}, {"class": "panel"},
                                       {"style": "fill:#eef"}])
    def test_styling_the_box_draws_it_and_saves_it(self, style):
        card = svg.VStack(square(), padding=2)
        box = card.box
        box.set(**{key.replace("-", "_"): value for key, value in style.items()})
        assert card.has_box and card.children[0] is box and len(card) == 1 and box not in card.slots
        back = reopen(card)
        assert isinstance(back, svg.VStack) and back.has_box and back.children[0] is back.box
        assert {key: back.box.attributes.get(key) for key in style} == style
        assert back.box.bbox == svg.BBox(0, 0, 14, 14)

    def test_a_filter_draws_the_box(self):
        card = svg.VStack(square(), padding=2)
        card.box.filter = svg.filters.glow(2)
        assert card.has_box and card.box.get("filter") is not None

    def test_unstyling_takes_it_out_and_keeps_the_rest(self):
        card = svg.VStack(square(), padding=2)
        box = card.box
        box.stroke_dasharray = "4 2"
        assert not card.has_box
        box.stroke = "navy"
        assert card.has_box and len(card.children) == 2
        box.stroke = None
        assert not card.has_box and len(card.children) == 1 and card.box is box
        card.fill = "white"
        assert card.has_box and card.box is box and box.stroke_dasharray == "4 2" and str(box.fill) == "white"
        card.fill = None
        assert not card.has_box and card.box is box and box.get("fill") == "none"

    def test_box_parameters_keep_a_paint_set_on_the_box(self):
        card = svg.VStack(square(), padding=2)
        card.box.fill = "tomato"
        card.corner_radius = 4
        card.stroke_width = 2
        assert card.has_box and str(card.box.fill) == "tomato" and card.box.rx == 4
        card.corner_radius = (4, 4, 0, 0)
        assert card.box.tag == "path" and str(card.box.fill) == "tomato" and card.has_box
        card.fill = "navy"
        assert str(card.box.fill) == "navy"
        card.fill = None
        assert card.box.get("fill") == "none" and not card.has_box

    def test_a_parameter_wins_over_the_paint_it_styles(self):
        card = svg.VStack(square(), padding=2, fill="white", stroke="black")
        card.box.fill = "tomato"
        card.stroke = "red"
        assert str(card.box.fill) == "tomato" and str(card.box.stroke) == "red"
        card.fill = "navy"
        assert str(card.box.fill) == "navy"

    def test_clone_keeps_its_own_undrawn_box(self):
        card = svg.VStack(square(), padding=2)
        card.box.stroke_dasharray = "4 2"
        twin = card.clone()
        assert twin.box is not card.box and twin.box.stroke_dasharray == "4 2" and not twin.has_box
        twin.box.fill = "red"
        assert twin.has_box and not card.has_box and card.box.get("fill") == "none"

    def test_clear_keeps_a_box_styled_by_hand(self):
        card = svg.VStack(square(), padding=2)
        card.box.fill = "red"
        card.clear()
        assert len(card) == 0 and card.has_box and card.children == [card.box]


@pytest.mark.parametrize("fmt", ["svg", "pdf", "png", "pptx"])
def test_every_export_draws_the_new_box_shapes(fmt):
    doc = svg.Document(120, 60)
    doc += svg.HStack(svg.VStack(square(20), padding=6, fill="#eef", stroke="navy", stroke_width=(1, 1, 0, 1),
                                 corner_radius=(8, 8, 0, 0)),
                      svg.VStack(square(20), padding=6, fill="#efe", stroke="green", stroke_width=(0, 0, 3, 0)),
                      gap=8, padding=8)
    data = doc.export(fmt)
    assert data
    if fmt == "pptx":
        slide = zipfile.ZipFile(BytesIO(data)).read("ppt/slides/slide1.xml").decode()
        assert slide.count("<a:custGeom") >= 3
    if fmt == "svg":
        assert data.count("<path") == 3
