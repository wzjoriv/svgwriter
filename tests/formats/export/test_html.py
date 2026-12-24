import pytest

import svgwriter as svg


def _doc():
    doc = svg.Document(40, 20)
    doc.accessible_title("Demo page")
    doc.rect(0, 0, 40, 20, id="box", fill="teal")
    return doc


def test_page_embeds_static_svg_and_binds_handlers_in_the_page():
    page = _doc().export("html", handlers={"box": {"click": "this.style.fill = 'red'"}}, css="#box{}")
    assert page.startswith("<!doctype html>") and "<title>Demo page</title>" in page
    svg_part = page[page.index("<svg"):page.index("</svg>")]
    assert "onclick" not in svg_part and "addEventListener" in page and "#box{}" in page


def test_handlers_must_name_existing_ids():
    with pytest.raises(ValueError, match="nope"):
        _doc().export("html", handlers={"nope": {"click": ""}})


def test_html_round_trip_reads_the_inline_svg(tmp_path):
    target = _doc().save(tmp_path / "page.html")
    back = svg.Document.open(target)
    assert [e.tag for e in back] == ["rect"] and back["box"].get("fill") == "teal"


def test_script_end_tags_in_handlers_are_escaped():
    page = _doc().export("html", handlers={"box": {"click": "x = '</script>'"}})
    assert page.count("</script>") == 1


def test_a_page_reads_back_its_whole_drawing_with_nested_viewports() -> None:
    doc = _doc()
    inner = doc.add(svg.Svg(x=5, y=5, width=10, height=10, view_box="0 0 4 4"))
    inner.add(svg.circle(2, 2, 2, fill="red"))
    doc.rect(20, 5, 10, 10, fill="navy")
    back = svg.formats.reader("html").read(str(doc.export("html")).encode())
    assert isinstance(back, svg.Document) and back.to_string() == doc.to_string()


def test_html_reads_with_the_svg_options() -> None:
    doc = _doc()
    doc.add(svg.ui.Button("OK"))
    page = str(doc.export("html")).encode()
    assert type(svg.formats.reader("html").read(page)[-1]).__name__ == "Button"
    assert type(svg.formats.reader("html").read(page, plain=True)[-1]).__name__ == "Group"
