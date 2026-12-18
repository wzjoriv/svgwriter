"""PowerPoint text boxes read as wrapping text blocks and written back as native text boxes."""

import io

import pytest

import svgwriter as svg

pptx = pytest.importorskip("pptx")
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN  # noqa: E402
from pptx.oxml import parse_xml  # noqa: E402
from pptx.util import Emu, Inches, Pt  # noqa: E402

from svgwriter.formats.export._office._constants import A_NS, THEME_RELATIONSHIP  # noqa: E402
from svgwriter.formats.export._office._pptx_paragraphs import plain_paragraphs  # noqa: E402
from svgwriter.formats.export._office._pptx_text import PptxText  # noqa: E402
from svgwriter.formats.export._office._pptx_textbox import ascent_share  # noqa: E402

LONG = "A long paragraph that should wrap inside its box rather than run off the edge of the slide."


def _deck(build):
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    build(slide)
    buffer = io.BytesIO()
    deck.save(buffer)
    return buffer.getvalue()


def _box(slide, text=LONG, *, width=3.0, height=2.0, auto=MSO_AUTO_SIZE.NONE, wrap=True, size=18):
    shape = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(width), Inches(height))
    frame = shape.text_frame
    frame.word_wrap = wrap
    frame.auto_size = auto
    frame.text = text
    for paragraph in frame.paragraphs:
        for run in paragraph.runs:
            run.font.size = Pt(size)
    return shape


def _blocks(data):
    doc = svg.formats.reader("pptx").read(data)
    return doc, [element for element in doc.root.iter() if isinstance(element, PptxText)]


def _ascent(block, size=24):
    """Where PowerPoint puts the first baseline of *block* below the top inset."""
    run = block.paragraphs[0].runs[0]
    return size * 1.2 * ascent_share(run.family, bold=run.bold, italic=run.italic)


def _spans(block):
    return [element for element in block.iter() if element.tag == "tspan"]


def _body(data):
    deck = pptx.Presentation(io.BytesIO(data))
    return [shape.text_frame._txBody for shape in deck.slides[0].shapes
            if shape.has_text_frame and shape.text_frame.text.strip()]


def test_a_long_paragraph_wraps_inside_the_box():
    _, (block,) = _blocks(_deck(lambda slide: _box(slide)))
    assert len(block.lines) > 2
    assert " ".join(block.lines) == LONG
    assert block.bbox == svg.BBox(96, 96, 288, 192)
    text = next(element for element in block.iter() if element.tag == "text")
    assert text.bbox.x + text.bbox.width <= 288 - 9.6 + 0.5


@pytest.mark.parametrize(("anchor", "share"), [(MSO_ANCHOR.TOP, 0.0), (MSO_ANCHOR.MIDDLE, 0.5),
                                               (MSO_ANCHOR.BOTTOM, 1.0)])
def test_the_vertical_anchor_places_the_text(anchor, share):
    def build(slide):
        _box(slide, "Short", height=3).text_frame.vertical_anchor = anchor

    _, (block,) = _blocks(_deck(build))
    baseline = float(_spans(block)[0].get("y"))
    free = 288 - 9.6 - 24 * 1.2
    assert baseline == pytest.approx(4.8 + free * share + _ascent(block))


def test_insets_move_the_text():
    def build(slide):
        frame = _box(slide, "Inset").text_frame
        frame.margin_left, frame.margin_top = Inches(0.5), Inches(0.25)

    _, (block,) = _blocks(_deck(build))
    assert block.settings.insets[:2] == (48.0, 24.0)
    first = _spans(block)[0]
    assert float(first.get("x")) == 48.0 and float(first.get("y")) == pytest.approx(24 + _ascent(block))


def test_line_spacing_spreads_the_lines():
    def build(slide):
        for index, spacing in enumerate((1.0, 2.0, Pt(40))):
            shape = _box(slide, "one\ntwo")
            shape.left = Inches(1 + index * 3)
            for paragraph in shape.text_frame.paragraphs:
                paragraph.line_spacing = spacing

    _, blocks = _blocks(_deck(build))
    gaps = [float(_spans(b)[1].get("y")) - float(_spans(b)[0].get("y")) for b in blocks]
    assert gaps == pytest.approx([24 * 1.2, 24 * 2.4, 40 / 0.75], abs=1e-3)


def test_space_before_and_after_add_to_the_gap():
    def build(slide):
        paragraphs = _box(slide, "one\ntwo").text_frame.paragraphs
        paragraphs[0].space_after = Pt(12)
        paragraphs[1].space_before = Pt(6)

    _, (block,) = _blocks(_deck(build))
    first, second = (float(span.get("y")) for span in _spans(block)[:2])
    assert second - first == pytest.approx(24 * 1.2 + 16 + 8)


