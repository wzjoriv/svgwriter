from __future__ import annotations

import io

import pytest

import svgwriter as svg


def _box(element: svg.Element | None) -> svg.BBox:
    assert isinstance(element, svg.types.Drawable)
    box = element.bbox
    assert not box.empty
    return box


@pytest.fixture
def doc() -> svg.Document:
    return svg.Document(200, 100)


class TestConnector:
    def test_straight_runs_edge_to_edge(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.line(a, b, stroke="black")
        assert str(wire.d) == "M20 10 L100 10"
        assert wire.get("inkscape:connector-type") == "polyline" and wire.get("inkscape:connection-end") == f"#{b.id}"

    def test_elbow_and_kind_change(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(10, 80, 20, 20)
        wire = doc.path(a, b, kind="elbow")
        assert str(wire.d) == "M10 20 V50 H20 V80" and wire.get("inkscape:connector-type") == "orthogonal"
        wire.kind = "straight"
        assert wire.kind == "straight" and str(wire.d).startswith("M")
        with pytest.raises(ValueError, match="elbow"):
            wire.kind = "wavy"  # type: ignore[assignment]

    def test_ends_reassign_and_redraw(self, doc: svg.Document) -> None:
        a, b, c = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20), doc.rect(100, 60, 20, 20)
        wire = doc.line(a, b)
        wire.target = c
        assert wire.target is c and str(wire.d) != "M20 10 L100 10"
        before = str(wire.d)
        c.translate(50, 0)
        wire.redraw()
        assert str(wire.d) != before

    def test_reads_back_as_connector(self, doc: svg.Document) -> None:
        a, b = doc.circle(10, 10, 5), doc.circle(90, 10, 5)
        doc.line(a, b)
        again = svg.Document.from_string(doc.to_string())
        wire = again[2]
        assert isinstance(wire, svg.Connector) and wire.source.id == a.id and wire.target.id == b.id

    def test_end_added_later_keeps_its_own_id(self, doc: svg.Document) -> None:
        a, b = doc.add(svg.Rect(0, 0, 20, 20)), svg.Rect(100, 0, 20, 20)
        wire = doc.line(a, b)
        doc.add(b)
        assert a.id != b.id and wire.get("inkscape:connection-end") == f"#{b.id}"
        assert wire.source is a and wire.target is b
        loose = svg.Rect(100, 60, 20, 20)
        wire.target = loose
        doc.add(loose)
        assert wire.target is loose and loose.id not in (a.id, b.id)

    def test_detach(self, doc: svg.Document) -> None:
        wire = doc.line(doc.circle(10, 10, 5), doc.circle(90, 10, 5), stroke="red")
        plain = wire.detach()
        assert type(plain) is svg.Path and plain.get("stroke") == "red"
        assert not any(name.startswith("inkscape:conn") for name in plain.attributes)

    def test_pptx_native_connector(self, doc: svg.Document) -> None:
        pptx = pytest.importorskip("pptx")
        a, b = doc.rect(10, 10, 40, 30, fill="red"), doc.circle(150, 70, 20, fill="blue")
        doc.path(a, b, kind="elbow", stroke="black", stroke_width=2)
        doc.line(a, b, stroke="black", marker_end="url(#none)")
        slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]
        xml = slide.shapes._spTree.xml
        assert xml.count("<p:cxnSp>") == 1 and "<a:stCxn" in xml and "<a:endCxn" in xml
        assert 'prst="bentConnector3"' in xml


