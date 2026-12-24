import io
import zipfile

import numpy as np
import pytest
from lxml import etree

import svgwriter as svg

docx = pytest.importorskip("docx")
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
READ = svg.formats.reader("docx").read


def _saved(word):
    buffer = io.BytesIO()
    word.save(buffer)
    return buffer.getvalue()


def _png(color="red"):
    doc = svg.Document(30, 15)
    doc.rect(0, 0, 30, 15, fill=color)
    return io.BytesIO(doc.export("png"))


def _texts(doc):
    return [t for t in doc.root.iter() if t.tag == "text"]


def test_paragraphs_headings_and_styled_runs():
    word = docx.Document()
    word.add_heading("Report", 0)
    word.add_heading("Part", 2)
    paragraph = word.add_paragraph("plain ")
    paragraph.add_run("bold").bold = True
    run = paragraph.add_run(" red")
    run.italic, run.underline = True, True
    run.font.color.rgb = docx.shared.RGBColor(255, 0, 0)
    run.font.size = docx.shared.Pt(15)
    texts = _texts(READ(_saved(word)))
    assert [t.text_content for t in texts] == ["Report", "Part", "plain bold red"]
    assert [t.classes for t in texts] == [["role-title"], ["role-heading-2"], ["role-body"]]
    bold, red = texts[2].children[1], texts[2].children[2]
    assert bold.get("font-weight") == "bold"
    assert red.get("font-style") == "italic" and red.get("text-decoration") == "underline"
    assert red.get("fill") == "#ff0000" and red.get("font-size") == pytest.approx(20)
    assert [t.get("y") for t in texts] == sorted(t.get("y") for t in texts)


def test_bullets_numbers_and_levels():
    word = docx.Document()
    word.add_paragraph("dot", style="List Bullet")
    word.add_paragraph("first", style="List Number")
    word.add_paragraph("second", style="List Number")
    word.add_paragraph("break")
    word.add_paragraph("again", style="List Number")
    texts = [t.text_content for t in _texts(READ(_saved(word)))]
    assert texts == ["• dot", "1. first", "2. second", "break", "1. again"]


