"""draw.io diagrams: what the writer keeps editable, what the reader draws, and the SVG and PNG containers."""

from __future__ import annotations

import urllib.parse
import warnings
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning
from svgwriter.formats.export._drawio._codec import compress, decompress, diagram_models, parse_style
from svgwriter.model.elements.core import Container

SAMPLE = Path(__file__).parent.parent / "data" / "sample.drawio"


def _quiet_open(path: Path, **options) -> svg.Document:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        return svg.Document.open(path, **options)


def _text(data: bytes | str) -> str:
    return data.decode("utf-8") if isinstance(data, bytes) else data


def _number(value: Any) -> float:
    assert value is not None
    return float(value)


def _at(node: svg.Document | svg.Element, *path: int) -> Any:
    """The element reached from *node* by child positions."""
    for index in path:
        assert isinstance(node, (svg.Document, Container))
        node = node[index]
    return node


def _detected(data: bytes) -> str:
    found = svg.formats.detect(data)
    assert found is not None
    return found.name


def _cells(data: bytes | str) -> list[ElementTree.Element]:
    """The ``mxCell`` elements of the first page, those inside ``UserObject`` included."""
    model = diagram_models(_text(data).encode())[0][1]
    return list(model.iter("mxCell"))


def _vertices(data: bytes | str) -> list[ElementTree.Element]:
    return [cell for cell in _cells(data) if cell.get("vertex") == "1"]


def _flow() -> tuple[svg.Document, svg.Element, svg.Element]:
    doc = svg.Document(200, 80)
    start = doc.rect(10, 20, 50, 40, rx=6, fill="#dae8fc", stroke="#6c8ebf")
    assert start.bbox is not None
    end = doc.ellipse(start.bbox.right + 100, 40, 25, 20, fill="#d5e8d4", stroke="#82b366")
    return doc, start, end


class TestImport:
    def test_shapes_labels_and_connectors(self) -> None:
        doc = _quiet_open(SAMPLE)
        kinds = [type(element).__name__ for element in doc]
        assert kinds[:5] == ["Group", "Group", "Connector", "Group", "Connector"]
        start = _at(doc, 0)
        assert _at(start, 0).tag == "ellipse" and str(_at(start, 0).get("fill")) == "#d5e8d4"
        assert _at(start, 1).characters == "Start" and _at(start, 1).get("text-anchor") == "middle"
        assert doc[2].kind == "elbow" and doc[2].source is _at(start, 0)
        assert _at(doc, 1, 0).tag == "path" and _at(doc, 1, 1).characters == "Ready?"

    def test_edge_styles_markers_and_labels(self) -> None:
        doc = _quiet_open(SAMPLE)
        dashed = doc[4]
        assert dashed.kind == "straight" and dashed.get("stroke-dasharray") == "3 3"
        assert str(dashed.get("stroke")) == "#b85450" and dashed.get("marker-end") is not None
        labels = [element.characters for element in doc.root.iter() if element.tag == "text"]
        assert "yes" in labels and "later" in labels

    def test_groups_waypoints_and_text_cells(self) -> None:
        doc = _quiet_open(SAMPLE)
        group = next(element for element in doc if type(element).__name__ == "Group" and len(element) == 2
                     and all(type(child).__name__ == "Group" for child in element))
        a, b = group
        assert _at(a, 0).tag == "rect" and _number(_at(a, 0).get("rx")) == pytest.approx(9.0)
        assert str(_at(b, 0).get("fill")).startswith("url(#linearGradient")
        route = next(element for element in doc if type(element).__name__ == "Path")
        assert str(route.get("d")).count("L") == 2
        note = [element.characters for element in doc.root.iter() if element.tag == "text"]
        assert ["A note", "on two lines"] == [line for line in note if line in ("A note", "on two lines")]

    def test_links_rotation_and_unknown_shapes(self) -> None:
        with pytest.warns(ExportLossWarning, match="draw.io shape drawn as its box"):
            doc = svg.Document.open(SAMPLE)
        link = next(element for element in doc if element.tag == "a")
        assert str(link.get("xlink:href")) == "https://example.com/docs" and "rotate(15" in str(_at(link, 0).get("transform"))

    def test_pages_and_compressed_pages(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ExportLossWarning)
            pages = svg.Document.open_all(SAMPLE)
        assert len(pages) == 2 and _at(pages[1], 0, 1).characters == "Second"
        with pytest.raises(ValueError, match="has 2 pages, not a page 5"):
            _quiet_open(SAMPLE, page=5)

    def test_other_apps_diagrams_are_fitted_to_their_drawing(self) -> None:
        doc = _quiet_open(SAMPLE)
        assert _number(doc.root.get("width")) < 850

    def test_renders(self) -> None:
        assert _quiet_open(SAMPLE).rasterize(background="white")[..., :3].min() < 0.3