class TestJoining:
    def test_line_and_path_join_elements(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 60, 20, 20)
        straight, elbow = doc.line(a, b), doc.path(a, b)
        assert isinstance(straight, svg.Connector) and straight.kind == "straight"
        assert isinstance(elbow, svg.Connector) and elbow.kind == "elbow"
        assert isinstance(doc.line(0, 0, 10, 10), svg.Line) and isinstance(doc.path("M0 0 H5"), svg.Path)

    def test_line_refuses_other_kinds(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        with pytest.raises(TypeError, match="path"):
            doc.line(a, b, kind="elbow")  # type: ignore[call-overload]
        with pytest.raises(TypeError, match="positional"):
            doc.line(a, b, 5)  # type: ignore[call-overload]

    @pytest.mark.parametrize(("start", "end", "expected"), [
        ("right", "left", "M20 10 H60 V70 H100"),
        ("bottom", "top", "M10 20 V40 H110 V60"),
        ("right", "top", "M20 10 H110 V60"),
        ("bottom", "left", "M10 20 V70 H100"),
        ("left", "left", "M0 10 H-16 V70 H100"),
    ])
    def test_elbow_ports(self, doc: svg.Document, start: str, end: str, expected: str) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 60, 20, 20)
        assert str(doc.path(a, b, start=start, end=end).d) == expected

    def test_curved_leaves_each_end_straight_out(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.path(a, b, kind="curved")
        assert str(wire.d) == "M20 10 C60 10 60 10 100 10" and wire.kind == "curved"
        assert wire.get("inkscape:connector-curvature") == 1
        again = svg.Document.from_string(doc.to_string())[2]
        assert again.kind == "curved"

    def test_unknown_end_name(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        with pytest.raises(ValueError, match="top_left"):
            doc.line(a, b, start="upper")

    def test_meets_round_and_pointed_outlines(self, doc: svg.Document) -> None:
        box = doc.rect(0, 0, 20, 20)
        ring = doc.circle(100, 60, 10)
        diamond = doc.polygon([(150, 0), (170, 20), (150, 40), (130, 20)])
        x, y = doc.line(box, ring).d.nodes[-1]
        assert abs(((x - 100) ** 2 + (y - 60) ** 2) ** 0.5 - 10) < 0.05
        x, y = doc.line(box, diamond).d.nodes[-1]
        assert abs(x - 150) / 20 + abs(y - 20) / 20 == pytest.approx(1, abs=0.01)

    def test_label_sits_beside_the_middle_and_follows(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.line(a, b, label="yes")
        label = wire.label
        assert label is not None and label.parent is doc.root and doc.root.children.index(label) == 3
        assert _box(label).center.x == pytest.approx(60, abs=0.01) and _box(label).bottom == pytest.approx(6)
        b.translate(0, 100)
        doc.to_string()
        assert _box(label).left > 20 and _box(label).center.y > 20
        wire.label = None
        assert label.parent is None and wire.label is None

    def test_label_on_a_vertical_line_sits_to_the_right(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(0, 80, 20, 20)
        label = doc.line(a, b, label=svg.Text("no", font_size=10)).label
        assert label is not None and _box(label).left == pytest.approx(14)

    def test_a_copy_keeps_the_label_it_copied_and_leaves_the_original_alone(self, doc: svg.Document) -> None:
        wire = doc.line(doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20), label="yes")
        copy = doc.clone()
        [copied] = [e for e in copy.root.iter() if isinstance(e, svg.Connector)]
        assert copied.label is not None and copied.label.root is copy.root and copied.label is not wire.label
        copied.label = "no"
        assert wire.label is not None and wire.label.parent is doc.root and wire.label.text_content == "yes"
        assert wire.clone().label is None

    def test_a_connector_is_a_line_left_unfilled(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(80, 80, 20, 20)
        assert doc.path(a, b, kind="elbow").get("fill") == "none"
        assert doc.line(a, b, fill="red").get("fill") == "red"


class TestFollowing:
    def test_follows_on_save_measure_and_read(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.line(a, b)
        b.translate(0, 40)
        assert _box(wire).bottom > 20
        a.translate(10, 0)
        assert str(wire.d).startswith("M30")
        b.x = 150
        assert "L150" in doc.to_string()

    def test_nothing_redrawn_when_nothing_moved(self, doc: svg.Document, monkeypatch: pytest.MonkeyPatch) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.line(a, b)
        doc.to_string()
        calls: list[int] = []
        monkeypatch.setattr(svg.Connector, "_follow_redo", lambda self: calls.append(1))
        doc.circle(50, 50, 5)
        doc.to_string()
        assert calls == []
        b.translate(1, 0)
        doc.to_string()
        assert calls == [1] and wire is not None

    def test_settling_one_document_leaves_another_alone(self, doc: svg.Document,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
        other = svg.Document(200, 100)
        c, d = other.rect(0, 0, 20, 20), other.rect(100, 0, 20, 20)
        far = other.line(c, d)
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        near = doc.line(a, b)
        redrawn: list[svg.Element] = []
        redo = svg.Connector._follow_redo
        monkeypatch.setattr(svg.Connector, "_follow_redo", lambda self: (redrawn.append(self), redo(self))[1])
        d.translate(0, 40)
        b.translate(20, 0)
        svg.ops.settle(doc.root)
        assert redrawn == [near] and str(near.d) == "M20 10 L120 10"
        doc.to_string()
        assert redrawn == [near]
        other.to_string()
        assert redrawn == [near, far] and str(far.d) == "M20 14 L100 46"

    def test_follows_again_after_a_pass_over_its_document(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.line(a, b)
        svg.ops.settle(doc.root)
        b.translate(20, 0)
        svg.ops.settle(doc.root)
        assert str(wire.d) == "M20 10 L120 10"
        late = doc.line(b, a)
        b.translate(20, 0)
        assert str(late.d).startswith("M140") and "L140" in doc.to_string()

    def test_follows_ends_in_moved_groups(self, doc: svg.Document) -> None:
        group = doc.add(svg.Group())
        a, b = doc.rect(0, 0, 20, 20), group.rect(100, 0, 20, 20)
        wire = doc.line(a, b)
        group.translate(0, 50)
        x, y = wire.d.nodes[-1]
        assert y > 50

    def test_ends_inside_layouts(self, doc: svg.Document) -> None:
        a, b = svg.rect(0, 0, 20, 20), svg.rect(0, 0, 20, 20)
        row = doc.add(svg.HStack(a, b, gap=50))
        wire = doc.line(a, b)
        assert str(wire.d) == "M20 10 L70 10"
        row.gap = 80
        doc.to_string()
        assert str(wire.d) == "M20 10 L100 10"

    def test_removed_end_warns_once(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        wire = doc.line(a, b)
        before = str(wire.d)
        doc.remove(b)
        with pytest.warns(svg.errors.FollowWarning, match="no longer"):
            doc.to_string()
        a.translate(5, 0)
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            doc.to_string()
        assert str(wire.d) == before

    def test_loose_connector_outside_a_document_stays_quiet(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        svg.Connector(a, b)
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            doc.to_string()


class TestRemovedShortcut:
    def test_names_line_and_path(self, doc: svg.Document) -> None:
        a, b = doc.rect(0, 0, 20, 20), doc.rect(100, 0, 20, 20)
        with pytest.raises(AttributeError, match=r"doc\.line\(a, b\).*doc\.path\(a, b, kind="):
            doc.connector(a, b)  # type: ignore[attr-defined]
        with pytest.raises(AttributeError, match=r"\.line\(a, b\)"):
            doc.group().connector(a, b)  # type: ignore[attr-defined]
        assert isinstance(doc.line(a, b), svg.Connector) and isinstance(doc.path(a, b, kind="curved"), svg.Connector)
