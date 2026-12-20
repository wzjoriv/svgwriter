from __future__ import annotations

import asyncio
import io
import warnings
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.errors import SvgParseError
from svgwriter.formats.io import (
    SerializeOptions,
    Strictness,
    Writer,
    aiter_chunks,
    iter_chunks,
    write_many_async,
)
from svgwriter.model.elements import UnknownElement
from tests.conftest import SVG_NS, wellformed


def sample() -> svg.Svg:
    root = svg.Svg.with_size(100, 100)
    grad = root.defs.add(svg.LinearGradient.horizontal("red", "blue", id="g"))
    root.add(svg.Title("Sample & <test>"))
    with_quotes = svg.Text('say "hi"\nnow', x=1, y=2)
    root.add(svg.Group(svg.Rect(0, 0, 50, 50, fill=grad), with_quotes, id="layer", transform="translate(1.23456 2)"))
    root.add(svg.Path("M0 0 L0.5 0.25 L-0.5 -0.25 Z"))
    return root


def test_pretty_output_layout() -> None:
    text = svg.Svg(svg.Group(svg.Rect(0, 0, 1, 1)), width=10).to_string()
    assert text == (
        '<?xml version="1.0" encoding="utf-8" standalone="no"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" version="1.1">\n'
        "  <g>\n"
        '    <rect x="0" y="0" width="1" height="1"/>\n'
        "  </g>\n"
        "</svg>\n"
    )


def test_compact_output() -> None:
    text = svg.Svg(svg.Group(svg.Rect(0, 0, 1, 1)), version=None).to_string(pretty=False, xml_declaration=False)
    assert text == '<svg xmlns="http://www.w3.org/2000/svg"><g><rect x="0" y="0" width="1" height="1"/></g></svg>'


def test_xlink_namespace_only_when_used() -> None:
    assert "xmlns:xlink" not in svg.Svg(svg.Rect(0, 0, 1, 1)).to_string()
    assert 'xmlns:xlink="http://www.w3.org/1999/xlink"' in svg.Svg(svg.Use("#a")).to_string()
    fragment = svg.Use("#a").to_string(xml_declaration=False, pretty=False)
    assert fragment == '<use xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="#a"/>'
    wellformed(fragment)


def test_escaping_survives_round_trip() -> None:
    text = sample().to_string()
    node = wellformed(text)
    assert node.find(f"{SVG_NS}title").text == "Sample & <test>"  # type: ignore[union-attr]
    parsed = svg.io.parse(text)
    assert parsed.find(svg.Text).text_content == 'say "hi"\nnow'  # type: ignore[union-attr]
    assert parsed.to_string() == text


def test_precision_and_compact_paths() -> None:
    root = sample()
    text = root.to_string(precision=1, compact_paths=True, pretty=False)
    assert 'transform="translate(1.2 2)"' in text
    assert 'd="M0 0 .5 .2-.5-.2Z"' in text
    assert svg.io.parse(text).to_string(precision=1, compact_paths=True, pretty=False) == text


FOREIGN_FILE = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
     xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" xmlns:acme="urn:acme" width="40" height="20">
  <sodipodi:namedview inkscape:document-units="mm"><sodipodi:guide position="1,1"/></sodipodi:namedview>
  <acme:note acme:kind="x"><acme:body/></acme:note>
  <g inkscape:groupmode="layer" inkscape:label="Shapes" sodipodi:insensitive="true" acme:tag="y" id="layer">
    <use xlink:href="#a" xml:space="preserve" data-x="1"/><rect id="a" width="5" height="5"/>
  </g>
