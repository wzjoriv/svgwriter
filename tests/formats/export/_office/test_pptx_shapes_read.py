import pytest

import svgwriter as svg

pptx = pytest.importorskip("pptx")
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402


def _deck(tmp_path, build):
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    build(slide)
    path = tmp_path / "deck.pptx"
    deck.save(path)
    return path


def test_common_presets_are_drawn(tmp_path):
    def build(slide):
        for index, kind in enumerate((MSO_SHAPE.RIGHT_ARROW, MSO_SHAPE.ISOSCELES_TRIANGLE, MSO_SHAPE.DIAMOND,
                                      MSO_SHAPE.HEXAGON, MSO_SHAPE.STAR_5_POINT, MSO_SHAPE.CHEVRON)):
            slide.shapes.add_shape(kind, Inches(0.2 + index * 1.5), Inches(1), Inches(1.2), Inches(1))

    doc = svg.Document.open(_deck(tmp_path, build))
    assert len([e for e in doc.root.iter() if e.tag == "path"]) == 6


def test_unknown_presets_warn_and_keep_their_box(tmp_path):
    def build(slide):
        slide.shapes.add_shape(MSO_SHAPE.HEART, Inches(1), Inches(1), Inches(2), Inches(1))

    with pytest.warns(UserWarning, match="'heart' is not supported yet"):
        doc = svg.Document.open(_deck(tmp_path, build))
    assert any(e.tag == "path" for e in doc.root.iter())


def test_shape_text_follows_its_alignment_and_anchor(tmp_path):
    def build(slide):
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1), Inches(1), Inches(4), Inches(2))
        box.text_frame.text = "Centred"
        box.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        box.text_frame.paragraphs[0].runs[0].font.size = Pt(20)
        box.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE

    doc = svg.Document.open(_deck(tmp_path, build))
    block = next(e for e in doc.root.iter() if isinstance(e, svg.TextBlock))
    box = next(e for e in block.iter() if e.tag == "text").bbox
    centre_x, centre_y = (1 + 2) * 96, (1 + 1) * 96
    middle = block.matrix.map(box.x + box.width / 2, box.y + box.height / 2)
    assert abs(middle.x - centre_x) < 2 and abs(middle.y - centre_y) < 6


def test_theme_colours_follow_their_brightness(tmp_path):
    from pptx.enum.dml import MSO_THEME_COLOR

    def build(slide):
        for index, brightness in enumerate((0.0, 0.6, -0.5)):
            shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1 + index * 2), Inches(1), Inches(1), Inches(1))
            shape.fill.solid()
            shape.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_1
            shape.fill.fore_color.brightness = brightness

    doc = svg.Document.open(_deck(tmp_path, build))
    fills = [svg.Color.from_string(str(e.get("fill"))) for e in doc.root.iter() if e.tag == "path"]
    lightness = [max(c.r, c.g, c.b) + min(c.r, c.g, c.b) for c in fills]
    assert len(fills) == 3 and lightness[1] > lightness[0] > lightness[2]


def test_adjust_handles_change_the_outline(tmp_path):
    def build(slide):
        slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(1), Inches(1), Inches(3), Inches(1))
        thin = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(1), Inches(3), Inches(3), Inches(1))
        thin.adjustments[0] = 0.2
        thin.adjustments[1] = 1.0
        round_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(5), Inches(1), Inches(2), Inches(2))
        round_box.adjustments[0] = 0.5

    doc = svg.Document.open(_deck(tmp_path, build))
    plain, thin, round_box = [e for e in doc.root.iter() if e.tag == "path"]
    assert str(plain.get("d")) != str(thin.get("d"))
    assert round_box.bbox.width == pytest.approx(2 * 96, abs=1)
    assert len(str(round_box.get("d"))) > len("M0 0 L1 0 L1 1 L0 1 Z")


_BOX = (1, 1, 4, 3)  # inches: left, top, width, height
_L, _T, _W, _H = 96.0, 96.0, 384.0, 288.0  # the same box in user units


def _at(u, v):
    """The point at fraction (*u*, *v*) of the shape's box."""
    return (_L + _W * u, _T + _H * v)


