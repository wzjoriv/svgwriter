import svgwriter as svg
from svgwriter.formats.export._text import read_markdown, read_text


def test_plain_text_keeps_lines_and_spaces():
    doc = read_text(b"a  b\n\nc")
    lines = [t.text_content for t in doc[0]]
    assert lines == ["a  b", "c"] and doc[0][0].get("xml:space") == "preserve"


def test_markdown_structure():
    md = b"# Title\n\nSome **bold** and `code`\n\n- one\n  - two\n1. first\n\n```\nx = 1\n```\n"
    texts = list(read_markdown(md)[0])
    assert texts[0].text_content == "Title" and texts[0].classes == ["role-heading-1"]
    assert texts[1].text_content == "Some bold and code" and texts[1].children[1].get("font-weight") == "bold"
    assert texts[2].text_content.startswith("• ") and texts[3].get("x") > texts[2].get("x")
    assert texts[4].text_content == "1. first" and texts[5].classes == ["role-code"]


def test_markdown_lines_take_text_roles():
    md = b"## Part\n\nSee [the docs](https://x.org) now\n\n> quoted\n\n- item\n"
    doc = read_markdown(md)
    texts = list(doc[0])
    assert [t.classes for t in texts] == [["role-heading-2"], ["role-body"], ["role-quote"], ["role-list"]]
    link = texts[1].children[1]
    assert link.text_content == "the docs" and link.classes == ["role-link"]
    assert texts[2].text_content == "quoted" and texts[2].get("x") > texts[1].get("x")
    sheet = doc.to_string()
    assert ".role-heading-2" in sheet and "text-decoration:underline" in sheet


def test_markdown_import_restyles_with_the_theme():
    doc = read_markdown(b"# Big\n\ntext")
    doc.theme = svg.themes.get("default").replace(fonts={"scale": {"base": 10, "ratio": 2}})
    assert "font-size:160px" in doc.to_string()


def test_extensions_route(tmp_path):
    target = tmp_path / "notes.md"
    target.write_text("# Hi", encoding="utf-8")
    assert svg.Document.open(target)[0][0].text_content == "Hi"
    assert svg.formats.reader("x.txt").name == "text"


def test_generic_families_resolve_to_real_fonts():
    from svgwriter._internal._typography._fonts import resolve_font

    mono = resolve_font("monospace", 12, "normal", False)
    assert mono.measureText("iiii") == mono.measureText("WWWW")
