"""What layouts hold: foreign objects converted like ``doc.add``, nested ``<svg>`` viewports and documents."""

import numpy as np
import pytest

import vecscript as vs


class Drawing:
    def _repr_svg_(self):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="8"><rect width="12" height="8"/></svg>'


def test_stack_converts_what_document_add_accepts():
    pixels = np.zeros((10, 20, 3))
    row = vs.HStack(Drawing(), pixels, gap=5)
    first, second = row
    assert (first.tag, second.tag) == ("g", "image")
    assert first.bbox == vs.BBox(0, 0, 12, 8)
    assert second.bbox.x == 17


@pytest.mark.parametrize("layout", [vs.VStack, vs.HStack, vs.Overlay, lambda *c: vs.Grid(*c, columns=2)])
def test_every_layout_converts_on_append_and_insert(layout):
    frame = layout(vs.rect(0, 0, 4, 4))
    added = frame.add(Drawing())
    inserted = frame.insert(0, np.ones((2, 2, 3)))
    assert added.tag == "g" and inserted.tag == "image"
    assert frame.slots[0] is inserted and frame.slots[-1] is added


def test_plain_group_converts_too():
    group = vs.group(Drawing())
    assert group[0].tag == "g" and group[0][0].tag == "svg"


def test_unreadable_object_still_raises():
    with pytest.raises(TypeError, match=r"cannot draw object objects: add\(\) takes elements"):
        vs.HStack(object())


def test_matplotlib_figure_in_a_stack():
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("agg")
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(figsize=(1, 1))
    axes.plot([0, 1])
    column = vs.VStack(figure, vs.rect(0, 0, 10, 10), gap=4)
    plt.close(figure)
    height = column[0].bbox.height
    assert height > 0
    assert column[1].bbox.y == pytest.approx(height + 4)


def test_graph_in_a_stack():
    networkx = pytest.importorskip("networkx")
    row = vs.HStack(vs.rect(0, 0, 10, 10), networkx.path_graph(3), gap=2)
    assert row[1].visual_bbox.x == pytest.approx(12)


def test_documents_nest_at_their_page_size():
    sized = vs.Document(30, 20)
    sized += vs.circle(10, 10, 5)
    automatic = vs.Document()
    automatic += vs.rect(5, 5, 40, 10)
    viewed = vs.Document(view_box=(0, 0, 50, 25))
    row = vs.HStack(sized, automatic, viewed, gap=5)
    assert [child.bbox for child in row] == [vs.BBox(0, 0, 30, 20), vs.BBox(35, 0, 40, 10),
                                             vs.BBox(80, 0, 50, 25)]
    assert automatic.auto_size  # the original is untouched


def test_nested_svg_is_placed_by_x_and_y():
    first = vs.Svg(vs.circle(5, 5, 5), width=10, height=10)
    second = vs.Svg(vs.circle(5, 5, 5), width=20, height=10)
    column = vs.VStack(first, second, gap=3, align="center")
    assert second.bbox == vs.BBox(0, 13, 20, 10)
    assert first.bbox == vs.BBox(5, 0, 10, 10)
    assert 'x="5"' in str(first) and "transform" not in str(column)
    assert column.bbox == vs.BBox(0, 0, 20, 23)


def test_box_shorthands_draw_a_rounded_card():
    card = vs.VStack(vs.rect(0, 0, 40, 10), padding=6, fill="white", stroke="#ddd", stroke_width=2, corner_radius=8)
    box = card.box
    assert box.tag == "rect" and box.rx == 8
    assert str(box.fill) == "white" and box.stroke_width == 2
    assert box.bbox == vs.BBox(0, 0, 52, 22)
    assert card.get("fill") is None


def test_radius_rounds_a_role_background_and_setters_rebuild():
    card = vs.HStack(vs.rect(0, 0, 10, 10), fill="surface", corner_radius=5)
    assert card.box.rx == 5
    card.corner_radius = None
    assert card.box.get("rx") is None
    card.stroke = "black"
    assert str(card.box.stroke) == "black"


def test_box_edits_survive_box_parameters_and_arranging():
    card = vs.VStack(vs.rect(0, 0, 4, 4), fill="#eee", padding=2)
    box = card.box
    box.stroke_dasharray = "4 2"
    card.corner_radius = 3
    card.stroke = "black"
    card.add(vs.rect(0, 0, 4, 4))
    assert card.box is box and box.stroke_dasharray == "4 2" and box.rx == 3 and box.bbox.height == 12
    assert box not in card.slots and card.children[0] is box
    card.fill = card.stroke = None
    assert not card.has_box and card.box is box and box.stroke_dasharray == "4 2" and len(card.children) == 2