_FULL = (0, 0, 1, 1)
_LOWER = (0, 0, 1, 0.9872)
_POINT_PRESETS = {
    # preset: (shape, bounds as fractions of the box, a vertex that must be on the outline)
    "FLOWCHART_PROCESS": (MSO_SHAPE.FLOWCHART_PROCESS, _FULL, _at(1, 1)),
    "FLOWCHART_ALTERNATE_PROCESS": (MSO_SHAPE.FLOWCHART_ALTERNATE_PROCESS, _FULL, (_L, _T + _H / 6)),
    "FLOWCHART_DECISION": (MSO_SHAPE.FLOWCHART_DECISION, _FULL, _at(0.5, 0)),
    "FLOWCHART_TERMINATOR": (MSO_SHAPE.FLOWCHART_TERMINATOR, _FULL, _at(3475 / 21600, 0)),
    "FLOWCHART_DOCUMENT": (MSO_SHAPE.FLOWCHART_DOCUMENT, _LOWER, _at(1, 17322 / 21600)),
    "FLOWCHART_MULTIDOCUMENT": (MSO_SHAPE.FLOWCHART_MULTIDOCUMENT, _LOWER, _at(1, 0)),
    "FLOWCHART_DATA": (MSO_SHAPE.FLOWCHART_DATA, _FULL, _at(0.2, 0)),
    "FLOWCHART_PREDEFINED_PROCESS": (MSO_SHAPE.FLOWCHART_PREDEFINED_PROCESS, _FULL, _at(0.125, 1)),
    "FLOWCHART_MANUAL_INPUT": (MSO_SHAPE.FLOWCHART_MANUAL_INPUT, _FULL, _at(0, 0.2)),
    "FLOWCHART_PREPARATION": (MSO_SHAPE.FLOWCHART_PREPARATION, _FULL, _at(0.2, 0)),
    "FLOWCHART_CONNECTOR": (MSO_SHAPE.FLOWCHART_CONNECTOR, _FULL, _at(0, 0.5)),
    "FLOWCHART_OFFPAGE_CONNECTOR": (MSO_SHAPE.FLOWCHART_OFFPAGE_CONNECTOR, _FULL, _at(0.5, 1)),
    "FLOWCHART_DELAY": (MSO_SHAPE.FLOWCHART_DELAY, _FULL, _at(0, 1)),
    "FLOWCHART_DISPLAY": (MSO_SHAPE.FLOWCHART_DISPLAY, _FULL, _at(0, 0.5)),
    "FLOWCHART_MERGE": (MSO_SHAPE.FLOWCHART_MERGE, _FULL, _at(0.5, 1)),
    "FLOWCHART_EXTRACT": (MSO_SHAPE.FLOWCHART_EXTRACT, _FULL, _at(0.5, 0)),
    "FLOWCHART_SORT": (MSO_SHAPE.FLOWCHART_SORT, _FULL, _at(1, 0.5)),
    "FLOWCHART_COLLATE": (MSO_SHAPE.FLOWCHART_COLLATE, _FULL, _at(1, 1)),
    "FLOWCHART_OR": (MSO_SHAPE.FLOWCHART_OR, _FULL, _at(0.5, 0)),
    "FLOWCHART_SUMMING_JUNCTION": (MSO_SHAPE.FLOWCHART_SUMMING_JUNCTION, _FULL, _at(0, 0.5)),
    "FLOWCHART_MAGNETIC_DISK": (MSO_SHAPE.FLOWCHART_MAGNETIC_DISK, _FULL, _at(1, 5 / 6)),
    "FLOWCHART_CARD": (MSO_SHAPE.FLOWCHART_CARD, _FULL, _at(0, 0.2)),
    "FLOWCHART_PUNCHED_TAPE": (MSO_SHAPE.FLOWCHART_PUNCHED_TAPE, _FULL, _at(1, 0.9)),
    "CLOUD": (MSO_SHAPE.CLOUD, _FULL, None),
}


def _paths(tmp_path, shapes):
    def build(slide):
        for kind in shapes:
            slide.shapes.add_shape(kind, *(Inches(v) for v in _BOX))

    doc = svg.Document.open(_deck(tmp_path, build))
    return [e for e in doc.root.iter() if e.tag == "path"]