def test_mixed_runs_keep_their_own_style():
    def build(slide):
        paragraph = _box(slide, "").text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        for text, size, bold, italic, color in (("Big ", 28, True, False, None),
                                                ("small red", 12, False, True, RGBColor(200, 0, 0))):
            run = paragraph.add_run()
            run.text, run.font.size, run.font.bold, run.font.italic = text, Pt(size), bold, italic
            run.font.name = "Arial"
            if color is not None:
                run.font.color.rgb = color

    _, (block,) = _blocks(_deck(build))
    big, small = _spans(block)
    assert (big.get("font-size"), big.get("font-weight"), big.get("font-family")) == (pytest.approx(28 / 0.75), "bold", "Arial")
    assert small.get("font-style") == "italic" and str(small.get("fill")) == "#c80000"
    assert small.get("x") is None
    text = next(element for element in block.iter() if element.tag == "text").bbox
    assert text.x + text.width / 2 == pytest.approx(144, abs=2)


def test_bullets_numbers_and_levels():
    def build(slide):
        frame = _box(slide, "first\nsecond\nnested\nthird", width=5).text_frame
        for index, paragraph in enumerate(frame.paragraphs):
            properties = paragraph._p.get_or_add_pPr()
            paragraph.level = 1 if index == 2 else 0
            properties.set("marL", str(342900 * (paragraph.level + 1)))
            properties.set("indent", "-285750")
            mark = (f'<a:buChar xmlns:a="{A_NS}" char="•"/>' if index == 2
                    else f'<a:buAutoNum xmlns:a="{A_NS}" type="arabicPeriod"/>')
            properties.append(parse_xml(mark))

    _, (block,) = _blocks(_deck(build))
    assert block.lines == ["1. first", "2. second", "• nested", "3. third"]
    spans = _spans(block)
    assert float(spans[0].get("x")) == pytest.approx(9.6 + 6)
    assert float(spans[1].get("x")) == pytest.approx(9.6 + 36)
    assert float(spans[5].get("x")) == pytest.approx(9.6 + 72)


def test_norm_autofit_applies_the_saved_font_scale():
    def build(slide):
        frame = _box(slide, "Scaled", auto=MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE).text_frame
        fit = frame._txBody.bodyPr.find(f"{{{A_NS}}}normAutofit")
        fit.set("fontScale", "50000")
        fit.set("lnSpcReduction", "10000")

    _, (block,) = _blocks(_deck(build))
    assert block.fitted == (0.5, 0.1)
    assert float(_spans(block)[0].get("font-size")) == pytest.approx(12)


def test_norm_autofit_without_a_scale_shrinks_to_fit():
    _, (block,) = _blocks(_deck(lambda slide: _box(slide, LONG * 3, height=1, auto=MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE)))
    scale, _ = block.fitted
    assert scale < 1
    text = next(element for element in block.iter() if element.tag == "text").bbox
    assert text.y + text.height <= 96 + 4


def test_shape_autofit_grows_the_box_to_the_text():
    _, (block,) = _blocks(_deck(lambda slide: _box(slide, height=0.3, auto=MSO_AUTO_SIZE.SHAPE_TO_FIT_TEXT)))
    assert block.settings.autofit == "shape"
    assert block.bbox.height == pytest.approx(len(block.lines) * 24 * 1.2 + 9.6)


def test_wrap_none_keeps_each_paragraph_on_one_line():
    _, (block,) = _blocks(_deck(lambda slide: _box(slide, wrap=False)))
    assert block.lines == [LONG] and block.settings.wrap is False


def _settings(body):
    properties = body.find(f"{{{A_NS}}}bodyPr")
    fits = [child.tag.rsplit("}", 1)[1] for child in properties]
    return {key: properties.get(key) for key in ("wrap", "lIns", "tIns", "rIns", "bIns", "anchor")}, fits


