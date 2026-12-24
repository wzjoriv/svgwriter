from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning

SAMPLE = Path(__file__).parent.parent / "data" / "sample.excalidraw"


def scene() -> svg.Document:
    return svg.Document.open(SAMPLE)


class TestImport:
    def test_elements_map_to_native_svg(self) -> None:
        doc = scene()
        assert [e.tag for e in doc] == ["rect", "g", "path", "path", "g", "image"]
        rect = doc[0]
        assert rect.get("rx") == 15 and str(rect.get("fill")) == "#a5d8ff"

    def test_groups_dashes_rotation(self) -> None:
        group = scene()[1]
        ellipse, diamond = list(group)
        assert group.id == "g1" and ellipse.get("stroke-dasharray") == "8 10"
        assert diamond.tag == "polygon" and not diamond.matrix.is_identity

    def test_arrow_text_and_image(self) -> None:
        doc = scene()
        arrow = doc[2]
        head = arrow.get("marker-end")
        assert str(arrow.get("stroke")) == "#e03131" and str(arrow.get("d")).count("L") == 2
        assert head is not None and head.element.get("orient") == "auto-start-reverse"
        text = doc[4]
        assert [t.characters for t in text] == ["Hello", "Excalidraw"] and "Virgil" in str(text[0].get("font-family"))
        image = doc[5]
        assert image.shape == (4, 4) and image.get("opacity") == 0.6
        assert np.allclose(image.to_array()[0, 0], (1, 0.5, 0), atol=0.01)

    def test_deleted_skipped_and_bad_input(self) -> None:
        assert all(e.get("width") != 5 for e in scene())
        with pytest.raises(ValueError, match="not an Excalidraw scene"):
            svg.formats.reader(".excalidraw").read(b'{"type": "other"}')

    def test_renders(self) -> None:
        assert scene().rasterize(background="white")[..., :3].min() < 0.2


class TestExport:
    def test_round_trip_through_excalidraw(self, tmp_path) -> None:
        doc = svg.Document(100, 50)
        doc.rect(10, 10, 30, 20, fill="#ff0000", stroke="#000000")
        doc.circle(70, 25, 15, fill="none", stroke="#0000ff", stroke_dasharray="4 2")
        doc.save(tmp_path / "x.excalidraw")
        data = json.loads((tmp_path / "x.excalidraw").read_text())
        assert data["type"] == "excalidraw" and len(data["elements"]) == 2
        rect, circle = data["elements"]
        assert rect["backgroundColor"] == "#ff0000" and circle["strokeStyle"] == "dashed"
        back = svg.Document.open(tmp_path / "x.excalidraw")
        assert back[0].exact_bbox == pytest.approx((10, 10, 30, 20), abs=0.01)


def test_transparent_stroke_reads_as_none():
    import json

    from svgwriter.formats.export._scene._read import read_excalidraw

    scene = {"type": "excalidraw", "elements": [{"type": "rectangle", "x": 0, "y": 0, "width": 4, "height": 4,
                                                 "strokeColor": "transparent", "backgroundColor": "#ff0000"}]}
    rect = read_excalidraw(json.dumps(scene))[0]
    assert rect.get("stroke") == "none" and rect.get("fill") == "#ff0000"


FLOW = Path(__file__).parent.parent / "data" / "flow.excalidraw"


def _read(path: Path) -> svg.Document:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        return svg.Document.open(path)


def _diagram() -> tuple[svg.Document, svg.Element, svg.Element]:
    doc = svg.Document(240, 120)
    start = doc.rect(10, 30, 70, 40, rx=6, fill="#a5d8ff", stroke="#1e1e1e", id="start")
    doc.text("Ask", x=45, y=55, font_size=14, text_anchor="middle")
    done = doc.ellipse(190, 50, 40, 22, fill="#b2f2bb", stroke="#1e1e1e", id="done")
    doc.polygon([(120, 80), (140, 100), (120, 120), (100, 100)], fill="#ffec99", stroke="black")
    return doc, start, done