def test_quotes_lists_and_links_take_text_roles():
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml.ns import qn
    from docx.oxml.shared import OxmlElement

    word = docx.Document()
    word.add_paragraph("wise words", style="Quote")
    word.add_paragraph("dot", style="List Bullet")
    paragraph = word.add_paragraph("see ")
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to("https://x.org", RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "here"
    run.append(text)
    link.append(run)
    paragraph._p.append(link)
    texts = _texts(READ(_saved(word)))
    assert [t.classes for t in texts] == [["role-quote"], ["role-list"], ["role-body"]]
    linked = texts[2].children[1]
    assert isinstance(linked, svg.A)
    assert texts[2].text_content == "see here" and linked.href == "https://x.org"
    assert [child.classes for child in linked.children if isinstance(child, svg.Element)] == [["role-link"]]


def test_pictures_keep_their_place_in_the_flow():
    word = docx.Document()
    word.add_paragraph("above")
    word.add_picture(_png(), width=docx.shared.Emu(9525 * 60))
    word.add_paragraph("below")
    group = READ(_saved(word))[0]
    tags = [e.tag for e in group]
    assert tags == ["text", "image", "text"]
    above, image, below = group
    assert above.get("y") < image.get("y") and image.get("y") + image.height < below.get("y")
    assert image.width == pytest.approx(60, abs=0.1) and image.to_array(alpha=True)[0, 0, 0] > 0.9


def test_a_line_break_starts_a_new_line():
    word = docx.Document()
    paragraph = word.add_paragraph("one")
    paragraph.add_run().add_break()
    paragraph.add_run("two")
    assert [t.text_content for t in _texts(READ(_saved(word)))] == ["one", "two"]


def _drawing():
    doc = svg.Document(200, 100)
    doc.rect(10, 10, 80, 40, fill=(1, 0, 0, 0.5), stroke="navy", stroke_width=4)
    doc.circle(150, 30, 20, fill=svg.LinearGradient.horizontal("red", "blue"))
    doc.add(svg.Image(np.ones((4, 4, 3)) * [0, 1, 0], 120, 60, 40, 30))
    doc.text("Hi & bye", x=20, y=90, font_size=14, fill="purple", font_weight="bold")
    return doc


def test_export_writes_native_shapes_pictures_and_text_boxes():
    data = _drawing().export("docx")
    body = etree.fromstring(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"))
    names = [a.find(f"{WP}docPr").get("name").split()[0] for a in body.iter(f"{WP}anchor")]
    assert names == ["Shape", "Shape", "Picture", "Text"]
    assert not list(body.iter(f"{WP}inline"))
    assert body.find(".//{*}gradFill") is not None and body.find(".//{*}custDash") is None
    docx.Document(io.BytesIO(data))


def test_export_round_trip():
    back = READ(_drawing().export("docx"))
    paths = [e for e in back if e.tag == "path"]
    assert len(paths) == 2 and paths[0].get("stroke-width") == pytest.approx(4)
    assert paths[0].get("fill-opacity") == pytest.approx(0.5, abs=0.01)
    image = next(e for e in back if e.tag == "image")
    assert (image.x, image.y, image.width, image.height) == pytest.approx((125, 60, 30, 30), abs=0.5)
    text = _texts(back)[0]
    assert text.text_content == "Hi & bye" and text.children[0].get("font-weight") == "bold"
    assert text.get("y") + text.parent.transform.f == pytest.approx(90, abs=0.5)


def test_rotated_text_turns_its_box():
    doc = svg.Document(100, 100)
    doc.text("turn", x=50, y=50, font_size=12).rotate(90, about=(50, 50))
    body = etree.fromstring(zipfile.ZipFile(io.BytesIO(doc.export("docx"))).read("word/document.xml"))
    assert body.find(".//{*}xfrm").get("rot") == str(90 * 60000)


_THEME = """<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Test"><a:themeElements>
<a:clrScheme name="Test"><a:dk1><a:sysClr val="windowText" lastClr="000000"/></a:dk1><a:lt1><a:sysClr val="window" lastClr="FFFFFF"/></a:lt1>
<a:dk2><a:srgbClr val="102030"/></a:dk2><a:lt2><a:srgbClr val="EEEEEE"/></a:lt2>
<a:accent1><a:srgbClr val="FF8000"/></a:accent1><a:accent2><a:srgbClr val="0000FF"/></a:accent2>
<a:accent3><a:srgbClr val="00AA00"/></a:accent3><a:accent4><a:srgbClr val="AA00AA"/></a:accent4>
<a:accent5><a:srgbClr val="AAAA00"/></a:accent5><a:accent6><a:srgbClr val="00AAAA"/></a:accent6>
<a:hlink><a:srgbClr val="0563C1"/></a:hlink><a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme>
<a:fontScheme name="t"><a:majorFont><a:latin typeface="Arial"/></a:majorFont><a:minorFont><a:latin typeface="Arial"/></a:minorFont></a:fontScheme>
<a:fmtScheme name="t"><a:fillStyleLst/><a:lnStyleLst/><a:effectStyleLst/><a:bgFillStyleLst/></a:fmtScheme>
</a:themeElements></a:theme>"""

_SHAPE = """<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><w:drawing>
<wp:inline><wp:extent cx="952500" cy="476250"/><wp:docPr id="1" name="s"/>
<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp>
<wps:spPr><a:prstGeom prst="rect"/>{fill}{line}</wps:spPr>{style}</wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"""


def _themed(fill="", line="", style="", color=None):
    word = docx.Document()
    paragraph = word.add_paragraph()
    paragraph._p.append(etree.fromstring(_SHAPE.format(fill=fill, line=line, style=style)))
    if color:
        run = paragraph.add_run("themed")
        node = etree.SubElement(run._r.get_or_add_rPr(), f"{{{docx.oxml.ns.nsmap['w']}}}color")
        for name, value in color.items():
            node.set(f"{{{docx.oxml.ns.nsmap['w']}}}{name}", value)
    for rel in word.part.rels.values():
        if rel.reltype.endswith("/theme"):
            rel.target_part._blob = _THEME.encode()
            break
    else:
        pytest.skip("no theme part in the default template")
    return READ(_saved(word))


def _fill(doc):
    path = next(e for e in doc.root.iter() if e.tag == "path")
    return path.get("fill"), path.get("stroke")


def test_shape_theme_colors_resolve_from_the_theme():
    fill, stroke = _fill(_themed(
        fill='<a:solidFill><a:schemeClr val="accent2"/></a:solidFill>',
        line='<a:ln w="12700"><a:solidFill><a:schemeClr val="tx2"/></a:solidFill></a:ln>'))
    assert str(fill) == "#0000ff" and str(stroke) == "#102030"


def test_shape_theme_colors_follow_luminance_tint_and_shade():
    def fill_of(change):
        return svg.Color.from_string(str(_fill(_themed(
            fill=f'<a:solidFill><a:schemeClr val="accent1">{change}</a:schemeClr></a:solidFill>'))[0]))

    plain = fill_of("")
    lighter = fill_of('<a:lumMod val="40000"/><a:lumOff val="60000"/>')
    darker = fill_of('<a:lumMod val="50000"/>')
    tinted = fill_of('<a:tint val="50000"/>')
    shaded = fill_of('<a:shade val="50000"/>')
    assert (plain.r, plain.g, plain.b) == pytest.approx((1.0, 128 / 255, 0.0), abs=0.01)
    assert lighter.g > plain.g and lighter.b > 0.5 and darker.r < plain.r
    assert tinted.b == pytest.approx(0.5, abs=0.01) and shaded.r == pytest.approx(0.5, abs=0.01)


def test_shape_style_references_use_the_theme():
    style = ('<wps:style><a:lnRef idx="1"><a:schemeClr val="accent3"/></a:lnRef>'
             '<a:fillRef idx="1"><a:schemeClr val="accent4"/></a:fillRef></wps:style>')
    fill, stroke = _fill(_themed(style=style))
    assert str(fill) == "#aa00aa" and str(stroke) == "#00aa00"


def test_run_theme_colors_resolve_with_tint_and_shade():
    def fill_of(**attributes):
        doc = _themed(color=attributes)
        return next(e for e in doc.root.iter() if e.tag == "tspan").get("fill")

    assert str(fill_of(val="auto", themeColor="accent2")) == "#0000ff"
    assert str(fill_of(val="auto", themeColor="text2")) == "#102030"
    assert str(fill_of(val="auto", themeColor="accent2", themeShade="80")) == "#000080"
    assert str(fill_of(val="auto", themeColor="accent2", themeTint="80")) == "#7f7fff"
    assert str(fill_of(val="FF0000")) == "#ff0000"


def test_export_kerns_text_unless_font_kerning_is_none():
    doc = svg.Document(width=400, height=200)
    doc.add(svg.Text("AVATAR", x=10, y=50, font_size=30))
    doc.add(svg.Text("To Ty", x=10, y=120, font_size=30, style="font-kerning: none"))
    with zipfile.ZipFile(io.BytesIO(doc.export("docx"))) as package:
        body = etree.fromstring(package.read("word/document.xml"))
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    kerns = {"".join(run.itertext()): [kern.get(f"{w}val") for kern in run.iter(f"{w}kern")]
             for run in body.iter(f"{w}r") if run.find(f"{w}t") is not None}
    assert kerns == {"AVATAR": ["2"], "To Ty": []}