def test_shadow_is_an_elevation_role_and_fill_roles_combine():
    card = vs.Overlay(vs.rect(0, 0, 10, 6), padding=6, fill="surface", shadow="card")
    assert card.box.classes == ["role-card", "role-surface"] and card.box.get("fill") is None
    assert card.to_params()["shadow"] == "card"
    with pytest.raises(ValueError, match="choose one of card, raised, overlay"):
        card.shadow = "rased"
    assert vs.VStack(vs.rect(0, 0, 4, 4), shadow="overlay").box.classes == ["role-overlay"]
    keyed = vs.HStack(vs.rect(0, 0, 4, 4), fill="#123456", id="row")
    assert keyed.get("id") == "row" and keyed.box.get("id") is None


def test_text_block_paints_its_box_and_text_apart():
    block = vs.TextBlock("Hello", width=80, fill="#eee", corner_radius=4, text_fill="#333", text_stroke="white")
    assert str(block.box.fill) == "#eeeeee" and block.box.rx == 4
    assert "#333" in str(block.text_fill) and str(block.text_stroke) == "white"
    params = block.to_params()
    assert params["fill"] == "#eee" and params["text_fill"] == "#333"
    doc = vs.Document()
    doc += block
    reopened = next(e for e in vs.Document.from_string(str(doc)).root.iter() if isinstance(e, vs.TextBlock))
    assert "#333" in str(reopened.text_fill) and reopened.corner_radius == 4
    block.text_fill = None
    assert block.text_fill is None


def test_shorthands_round_trip_as_parameters():
    card = vs.VStack(vs.rect(0, 0, 4, 4), fill="white", corner_radius=4, gap=2)
    params = card.to_params()
    assert params["fill"] == "white" and params["corner_radius"] == 4 and "background" not in params
    doc = vs.Document()
    doc += card
    reopened = vs.Document.from_string(str(doc))
    stack = next(element for element in reopened.root.iter() if isinstance(element, vs.VStack))
    assert stack.corner_radius == 4 and stack.box.rx == 4


@pytest.mark.parametrize(("mode", "expected"), [("contain", vs.BBox(0, 25, 100, 50)),
                                                 ("cover", vs.BBox(-50, 0, 200, 100)),
                                                 ("fill", vs.BBox(0, 0, 100, 100))])
def test_fit_modes(mode, expected):
    assert vs.rect(0, 0, 40, 20).fit(vs.BBox(0, 0, 100, 100), mode=mode).bbox == expected


def test_fit_into_an_element_at_a_corner_and_groups():
    frame = vs.rect(10, 10, 50, 50)
    group = vs.group(vs.circle(0, 0, 5), vs.circle(20, 0, 5)).rotate(10)
    group.fit(frame, at="top_left")
    box = group.bbox
    assert (round(box.x, 6), round(box.y, 6), round(box.width, 6)) == (10, 10, 50)


def test_fit_size_pair_keeps_the_corner_and_images_fit():
    image = vs.Image(np.zeros((4, 8, 3)), x=3, y=4).fit((16, 16))
    assert image.bbox == vs.BBox(3, 8, 16, 8)


def test_fit_rejects_bad_input():
    with pytest.raises(ValueError, match="mode"):
        vs.rect(0, 0, 1, 1).fit((2, 2), mode="stretch")
    with pytest.raises(TypeError):
        vs.group().fit((2, 2))


def test_nested_document_fits_by_its_viewport():
    page = vs.Document(40, 20)
    page += vs.rect(0, 0, 40, 20)
    holder = vs.group(page)
    holder.fit(vs.BBox(0, 0, 10, 10))
    assert holder.bbox == vs.BBox(0, 2.5, 10, 5)
    view = holder[0].fit(vs.BBox(0, 0, 80, 80))
    assert view.bbox == vs.BBox(0, 20, 80, 40) and 'viewBox="0 0 40 20"' in str(view)


def test_document_picture_is_page_sized():
    doc = vs.Document(40, 20)
    doc += vs.circle(10, 10, 8)
    picture = doc.to_image(scale=2)
    assert picture.bbox == vs.BBox(0, 0, 40, 20)
    assert picture.pixels.color.shape[:2] == (40, 80)
    assert vs.HStack(picture, doc.to_image())[1].bbox.x == 40
