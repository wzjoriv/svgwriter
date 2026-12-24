from __future__ import annotations

import gzip
import re
import warnings

import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning
from svgwriter.formats.io import Writer

PX_PER_MM = 96 / 25.4
FORBIDDEN = ("<text", "<style", "Gradient", "<pattern", "<clipPath", "<mask", "<filter", "<use", "stroke=",
             "svgwriter:", "inkscape:", "class=")


def sheet(*, metric: bool = True) -> svg.Document:
    """Two round stickers with a caption each, their cut lines on a cut layer, and a title on no sticker."""
    doc = svg.Document(100 * svg.mm, 60 * svg.mm) if metric else svg.Document(300, 200)
    scale = 1 if metric else PX_PER_MM / 2
    with doc.layer("Art"):
        doc.text("Title", x=5 * scale, y=8 * scale, font_size=5 * scale)
        for x in (30, 70):
            doc.circle(x * scale, 32 * scale, 18 * scale, fill="white")
            doc.circle(x * scale, 30 * scale, 12 * scale, fill="tomato", stroke="navy", stroke_width=1 * scale)
            doc.text("Hi", x=(x - 4) * scale, y=46 * scale, font_size=5 * scale, fill="navy")
    with doc.layer("Cut", operation="cut"):
        for x in (30, 70):
            doc.circle(x * scale, 32 * scale, 18 * scale, fill="none", stroke="magenta", stroke_width=0.25)
    return doc


def quiet(document: svg.Document, **options) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        return document.to_string(**options)


def reopened(text: str) -> svg.Document:
    return svg.Document.from_string(text)


def kids(element: svg.Element) -> list[svg.Element]:
    """The element children of *element*, in order."""
    return [child for child in element if isinstance(child, svg.Element)]


def view_box(root: svg.Svg) -> tuple[float, float]:
    box = root.view_box
    assert box is not None
    return box.width, box.height


def test_a_layer_keeps_its_operation_through_saving_and_reopening():
    doc = svg.Document(10, 10)
    doc.layer("Cut", operation="cut").rect(0, 0, 5, 5)
    doc.add(svg.Layer(label="Pen", operation="draw"))
    back = reopened(doc.to_string())
    assert (back.layers["Cut"].operation, back.layers["Pen"].operation) == ("cut", "draw")
    assert back.to_string() == doc.to_string()


def test_a_plain_file_leaves_the_operation_out():
    doc = svg.Document(10, 10)
    doc.layer("Cut", operation="cut")
    assert "operation" not in doc.to_string(plain=True)


def test_an_operation_can_be_cleared_and_must_be_a_known_one():
    layer = svg.Layer(operation="cut")
    layer.operation = None
    assert layer.operation is None and not any("operation" in key for key in layer.attributes)
    with pytest.raises(ValueError, match="operation must be one of 'cut', 'draw'"):
        svg.Layer(operation="score")  # type: ignore[arg-type]


def test_a_print_then_cut_file_is_sized_in_millimeters_for_a_metric_document():
    root = reopened(quiet(sheet(), cutter="print-then-cut")).root
    assert (str(root.get("width")), str(root.get("height"))) == ("100mm", "60mm")
    assert view_box(root) == pytest.approx((100, 60))


def test_a_print_then_cut_file_is_sized_in_inches_for_a_pixel_document():
    root = reopened(quiet(sheet(metric=False), cutter="print-then-cut")).root
    assert (str(root.get("width")), str(root.get("height"))) == ("3.125in", "2.0833in")
    assert view_box(root) == (300, 200)


def test_each_piece_is_a_group_whose_first_path_is_its_white_cut_line():
    text = quiet(sheet(), cutter="print-then-cut")
    root = reopened(text).root
    groups = kids(root)
    assert [group.get("id") for group in groups] == ["piece-1", "piece-2"]
    for number, group in enumerate(groups, 1):
        cut = kids(group)[0]
        assert (cut.get("id"), str(cut.get("fill")), cut.get("fill-rule")) == (f"cut-{number}", "#ffffff", "evenodd")
        assert cut.bbox.width == pytest.approx(36, abs=0.01)
        for art in kids(group)[1:]:
            assert art.tag == "path"
            assert art.bbox.x >= cut.bbox.x - 1e-6 and art.bbox.right <= cut.bbox.right + 1e-6