@pytest.mark.parametrize("name", sorted(_POINT_PRESETS))
def test_curved_and_flowchart_presets_read_as_paths(tmp_path, name):
    kind, (left, top, right, bottom), vertex = _POINT_PRESETS[name]
    pages = _paths(tmp_path, [kind])
    boxes = [page.bbox for page in pages]
    box = (min(b.left for b in boxes), min(b.top for b in boxes), max(b.right for b in boxes), max(b.bottom for b in boxes))
    expected = (*_at(left, top), *_at(right, bottom))
    assert box == pytest.approx(expected, abs=2.5 if name == "CLOUD" else 0.5)
    if vertex is not None:
        assert any(abs(x - vertex[0]) < 0.5 and abs(y - vertex[1]) < 0.5
                   for page in pages for x, y in _vertices(page)), f"{vertex} is not on the outline"


def _vertices(path):
    """The end points of every command of *path* (absolute commands), with the control points of curves left out."""
    x = y = 0.0
    points = []
    for command in path.d:
        x = getattr(command, "x", x)
        y = getattr(command, "y", y)
        if hasattr(command, "x") or hasattr(command, "y"):
            points.append((x, y))
    return points


@pytest.mark.parametrize(("kind", "bounds"), [
    (MSO_SHAPE.RECTANGULAR_CALLOUT, (96, 96, 480, 96 + 288 * 1.125)),
    (MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT, (96, 96, 480, 96 + 288 * 1.125)),
    (MSO_SHAPE.OVAL_CALLOUT, (96, 96, 480, 96 + 288 * 1.125)),
])
def test_callouts_reach_their_tip(tmp_path, kind, bounds):
    path, = _paths(tmp_path, [kind])
    box = path.bbox
    assert (box.left, box.top, box.right, box.bottom) == pytest.approx(bounds, abs=0.5)
    tip = _at(0.5 - 0.20833, 1.125)
    assert any(abs(x - tip[0]) < 0.5 and abs(y - tip[1]) < 0.5 for x, y in _vertices(path))


def test_callout_tips_follow_their_adjust_handles(tmp_path):
    def build(slide):
        for index, (x, y) in enumerate(((0.8, -0.5), (-0.9, 0.0), (0.0, 0.9))):
            shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGULAR_CALLOUT, Inches(2), Inches(2 + index * 3), Inches(2), Inches(1))
            shape.adjustments[0], shape.adjustments[1] = x, y

    doc = svg.Document.open(_deck(tmp_path, build))
    paths = [e for e in doc.root.iter() if e.tag == "path"]
    right, left, below = (path.bbox for path in paths)
    assert right.right == pytest.approx(192 + 192 * 1.3, abs=0.01)
    assert left.left == pytest.approx(192 - 192 * 0.4, abs=0.01)
    assert below.bottom == pytest.approx(8 * 96 + 96 * 1.4, abs=0.01)


def test_cloud_callout_adds_bubbles_towards_the_tip(tmp_path):
    cloud, callout = _paths(tmp_path, [MSO_SHAPE.CLOUD, MSO_SHAPE.CLOUD_CALLOUT])
    assert callout.bbox.bottom > cloud.bbox.bottom + 10 and callout.bbox.left == pytest.approx(cloud.bbox.left)


def test_all_new_presets_in_one_deck_round_trip(tmp_path):
    kinds = [kind for kind, _, _ in _POINT_PRESETS.values()] + [
        MSO_SHAPE.RECTANGULAR_CALLOUT, MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT, MSO_SHAPE.OVAL_CALLOUT,
        MSO_SHAPE.CLOUD_CALLOUT]
    paths = _paths(tmp_path, kinds)
    assert len(paths) == len(kinds) + 2  # the multiple documents are three pages
    assert all(len(path.d) > 3 for path in paths)
    assert svg.Document.open(_deck(tmp_path, lambda slide: [
        slide.shapes.add_shape(kind, Inches(1), Inches(1), Inches(2), Inches(1)) for kind in kinds])).export("svg")


def test_multiple_documents_are_pages_drawn_back_to_front(tmp_path):
    back, middle, front = _paths(tmp_path, [MSO_SHAPE.FLOWCHART_MULTIDOCUMENT])
    assert back.bbox.top < middle.bbox.top < front.bbox.top
    assert back.bbox.right > middle.bbox.right > front.bbox.right
    assert front.get("fill") == back.get("fill") and front.get("stroke") == back.get("stroke")