def test_round_trip_keeps_one_native_text_box_with_the_same_settings():
    def build(slide):
        shape = _box(slide, "one two three four five six seven eight nine ten", auto=MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE)
        frame = shape.text_frame
        frame.vertical_anchor = MSO_ANCHOR.BOTTOM
        frame.margin_left = Emu(182880)
        frame._txBody.bodyPr.find(f"{{{A_NS}}}normAutofit").set("fontScale", "62500")
        paragraph = frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.RIGHT
        paragraph.line_spacing = 1.5
        paragraph.space_before = Pt(6)
        run = paragraph.runs[0]
        run.font.bold = True
        run.font.color.rgb = RGBColor(0, 0, 255)

    data = _deck(build)
    doc, _ = _blocks(data)
    back = svg.export.export(doc, "pptx")
    (before,), (after,) = _body(data), _body(back)
    wanted, _ = _settings(before)
    written, fits = _settings(after)
    assert written["anchor"] == wanted["anchor"] == "b"
    assert written["lIns"] == "182880" and written["wrap"] == "square"
    assert fits == ["normAutofit"]
    fit = after.find(f"{{{A_NS}}}bodyPr")[0]
    assert fit.get("fontScale") == "62500"
    paragraph = after.find(f"{{{A_NS}}}p")
    properties = paragraph.find(f"{{{A_NS}}}pPr")
    assert properties.get("algn") == "r"
    assert properties.find(f"{{{A_NS}}}lnSpc")[0].get("val") == "150000"
    assert properties.find(f"{{{A_NS}}}spcBef")[0].get("val") == "600"
    run = paragraph.find(f"{{{A_NS}}}r")
    assert run.find(f"{{{A_NS}}}rPr").get("sz") == "1800" and run.find(f"{{{A_NS}}}rPr").get("b") == "1"
    assert run.find(f"{{{A_NS}}}t").text == "one two three four five six seven eight nine ten"
    shapes = pptx.Presentation(io.BytesIO(back)).slides[0].shapes
    assert [shape.has_text_frame and bool(shape.text_frame.text) for shape in shapes].count(True) == 1
    again, (block,) = _blocks(back)
    assert block.settings.anchor == "b" and block.fitted[0] == 0.625


@pytest.mark.parametrize(("auto", "tag"), [(MSO_AUTO_SIZE.SHAPE_TO_FIT_TEXT, "spAutoFit"),
                                           (MSO_AUTO_SIZE.NONE, "noAutofit")])
def test_round_trip_keeps_shape_autofit_and_wrap_none(auto, tag):
    data = _deck(lambda slide: _box(slide, "kept", auto=auto, wrap=False))
    doc, _ = _blocks(data)
    written, fits = _settings(_body(svg.export.export(doc, "pptx"))[0])
    assert written["wrap"] == "none" and fits == [tag]


def test_a_text_block_exports_as_a_wrapping_text_box():
    doc = svg.Document(400, 200)
    doc.add(svg.TextBlock("one two three four five six", width=120, padding=6, align="center",
                          font_size=16, text_fill="red")).translate(20, 30)
    (body,) = _body(svg.export.export(doc, "pptx"))
    written, _ = _settings(body)
    assert written["wrap"] == "square" and written["lIns"] == str(6 * 9525)
    paragraph = body.find(f"{{{A_NS}}}p")
    assert paragraph.find(f"{{{A_NS}}}pPr").get("algn") == "ctr"
    assert paragraph.find(f"{{{A_NS}}}r/{{{A_NS}}}t").text == "one two three four five six"
    shape = pptx.Presentation(io.BytesIO(svg.export.export(doc, "pptx"))).slides[0].shapes[0]
    assert (shape.left, shape.top, shape.width) == (20 * 9525, 30 * 9525, 120 * 9525)


def test_text_kerns_in_powerpoint_as_it_was_measured():
    doc = svg.Document(width=400, height=200)
    doc.add(svg.Text("AVATAR", x=10, y=50, font_size=30))
    doc.add(svg.Text("To Ty", x=10, y=120, font_size=30, style="font-kerning: none"))
    deck = pptx.Presentation(io.BytesIO(doc.export("pptx")))
    kerns = {shape.text_frame.text: shape.text_frame.paragraphs[0].runs[0].font._rPr.get("kern")
             for shape in deck.slides[0].shapes if shape.has_text_frame}
    assert kerns == {"AVATAR": "100", "To Ty": "0"}


def test_never_kern_reads_back_as_font_kerning_none():
    def build(slide):
        for text, kern in (("AVATAR", "0"), ("WAVE", "1200")):
            run = _box(slide, text).text_frame.paragraphs[0].runs[0]
            run.font._rPr.set("kern", kern)

    _, blocks = _blocks(_deck(build))
    kerning = {block.text_content: [span.get("font-kerning") for span in _spans(block)] for block in blocks}
    assert kerning == {"AVATAR": ["none"], "WAVE": [None]}


def test_text_block_kerning_round_trips_through_powerpoint():
    doc = svg.Document(width=400, height=200)
    doc.add(PptxText(plain_paragraphs("To Ty", 20, kerning=False), width=200))
    doc.add(svg.TextBlock("AVATAR", width=200, y=100, style="font-kerning: none"))
    kerns = [run.get("kern") for body in _body(doc.export("pptx"))
             for run in body.iter(f"{{{A_NS}}}rPr")]
    assert kerns == ["0", "0"]
    _, blocks = _blocks(doc.export("pptx"))
    assert [span.get("font-kerning") for block in blocks for span in _spans(block)] == ["none", "none"]


def _line_ends(block):
    ends, baseline = [], None
    for span in _spans(block):
        if span.get("y") != baseline:
            baseline = span.get("y")
            ends.append(0.0)
        if span.get("x") is not None:
            ends[-1] = float(span.get("x"))
        if span.get("letter-spacing") is not None:
            ends[-1] += float(span.get("letter-spacing"))
    return ends