</svg>"""


def test_plain_output_has_no_inkscape_or_sodipodi_data() -> None:
    doc = svg.Document(50, 20)
    with doc.layer("Shapes") as layer:
        doc.rect(0, 0, 5, 5)
    layer.set("sodipodi:insensitive", "true")
    doc.circle(5, 5, 2, inkscape_label="dot")
    default = doc.to_string()
    assert 'inkscape:groupmode="layer"' in default and "sodipodi:insensitive" in default
    plain = doc.to_string(plain=True)
    assert "inkscape" not in plain and "sodipodi" not in plain
    reread = svg.io.parse(plain)
    assert len(reread.find_all(svg.Rect)) == 1 and len(reread.find_all(svg.Circle)) == 1
    assert doc.to_string(plain=False) == default


def test_plain_drops_every_foreign_namespace_and_keeps_the_standard_ones() -> None:
    parsed = svg.io.parse(FOREIGN_FILE)
    kept = parsed.to_string(plain=True)
    for word in ("inkscape", "sodipodi", "acme", "namedview", "note", "xmlns:"):
        assert word not in kept.replace("xmlns:xlink", "")
    assert 'xlink:href="#a"' in kept and 'xml:space="preserve"' in kept and 'data-x="1"' in kept
    assert 'id="layer"' in kept
    assert svg.io.parse(kept).to_string() == kept
    assert "inkscape" in parsed.to_string() and "acme:note" in parsed.to_string()


def test_plain_saves_to_a_file(tmp_path: Path) -> None:
    doc = svg.Document(10, 10)
    doc.layer("Layer")
    path = tmp_path / "plain.svg"
    doc.save(path, plain=True)
    assert path.read_text(encoding="utf-8") == doc.to_string(plain=True)
    assert "inkscape" not in path.read_text(encoding="utf-8")


def test_doctype_and_declaration() -> None:
    text = svg.Svg().to_string(doctype=True, encoding="utf-8")
    assert "<!DOCTYPE svg PUBLIC" in text
    wellformed(text)
    assert svg.io.parse(text).tag == "svg"
    assert not svg.Rect(0, 0, 1, 1).to_string(xml_declaration=False).startswith("<?xml")


def test_options_object_and_init_var() -> None:
    options = SerializeOptions(pretty=False, indent="\t")
    assert options.indent == "" and options.newline == ""
    assert SerializeOptions().newline == "\n"
    with pytest.raises(TypeError):
        SerializeOptions(False)  # type: ignore[misc]
    assert svg.io.to_string(svg.Rect(0, 0, 1, 1), options=options).count("\n") == 1


def test_write_to_path_stream_and_str_path(tmp_path: Path) -> None:
    root = sample()
    target = tmp_path / "out.svg"
    root.save(target)
    root.save(str(tmp_path / "out2.svg"))
    stream = io.StringIO()
    root.save(stream)
    expected = root.to_string()
    assert target.read_text(encoding="utf-8") == expected
    assert (tmp_path / "out2.svg").read_text(encoding="utf-8") == expected
    assert stream.getvalue() == expected
    with pytest.raises(TypeError):
        svg.io.write(root, 42)  # type: ignore[arg-type]


def test_iter_chunks_streams() -> None:
    chunks = list(iter_chunks(sample(), xml_declaration=False))
    assert len(chunks) > 10
    assert "".join(chunks) == sample().to_string(xml_declaration=False)
    writer = Writer(pretty=False)
    assert "".join(writer.iter_chunks(svg.Rect(0, 0, 1, 1), xml_declaration=False)) == '<rect x="0" y="0" width="1" height="1"/>'


def test_async_helpers(tmp_path: Path) -> None:
    root = sample()

    async def run() -> str:
        await svg.io.write_async(root, tmp_path / "a.svg")
        count = await write_many_async({tmp_path / "b.svg": root, tmp_path / "c.svg": svg.Svg()})
        assert count == 2
        await svg.Document(root=root).save_async(tmp_path / "d.svg")
        return "".join([chunk async for chunk in aiter_chunks(root)])

    streamed = asyncio.run(run())
    assert streamed == root.to_string()
    assert (tmp_path / "a.svg").read_text(encoding="utf-8") == streamed
    assert (tmp_path / "d.svg").exists() and (tmp_path / "c.svg").exists()


class TestParser:
    def test_parse_file_and_types(self, tmp_path: Path) -> None:
        path = tmp_path / "s.svg"
        sample().save(path)
        root = svg.io.parse_file(path)
        assert isinstance(root, svg.Svg)
        assert isinstance(root.find("linearGradient"), svg.LinearGradient)
        assert root.get_element_by_id("layer") is not None

    def test_bytes_and_unprefixed_input(self) -> None:
        root = svg.io.parse(b"<svg><circle r='3'/></svg>")
        assert isinstance(root.find(svg.Circle), svg.Circle)

    def test_xml_and_xlink_attributes(self) -> None:
        source = (
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<text xml:space="preserve">  a  </text><use xlink:href="#x"/></svg>'
        )
        root = svg.io.parse(source)
        assert root.find(svg.Text).get("xml:space") == "preserve"  # type: ignore[union-attr]
        assert root.find(svg.Text).text_content == "  a  "  # type: ignore[union-attr]
        assert root.find(svg.Use).target == "x"  # type: ignore[union-attr]

    def test_whitespace_dropped_between_elements(self) -> None:
        root = svg.io.parse("<svg>\n  <g>\n    <rect/>\n  </g>\n</svg>")
        assert all(not isinstance(c, str) for c in root.children)

    def test_foreign_content_preserved(self) -> None:
        source = (
            '<svg xmlns="http://www.w3.org/2000/svg"><metadata>'
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description about="x"/></rdf:RDF>'
            "</metadata></svg>"
        )
        root = svg.io.parse(source)
        rdf = root.find("RDF")
        assert isinstance(rdf, UnknownElement) and rdf.namespace.endswith("rdf-syntax-ns#")  # type: ignore[union-attr]
        again = svg.io.parse(root.to_string())
        assert again.to_string() == root.to_string()

    def test_strictness(self) -> None:
        source = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="urn:x" x:a="1"><blink/></svg>'
        root = svg.io.parse(source)
        assert isinstance(root.find("blink"), UnknownElement)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            svg.io.parse(source, strictness=Strictness.WARN)
        assert len(caught) == 1
        with pytest.raises(SvgParseError):
            svg.io.parse(source, strictness=Strictness.STRICT)
        assert Strictness.STRICT > Strictness.WARN > Strictness.LENIENT

    def test_foreign_namespace_attributes_round_trip(self) -> None:
        source = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="urn:x"><rect x:a="1" width="2"/></svg>'
        rect = svg.io.parse(source).find(svg.Rect)
        assert rect.get("x:a") == "1"
        text = rect.to_string(xml_declaration=False)
        assert 'xmlns:x="urn:x"' in text and 'x:a="1"' in text
        assert svg.io.parse(text).get("x:a") == "1"
        rect.set("{urn:y}b", 2)
        assert 'xmlns:ns0="urn:y"' in rect.to_string(xml_declaration=False)
        assert 'ns0:b="2"' in rect.to_string(xml_declaration=False)

    def test_malformed(self) -> None:
        with pytest.raises(SvgParseError):
            svg.io.parse("<svg><g></svg>")


def test_parse_rejects_non_svg_root_but_accepts_fragments():
    with pytest.raises(svg.errors.SvgParseError, match="not an SVG element"):
        svg.io.parse("<html/>")
    assert svg.io.parse('<circle r="2"/>').tag == "circle"


def test_path_must_start_with_move_to():
    with pytest.raises(ValueError, match="move_to"):
        svg.path().line_to(1, 1)
    assert str(svg.path().move_to(0, 0).line_to(1, 1).d) == "M0 0 L1 1"


def test_color_strings_are_checked_on_assignment():
    with pytest.raises(ValueError, match="did you mean 'red'"):
        svg.rect(0, 0, 1, 1, fill="redd")
    rect = svg.rect(0, 0, 1, 1, fill="url(#g) red", stroke="currentColor")
    assert rect.get("fill") == "url(#g) red"
    assert svg.Animate(attribute_name="x", fill="freeze").get("fill") == "freeze"


def test_only_a_rotation_measures_the_element_for_its_transform(monkeypatch: pytest.MonkeyPatch) -> None:
    measured: list[str] = []
    real = svg.Group._local_bbox

    def counting(self: svg.Group) -> svg.BBox | None:
        measured.append(self.id or "")
        return real(self)

    moved = svg.Group(svg.Rect(0, 0, 10, 10), id="moved").translate(5, 5).scale(2, about=(0, 0))
    turned = svg.Group(svg.Rect(0, 0, 10, 10), id="turned").rotate(30, about=(100, 100))
    monkeypatch.setattr(svg.Group, "_local_bbox", counting)
    text = svg.Svg(moved, turned, width=10).to_string()
    assert "rotate(30 5 5)" in text
    assert "moved" not in measured
    assert "turned" in measured