class TestBindings:
    def test_bound_arrows_become_connectors_with_their_labels(self) -> None:
        doc = _read(FLOW)
        wire = doc.get_element_by_id("Arr0w_1")
        assert isinstance(wire, svg.Connector) and wire.kind == "straight"
        assert wire.source is doc.get_element_by_id("B0xA_1") and wire.target is doc.get_element_by_id("B0xB_2")
        assert wire.label is not None and wire.label.text_content == "go"
        assert wire.get("marker-end") is not None and wire.get("marker-start") is None

    def test_frames_clip_their_elements_and_keep_their_name(self) -> None:
        doc = _read(FLOW)
        frame = doc.get_element_by_id("Fr4m3xYz")
        assert frame is not None and frame.label == "Login flow" and frame.get("clip-path") is not None
        box = doc.get_element_by_id("B0xA_1")
        assert box is not None and box.parent is frame

    def test_curves_crow_feet_and_embeds(self) -> None:
        with pytest.warns(ExportLossWarning, match=r"reading excalidraw: 1 Excalidraw embed drawn as its box"):
            doc = svg.Document.open(FLOW)
        curvy, crow, embed = (doc.get_element_by_id(name) for name in ("Curvy_1", "Crow_1", "Emb_1"))
        assert curvy is not None and crow is not None and embed is not None and embed.parent is not None
        assert "C" in str(curvy.get("d"))
        end, start = crow.get("marker-end"), crow.get("marker-start")
        assert end is not None and start is not None
        assert len(end.element) == 3 and start.element[0].tag == "rect"
        assert embed.parent.tag == "a"


class TestNativeExport:
    def test_shapes_arrows_and_labels_are_native(self) -> None:
        doc, start, done = _diagram()
        doc.line(start, done, stroke="black", marker_end="arrow", label="yes")
        scene = json.loads(doc.export("excalidraw"))
        kinds = {item["id"]: item for item in scene["elements"]}
        assert [item["type"] for item in scene["elements"]] == ["rectangle", "text", "ellipse", "diamond", "arrow", "text"]
        assert kinds["start"]["roundness"] == {"type": 3, "value": 6}
        arrow = next(item for item in scene["elements"] if item["type"] == "arrow")
        assert arrow["startBinding"]["elementId"] == "start" and arrow["endBinding"]["elementId"] == "done"
        assert arrow["endArrowhead"] == "triangle" and {"id": arrow["id"], "type": "arrow"} in kinds["done"]["boundElements"]
        label, ask = scene["elements"][5], scene["elements"][1]
        assert label["containerId"] == arrow["id"] and ask["containerId"] == "start"

    def test_round_trip_keeps_connectors_ids_and_looks(self) -> None:
        doc, start, done = _diagram()
        doc.path(start, done, kind="elbow", stroke="red", marker_end="arrow", label="no")
        with warnings.catch_warnings():
            warnings.simplefilter("error", ExportLossWarning)
            back = svg.Document.from_string(doc.export("excalidraw"), "excalidraw")
        wire = next(e for e in back.root.iter() if isinstance(e, svg.Connector))
        assert wire.kind == "elbow" and wire.source is back.get_element_by_id("start")
        assert wire.label is not None and wire.label.text_content == "no"
        before, after = (d.rasterize(background="white")[..., :3] for d in (doc, back))
        assert np.abs(before - after).mean() < 0.03

    def test_groups_layers_and_locks(self) -> None:
        doc = svg.Document(100, 60)
        layer = doc.add(svg.Layer(label="Shapes", locked=True))
        pair = layer.add(svg.Group(id="pair"))
        pair.rect(10, 10, 20, 20, fill="red")
        pair.rect(40, 10, 20, 20, fill="blue")
        scene = json.loads(doc.export("excalidraw"))
        assert all(item["groupIds"] == ["pair"] and item["locked"] for item in scene["elements"])
        assert scene["elements"][0]["customData"] == {"svgwriter": {"layer": "Shapes"}}
        back = svg.Document.from_string(doc.export("excalidraw"), "excalidraw")
        read = back[0]
        assert isinstance(read, svg.Layer) and read.label == "Shapes" and read.locked and read[0].id == "pair"

    def test_what_excalidraw_cannot_draw_is_reported(self) -> None:
        doc = svg.Document(100, 60)
        doc.path("M10 30 a20 20 0 1 0 40 0 a20 20 0 1 0 -40 0 Z M20 30 a10 10 0 1 0 20 0 a10 10 0 1 0 -20 0 Z",
                 fill="teal", fill_rule="evenodd")
        doc.path("M60 10 L95 10", stroke="black", stroke_dasharray="3 1 1 1")
        doc.text("Bold", x=60, y=40, font_weight="bold")
        with pytest.warns(ExportLossWarning) as caught:
            doc.export("excalidraw")
        message = str(caught[0].message)
        assert "shape with holes drawn filled whole" in message and "dash pattern drawn as Excalidraw's own" in message
        assert "bold or italic text drawn regular" in message