@pytest.mark.parametrize("align", [PP_ALIGN.JUSTIFY, PP_ALIGN.DISTRIBUTE])
def test_justified_lines_reach_the_right_edge(align):
    def build(slide):
        shape = _box(slide)
        shape.text_frame.paragraphs[0].alignment = align

    _, (block,) = _blocks(_deck(build))
    _, (plain,) = _blocks(_deck(lambda slide: _box(slide)))
    assert block.lines == plain.lines
    justified, left = _line_ends(block), _line_ends(plain)
    assert all(a > b for a, b in zip(justified[:-1], left[:-1], strict=True))
    assert (justified[-1] > left[-1]) == (align == PP_ALIGN.DISTRIBUTE)


def test_a_one_word_distributed_line_spreads_its_letters():
    def build(slide):
        shape = _box(slide, "Unbelievably")
        shape.text_frame.paragraphs[0].alignment = PP_ALIGN.DISTRIBUTE

    _, (block,) = _blocks(_deck(build))
    (span,) = _spans(block)
    assert float(span.get("letter-spacing")) > 0


def test_theme_font_references_read_as_the_theme_typefaces():
    def build(slide):
        shape = _box(slide, "Title")
        properties = shape.text_frame.paragraphs[0].runs[0]._r.get_or_add_rPr()
        properties.append(parse_xml(f'<a:latin xmlns:a="{A_NS}" typeface="+mj-lt"/>'))

    data = _deck(build)
    _, (block,) = _blocks(data)
    major = pptx.Presentation(io.BytesIO(data)).slide_masters[0].part
    from svgwriter.formats.export._office._pptx_read import read_theme_fonts

    assert block.paragraphs[0].runs[0].family == read_theme_fonts(major)["+mj-lt"]


def _theme_fonts(data):
    from svgwriter.formats.export._office._pptx_read import read_theme_fonts

    return read_theme_fonts(pptx.Presentation(io.BytesIO(data)).slide_masters[0].part)


def test_text_with_no_font_reads_in_the_theme_body_font():
    data = _deck(lambda slide: _box(slide, "Body"))
    _, (block,) = _blocks(data)
    assert block.paragraphs[0].runs[0].family == _theme_fonts(data)["+mn-lt"]


def test_title_placeholders_read_in_the_theme_heading_font():
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    slide.shapes.title.text = "Heading"
    slide.placeholders[1].text = "Subtitle"
    theme = deck.slide_masters[0].part.part_related_by(THEME_RELATIONSHIP)
    theme._blob = theme.blob.replace(b'<a:majorFont><a:latin typeface="Calibri"', b'<a:majorFont><a:latin typeface="Georgia"')
    buffer = io.BytesIO()
    deck.save(buffer)
    data = buffer.getvalue()
    _, blocks = _blocks(data)
    fonts = _theme_fonts(data)
    assert fonts["+mj-lt"] == "Georgia"
    families = {block.lines[0]: block.paragraphs[0].runs[0].family for block in blocks}
    assert families == {"Heading": fonts["+mj-lt"], "Subtitle": fonts["+mn-lt"]}


@pytest.mark.parametrize("family", ["Arial", "Times New Roman", "Georgia", "Yu Gothic"])
def test_free_text_sits_on_its_baseline_by_the_font_ascent_share(family):
    doc = svg.Document(200, 100)
    doc.text("H", x=10, y=60, font_size=48, font_family=family)
    data = svg.export.export(doc, "pptx")
    assert isinstance(data, bytes)
    deck = pptx.Presentation(io.BytesIO(data))
    shape = next(shape for shape in deck.slides[0].shapes if shape.has_text_frame)
    scale = deck.slide_width / 200
    assert (shape.top + shape.height * ascent_share(family)) / scale == pytest.approx(60, abs=0.01)
    end = shape.text_frame._txBody.find(f".//{{{A_NS}}}endParaRPr")
    assert end.get("sz") == "3600" and end.find(f"{{{A_NS}}}latin").get("typeface") == family


def test_box_paragraphs_end_in_their_own_font_and_place_the_first_baseline_by_it():
    box = PptxText(plain_paragraphs("H", 48, family="Georgia"), width=100, height=100)
    doc = svg.Document(200, 200)
    doc.add(box)
    data = svg.export.export(doc, "pptx")
    _, (back,) = _blocks(data)
    baseline = _spans(back)[0].get("y")
    assert baseline is not None and float(baseline) == pytest.approx(4.8 + _ascent(back, 48), abs=0.01)
    body = _body(data)[0]
    end = body.find(f".//{{{A_NS}}}endParaRPr")
    assert end.find(f"{{{A_NS}}}latin").get("typeface") == "Georgia"
