from __future__ import annotations

import io

import pytest

import svgwriter as svg


@pytest.fixture
def doc() -> svg.Document:
    return svg.Document(200, 100)


class TestConnector:
    def test_straight_runs_edge_to_edge(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.connector(a, b, stroke="black")
        assert str(wire.d) == "M20 10 L100 10"
        assert wire.get("inkscape:connector-type") == "polyline" and wire.get("inkscape:connection-end") == f"#{b.id}"

    def test_elbow_and_kind_change(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(10, 80, 20, 20)
        wire = doc.connector(a, b, kind="elbow")
        assert str(wire.d) == "M10 20 V50 H20 V80" and wire.get("inkscape:connector-type") == "orthogonal"
        wire.kind = "straight"
        assert wire.kind == "straight" and str(wire.d).startswith("M")
        with pytest.raises(ValueError, match="elbow"):
            wire.kind = "curved"  # type: ignore[assignment]

    def test_ends_reassign_and_redraw(self, doc: svg.Document) -> None:
        a, b, c = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20), doc.rect(100, 60, 20, 20)
        wire = doc.connector(a, b)
        wire.end = c
        assert wire.end is c and str(wire.d) != "M20 10 L100 10"
        c.translate(50, 0)
        before = str(wire.d)
        wire.redraw()
        assert str(wire.d) != before

    def test_reads_back_as_connector(self, doc: svg.Document) -> None:
        a, b = doc.circle(10, 10, 5), doc.circle(90, 10, 5)
        doc.connector(a, b)
        again = svg.Document.from_string(doc.to_string())
        wire = again[2]
        assert isinstance(wire, svg.Connector) and wire.start.id == a.id and wire.end.id == b.id

    def test_end_added_later_keeps_its_own_id(self, doc: svg.Document) -> None:
        a, b = doc.add(svg.Rect(0, 0, 20, 20)), svg.Rect(100, 0, 20, 20)
        wire = doc.connector(a, b)
        doc.add(b)
        assert a.id != b.id and wire.get("inkscape:connection-end") == f"#{b.id}"
        assert wire.start is a and wire.end is b
        loose = svg.Rect(100, 60, 20, 20)
        wire.end = loose
        doc.add(loose)
        assert wire.end is loose and loose.id not in (a.id, b.id)

    def test_detach(self, doc: svg.Document) -> None:
        wire = doc.connector(doc.circle(10, 10, 5), doc.circle(90, 10, 5), stroke="red")
        plain = wire.detach()
        assert type(plain) is svg.Path and plain.get("stroke") == "red"
        assert not any(name.startswith("inkscape:conn") for name in plain.attributes)

    def test_pptx_native_connector(self, doc: svg.Document) -> None:
        pptx = pytest.importorskip("pptx")
        a, b = doc.rect(10, 10, 40, 30, fill="red"), doc.circle(150, 70, 20, fill="blue")
        doc.connector(a, b, kind="elbow", stroke="black", stroke_width=2)
        doc.connector(a, b, stroke="black", marker_end="url(#none)")
        slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]
        xml = slide.shapes._spTree.xml
        assert xml.count("<p:cxnSp>") == 1 and "<a:stCxn" in xml and "<a:endCxn" in xml
        assert 'prst="bentConnector3"' in xml