def test_print_then_cut_art_is_plain_filled_paths():
    text = quiet(sheet(), cutter="print-then-cut")
    assert not [word for word in FORBIDDEN if word in text]
    assert set(re.findall(r"<(\w+)", text)) == {"svg", "g", "path"}
    fills = re.findall(r'fill="(#[0-9a-f]{6})"', text)
    assert {"#ff6347", "#000080", "#ffffff"} <= set(fills)


def test_strokes_become_outlines_of_the_same_width():
    doc = svg.Document(40 * svg.mm, 20 * svg.mm)
    doc.rect(5, 5, 30, 10, fill="none", stroke="navy", stroke_width=2)
    doc.layer("Cut", operation="cut").rect(2, 2, 36, 16)
    group = kids(reopened(doc.to_string(cutter="print-then-cut")).root)[0]
    ring = kids(group)[1]
    assert str(ring.get("fill")) == "#000080"
    assert (ring.bbox.width, ring.bbox.height) == pytest.approx((32, 12))


def test_art_on_no_piece_is_left_out_with_a_warning():
    with pytest.warns(ExportLossWarning, match="1 art element on no cut piece left out"):
        text = sheet().to_string(cutter="print-then-cut")
    assert len(re.findall("<path", text)) == 2 * (1 + 1 + 2 + 1)


def test_art_past_its_cut_line_is_trimmed_to_it():
    doc = svg.Document(40 * svg.mm, 40 * svg.mm)
    doc.rect(0, 0, 30, 30, fill="gold")
    doc.layer("Cut", operation="cut").circle(20, 20, 10)
    with pytest.warns(ExportLossWarning, match="1 art element trimmed to its cut line"):
        group = kids(reopened(doc.to_string(cutter="print-then-cut")).root)[0]
    art = kids(group)[1].bbox
    assert (art.x, art.y, art.right, art.bottom) == pytest.approx((10, 10, 30, 30), abs=0.01)


def test_a_cut_line_inside_another_is_a_hole_of_the_same_piece():
    doc = svg.Document(60 * svg.mm, 30 * svg.mm)
    with doc.layer("Cut", operation="cut"):
        doc.circle(15, 15, 10)
        doc.circle(15, 15, 3)
        doc.circle(45, 15, 10)
    root = reopened(doc.to_string(cutter="print-then-cut")).root
    first, second = kids(root)
    assert str(kids(first)[0].get("d")).count("M") == 2 and str(kids(second)[0].get("d")).count("M") == 1


def test_a_gradient_prints_as_its_average_color_with_a_warning():
    doc = svg.Document(20 * svg.mm, 20 * svg.mm)
    doc.rect(2, 2, 16, 16, fill=svg.gradients.sunset())
    doc.layer("Cut", operation="cut").rect(1, 1, 18, 18)
    with pytest.warns(ExportLossWarning, match="1 gradient printed as its average color"):
        text = doc.to_string(cutter="print-then-cut")
    assert "Gradient" not in text and "url(" not in text


def test_a_filter_is_drawn_as_a_picture_or_dropped():
    doc = svg.Document(30 * svg.mm, 30 * svg.mm)
    doc.rect(5, 5, 20, 20, fill="teal", filter=svg.filters.drop_shadow())
    doc.layer("Cut", operation="cut").rect(1, 1, 28, 28)
    with pytest.warns(ExportLossWarning, match="1 picture in the print art"):
        text = doc.to_string(cutter="print-then-cut")
    assert text.count("<image") == 1 and "<filter" not in text
    with pytest.warns(ExportLossWarning, match="filter dropped"):
        dropped = doc.to_string(cutter="print-then-cut", fallback="drop")
    assert "<image" not in dropped and "<filter" not in dropped


def test_the_picture_resolution_follows_dpi():
    doc = svg.Document(1 * svg.inch, 1 * svg.inch)
    doc.rect(0, 0, 96, 96, fill="teal", filter=svg.filters.blur(1))
    doc.layer("Cut", operation="cut").rect(0, 0, 96, 96)
    for dpi in (100, 200):
        image = next(e for e in reopened(quiet(doc, cutter="print-then-cut", dpi=dpi)).root.iter() if e.tag == "image")
        assert float(str(image.get("width"))) >= dpi


def test_a_piece_larger_than_cricut_prints_is_reported():
    doc = svg.Document(11 * 96, 8.5 * 96)
    with doc.layer("Cut", operation="cut"):
        doc.rect(10, 10, 9.5 * 96, 6 * 96)
        doc.rect(10, 6.5 * 96, 2 * 96, 1.5 * 96)
    with pytest.warns(ExportLossWarning, match=r"1 piece larger than Cricut prints then cuts \(9.25 x 6.75 in\): piece-1"):
        doc.to_string(cutter="print-then-cut")