class TestExport:
    def test_rectangles_and_ellipses_stay_native(self) -> None:
        doc, _, _ = _flow()
        styles = [parse_style(cell.get("style")) for cell in _vertices(doc.export("drawio"))]
        assert styles[0]["rounded"] == "1" and styles[0]["arcSize"] == "12" and styles[0]["fillColor"] == "#dae8fc"
        assert "ellipse" in styles[1] and styles[1]["strokeColor"] == "#82b366"

    def test_other_outlines_become_stencils_that_keep_their_curves(self) -> None:
        doc = svg.Document(60, 40)
        doc.path("M5 35 C5 5 55 5 55 35 Z", fill="orange", stroke="black")
        style = parse_style(_vertices(doc.export("drawio"))[0].get("style"))
        assert style["shape"].startswith("stencil(") and "<curve " in decompress(style["shape"][8:-1])

    def test_open_lines_become_lines(self) -> None:
        doc = svg.Document(60, 40)
        doc.polyline([(5, 5), (30, 35), (55, 5)], fill="none", stroke="navy", stroke_width=2)
        cell = next(cell for cell in _cells(doc.export("drawio")) if cell.get("edge") == "1")
        points = cell.find("mxGeometry/Array")
        assert points is not None
        assert parse_style(cell.get("style"))["endArrow"] == "none" and len(points) == 1

    def test_connectors_become_glued_edges_with_arrowheads(self) -> None:
        doc, start, end = _flow()
        doc.line(start, end, stroke="black", marker_end="arrow")
        cells = _cells(doc.export("drawio"))
        edge = next(cell for cell in cells if cell.get("edge") == "1")
        ids = [cell.get("id") for cell in cells if cell.get("vertex") == "1"]
        assert (edge.get("source"), edge.get("target")) == (ids[0], ids[1])
        assert parse_style(edge.get("style"))["endArrow"] == "block"

    def test_elbow_connectors_keep_their_route(self) -> None:
        doc, start, end = _flow()
        doc.path(start, end, kind="elbow", start="bottom", end="top", stroke="black")
        edge = next(cell for cell in _cells(doc.export("drawio")) if cell.get("edge") == "1")
        style = parse_style(edge.get("style"))
        assert style["edgeStyle"] == "orthogonalEdgeStyle" and (style["exitX"], style["exitY"]) == ("0.5", "1")
        back = svg.Document.from_string(doc.export("drawio"))
        wire = next(element for element in back if type(element).__name__ == "Connector")
        assert wire.kind == "elbow" and str(wire.d) == str(doc[-1].d)

    def test_centered_text_becomes_the_shape_label(self) -> None:
        doc = svg.Document(120, 60)
        box = doc.rect(10, 10, 60, 40, fill="gold")
        assert box.bbox is not None
        doc.text("Go", x=box.bbox.center[0], y=34, font_size=12, text_anchor="middle")
        doc.text("aside", x=80, y=34, font_size=12)
        cells = _vertices(doc.export("drawio"))
        assert [cell.get("value") for cell in cells] == ["Go", "aside"]

    def test_free_text_keeps_its_baseline(self) -> None:
        doc = svg.Document(100, 40)
        doc.text("Hi", x=10, y=30, font_size=20, fill="crimson", font_weight="bold")
        cell = _vertices(doc.export("drawio"))[0]
        style = parse_style(cell.get("style"))
        assert style["fontColor"] == "#dc143c" and style["fontStyle"] == "1"
        back = svg.Document.from_string(doc.export("drawio"))
        text = next(element for element in back.root.iter() if element.tag == "text")
        assert (_number(text.get("x")), _number(text.get("y"))) == (10.0, 30.0)

    def test_groups_layers_and_links(self) -> None:
        doc = svg.Document(100, 60)
        layer = doc.add(svg.Layer(label="Shapes", locked=True))
        pair = layer.add(svg.Group())
        pair.rect(10, 10, 20, 20, fill="red")
        pair.rect(40, 10, 20, 20, fill="blue")
        doc.add(svg.A(svg.Rect(10, 40, 50, 10, fill="green"), href="https://example.com"))
        text = _text(doc.export("drawio"))
        cells = _cells(text)
        layers = [cell for cell in cells if cell.get("parent") == "0"]
        group = next(cell for cell in cells if cell.get("style") == "group;")
        members = [cell for cell in cells if cell.get("parent") == group.get("id")]
        assert layers[0].get("value") == "Shapes" and layers[0].get("style") == "locked=1;"
        geometry = members[1].find("mxGeometry")
        assert geometry is not None
        assert len(members) == 2 and geometry.get("x") == "30"
        assert 'link="https://example.com"' in text

    def test_images_are_embedded(self) -> None:
        doc = svg.Document(40, 40)
        doc.add(svg.Image(np.zeros((4, 4, 3)), 5, 5, 30, 30))
        style = parse_style(_vertices(doc.export("drawio"))[0].get("style"))
        assert style["shape"] == "image" and style["image"].startswith("data:image/png,iVBOR")

    def test_pages_and_compression(self) -> None:
        one, two = svg.Document(20, 20), svg.Document(30, 30)
        one.accessible_title("First")
        one.rect(0, 0, 10, 10)
        two.circle(15, 15, 5)
        text = _text(svg.formats.get("drawio").write([one, two], compressed=True))
        names = [name for name, _ in diagram_models(text.encode())]
        assert names == ["First", "Page-2"] and "<mxGraphModel" not in text
        back = svg.Document.from_string(text, "drawio", page=None)
        assert len(back) == 2
        again = _text(svg.formats.get("drawio").write(back))
        assert [name for name, _ in diagram_models(again.encode())] == ["First", "Page-2"]

    def test_round_trip_looks_the_same(self) -> None:
        doc, start, end = _flow()
        doc.line(start, end, stroke="black", stroke_width=2)
        doc.path("M20 70 Q60 50 100 70", fill="none", stroke="purple", stroke_width=3)
        back = svg.Document.from_string(doc.export("drawio"))
        before, after = doc.rasterize(), back.rasterize()
        assert before.shape == after.shape and np.abs(before - after).mean() < 0.01

    def test_a_connector_label_is_its_edge_label_both_ways(self) -> None:
        doc, start, end = _flow()
        wire = doc.line(start, end, stroke="black", marker_end="arrow", label=svg.Text("yes", font_size=11))
        edge = next(cell for cell in _cells(doc.export("drawio")) if cell.get("edge") == "1")
        style = parse_style(edge.get("style"))
        assert edge.get("value") == "yes" and style["fontSize"] == "11" and style["labelBackgroundColor"] == "none"
        assert not [cell for cell in _vertices(doc.export("drawio")) if cell.get("value") == "yes"]
        back = svg.Document.from_string(doc.export("drawio"))
        [read] = [element for element in back if isinstance(element, svg.Connector)]
        assert read.label is not None and read.label.text_content == "yes"
        assert wire.label is not None and read.label.bbox is not None and wire.label.bbox is not None
        assert read.label.bbox.center.x == pytest.approx(wire.label.bbox.center.x, abs=0.5)
        assert np.abs(doc.rasterize() - back.rasterize()).mean() < 0.01

    def test_element_ids_are_the_cell_ids_both_ways(self) -> None:
        doc, start, end = _flow()
        start.id, end.id = "ask", "done"
        doc.line(start, end, stroke="black", id="go")
        cells = {cell.get("id"): cell for cell in _cells(doc.export("drawio"))}
        assert (cells["go"].get("source"), cells["go"].get("target")) == ("ask", "done")
        back = svg.Document.from_string(doc.export("drawio"))
        wire = back.get_element_by_id("go")
        assert isinstance(wire, svg.Connector) and wire.source is back.get_element_by_id("ask") and wire.target is back.get_element_by_id("done")
        assert all(not str(element.id or "").startswith("svgw-") for element in back.root.iter())

    def test_diamonds_are_rhombuses_and_rings_keep_their_holes(self) -> None:
        doc = svg.Document(120, 60)
        doc.polygon([(30, 5), (55, 30), (30, 55), (5, 30)], fill="gold", stroke="black")
        doc.path("M70 30 a20 20 0 1 0 40 0 a20 20 0 1 0 -40 0 Z M80 30 a10 10 0 1 0 20 0 a10 10 0 1 0 -20 0 Z",
                 fill="teal", fill_rule="evenodd")
        with warnings.catch_warnings():
            warnings.simplefilter("error", ExportLossWarning)
            text = doc.export("drawio")
        styles = [parse_style(cell.get("style")) for cell in _vertices(text)]
        assert "rhombus" in styles[0] and styles[1]["shape"].startswith("stencil(")
        back = svg.Document.from_string(text)
        assert np.abs(doc.rasterize(background="white") - back.rasterize(background="white")).mean() < 0.01


class TestContainers:
    def test_drawio_svg_is_an_svg_that_carries_the_diagram(self, tmp_path) -> None:
        doc, _, _ = _flow()
        path = doc.save(tmp_path / "flow.drawio.svg")
        markup = path.read_text(encoding="utf-8")
        assert markup.startswith("<?xml") and ' content="&lt;mxfile' in markup
        assert _detected(path.read_bytes()) == "svg"
        back = svg.Document.open(path)
        assert [element.tag for element in back] == ["rect", "ellipse"]

    def test_drawio_png_is_a_png_that_carries_the_diagram(self, tmp_path) -> None:
        doc, _, _ = _flow()
        path = doc.save(tmp_path / "flow.drawio.png")
        assert path.read_bytes().startswith(b"\x89PNG") and b"tEXtmxfile\x00%3Cmxfile" in path.read_bytes()
        assert [element.tag for element in svg.Document.open(path)] == ["rect", "ellipse"]

    def test_clipboard_text_reads_back(self) -> None:
        from svgwriter.formats.export._drawio._codec import clipboard_text
        from svgwriter.formats.export._drawio._write import drawio_model

        doc, _, _ = _flow()
        text = clipboard_text(drawio_model(doc))
        assert text.startswith("%3CmxGraphModel%3E") and urllib.parse.unquote(text).startswith("<mxGraphModel>")
        assert _detected(text.encode()) == "drawio"
        assert len(svg.Document.from_string(text.encode())) == 2

    def test_compression_matches_drawio(self) -> None:
        assert decompress(compress("<a b='ü'/>")) == "<a b='ü'/>"

    def test_bad_input(self) -> None:
        with pytest.raises(ValueError, match="not a draw.io diagram"):
            svg.formats.get("drawio").read(b"<svg/>")
        with pytest.raises(ValueError, match="no draw.io diagram"):
            svg.formats.get("drawio").read(svg.Document(4, 4).export("png"))