def test_animation_and_links_are_reported():
    doc = sheet()
    doc.layers["Art"][1].animate.fade_in(duration=1)
    doc.layers["Art"][2].link("https://example.org")
    with pytest.warns(ExportLossWarning) as caught:
        doc.to_string(cutter="print-then-cut")
    message = str(caught[0].message)
    assert "1 animation dropped" in message and "1 link dropped" in message


def test_print_then_cut_needs_a_cut_layer():
    doc = svg.Document(20, 20)
    doc.circle(10, 10, 5)
    with pytest.raises(ValueError, match="needs its cut lines on a cut layer"):
        doc.to_string(cutter="print-then-cut")


def test_cut_only_keeps_the_cut_lines_filled_black():
    with pytest.warns(ExportLossWarning, match="art elements left out"):
        text = sheet().to_string(cutter="cut-only")
    root = reopened(text).root
    paths = [child for child in root if not isinstance(child, str)]
    assert [(p.get("id"), str(p.get("fill")), p.get("fill-rule")) for p in paths] == [
        ("cut-1", "#000000", "evenodd"), ("cut-2", "#000000", "evenodd")]


def test_cut_only_strokes_open_cut_lines_and_groups_draw_lines():
    doc = svg.Document(40 * svg.mm, 20 * svg.mm)
    doc.layer("Cut", operation="cut").line(2, 10, 38, 10)
    doc.layer("Pen", operation="draw").circle(20, 10, 5, fill="none", stroke="red")
    root = reopened(doc.to_string(cutter="cut-only")).root
    cut, draw = kids(root)
    assert (cut.get("id"), str(cut.get("fill")), str(cut.get("stroke")), cut.get("stroke-width")) == (
        "cut-1", "none", "#000000", "0.25")
    assert draw.get("id") == "draw" and str(kids(draw)[0].get("stroke")) == "#000000"


def test_cut_only_without_cut_layers_cuts_every_shape():
    doc = svg.Document(40, 20)
    doc.rect(2, 2, 10, 10, fill="gold")
    doc.circle(30, 10, 5, fill="none", stroke="black")
    text = doc.to_string(cutter="cut-only")
    assert re.findall(r'id="(cut-\d)"', text) == ["cut-1", "cut-2"]


def test_saving_writes_the_cutter_file_as_svg_and_svgz(tmp_path):
    doc = sheet()
    expected = quiet(doc, cutter="print-then-cut")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        doc.save(tmp_path / "pack.svg", cutter="print-then-cut")
        doc.save(tmp_path / "pack.svgz", cutter="print_then_cut")
    assert (tmp_path / "pack.svg").read_text(encoding="utf-8") == expected
    assert gzip.decompress((tmp_path / "pack.svgz").read_bytes()).decode("utf-8") == expected


def test_ready_options_carry_the_cutter_and_writing_options():
    options = svg.io.SerializeOptions(cutter="cut-only", pretty=False, xml_declaration=False)
    text = quiet(sheet(), options=options)
    assert text.startswith("<svg") and "\n" not in text and 'id="cut-1"' in text


def test_bad_cutter_options_raise():
    with pytest.raises(ValueError, match="cutter must be one of 'print-then-cut', 'cut-only'"):
        svg.io.SerializeOptions(cutter="laser")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="fallback must be 'image' or 'drop'"):
        svg.io.SerializeOptions(fallback="blur")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="dpi must be positive"):
        svg.io.SerializeOptions(dpi=0)


def test_only_a_document_writes_a_cutter_file():
    with pytest.raises(ValueError, match="rebuilds a whole document"):
        Writer(cutter="cut-only").to_string(svg.Circle(5, 5, 2))


def test_the_drawing_is_unchanged_by_writing_a_cutter_file():
    doc = sheet()
    before = doc.to_string()
    quiet(doc, cutter="cut-only")
    quiet(doc, cutter="print-then-cut")
    assert doc.to_string() == before


def test_a_sublayer_of_a_cut_layer_is_cut_too():
    doc = svg.Document(30 * svg.mm, 30 * svg.mm)
    doc.rect(5, 5, 20, 20, fill="gold")
    doc.add(svg.Layer(svg.Layer(svg.Rect(2, 2, 26, 26), label="Inner"), label="Cut", operation="cut"))
    group = kids(reopened(doc.to_string(cutter="print-then-cut")).root)[0]
    assert kids(group)[0].bbox.width == pytest.approx(26) and str(kids(group)[1].get("fill")) == "#ffd700"
