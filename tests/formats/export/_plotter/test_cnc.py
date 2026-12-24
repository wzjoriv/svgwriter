from __future__ import annotations

import math

import pytest

import svgwriter as svg
from svgwriter._internal._flat._flatten import polylines
from svgwriter.formats.export._plotter._constants import MM_PER_USER_UNIT
from svgwriter.model.pathdata import PathData


def drawing() -> svg.Document:
    doc = svg.Document(96, 96)
    doc.rect(0, 0, 96, 48, fill="none", stroke="red")
    doc.circle(48, 72, 20, fill="blue")
    return doc


def test_polylines_flatten_within_tolerance() -> None:
    (points, closed), = polylines(PathData("M0 0 C0 100 100 100 100 0 Z"), 0.1)
    assert closed and points[0] == points[-1] and len(points) > 10
    coarse, = polylines(PathData("M0 0 C0 100 100 100 100 0"), 10)
    assert len(coarse[0]) < len(points)


def test_dxf_reads_back_with_ezdxf(tmp_path) -> None:
    ezdxf = pytest.importorskip("ezdxf")
    drawing().save(tmp_path / "x.dxf")
    entities = list(ezdxf.readfile(tmp_path / "x.dxf").modelspace())
    assert len(entities) == 2 and {e.dxf.layer for e in entities} == {"FF0000", "0000FF"}
    rect = next(e for e in entities if e.dxf.layer == "FF0000")
    xs = [v.dxf.location.x for v in rect.vertices]
    ys = [v.dxf.location.y for v in rect.vertices]
    assert rect.is_closed and max(xs) == pytest.approx(25.4) and min(ys) == pytest.approx(12.7)


def test_hpgl_pens_and_units() -> None:
    text = drawing().export("hpgl")
    assert text.startswith("IN;") and "SP1;PU0,1016;" in text and "SP2;" in text and text.rstrip().endswith("PU;SP0;")


def test_gcode_mill_and_laser() -> None:
    mill = drawing().export("gcode", feed=500)
    assert mill.startswith("G21") and "G1 Z-0.5 F500" in mill and "G0 Z2" in mill and mill.rstrip().endswith("M2")
    laser = drawing().export("gcode", mode="laser", power=300)
    assert "M3 S300" in laser and "M5" in laser and "Z" not in laser.replace("G21", "")
    first = next(line for line in mill.splitlines() if line.startswith("G0 X"))
    assert first == f"G0 X0 Y{48 * MM_PER_USER_UNIT * 2:.4f}".rstrip("0").rstrip(".")


def test_extension_lookup() -> None:
    assert {svg.formats.writer(f"a{e}").name for e in (".dxf", ".plt", ".nc", ".gcode")} == {"dxf", "hpgl", "gcode"}


def test_matplotlib_figures_can_be_added() -> None:
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(2, 1))
    ax.plot([0, 1], [0, 1])
    doc = svg.Document(400, 200)
    group = doc.add(fig).translate(10, 10)
    plt.close(fig)
    assert isinstance(group, svg.Group) and group.find(svg.Path) is not None
    assert doc.rasterize()[..., 3].max() == 1.0
    box = doc.content_bbox()
    assert box is not None and math.isfinite(box.width) and box.x == 10


class TestImport:
    @pytest.mark.parametrize("extension", [".dxf", ".plt", ".gcode"])
    def test_round_trip_keeps_geometry(self, tmp_path, extension: str) -> None:
        doc = drawing()
        path = tmp_path / f"x{extension}"
        doc.save(path)
        back = svg.Document.open(path)
        original = doc.content_bbox()
        box = back.content_bbox()
        assert len(back) == 2 and box is not None
        assert box.width == pytest.approx(original.width, abs=1.5) and box.height == pytest.approx(original.height, abs=1.5)

    def test_dxf_colors_from_layers(self, tmp_path) -> None:
        drawing().save(tmp_path / "x.dxf")
        back = svg.Document.open(tmp_path / "x.dxf")
        assert {str(p.get("stroke")) for p in back} == {"#ff0000", "#0000ff"}

    def test_ezdxf_entities(self, tmp_path) -> None:
        ezdxf = pytest.importorskip("ezdxf")
        dxf = ezdxf.new("R2010")
        msp = dxf.modelspace()
        msp.add_circle((10, 10), 5)
        msp.add_arc((30, 10), 5, 0, 90)
        msp.add_lwpolyline([(0, 0, 0, 0, 1.0), (10, 0)], format="xyseb")
        msp.add_line((0, 20), (40, 20))
        msp.add_ellipse((50, 10), major_axis=(5, 0), ratio=0.5)
        dxf.saveas(tmp_path / "e.dxf")
        back = svg.Document.open(tmp_path / "e.dxf", unit_mm=1.0)
        assert len(back) == 5
        circle = back[0].exact_bbox
        assert circle.width == pytest.approx(10, abs=0.05)
        bulge = back[2].exact_bbox
        assert bulge.height == pytest.approx(5, abs=0.1)

    def test_gcode_arcs_inches_and_laser(self) -> None:
        from svgwriter.formats.export._plotter._cnc_read import read_gcode

        doc = read_gcode("G20\nM3\nG0 X0 Y0\nG1 X1 Y0\nG2 X1 Y-2 I0 J-1\nM5\nG0 X5 Y5\n", unit_mm=1.0)
        (path,) = list(doc)
        box = path.exact_bbox
        assert box.width == pytest.approx(25.4 * 2, abs=0.5) and box.height == pytest.approx(50.8, abs=0.5)

    def test_hpgl_relative_and_pens(self) -> None:
        from svgwriter.formats.export._plotter._cnc_read import read_hpgl

        doc = read_hpgl("IN;SP2;PU0,0;PD400,0;PR0,400;PU;SP5;PA0,0;PD0,800;", unit_mm=1.0)
        assert [str(p.get("stroke")) for p in doc] == ["red", "blue"]
        assert doc[0].exact_bbox == pytest.approx((0, 10, 10, 10))


@pytest.mark.parametrize("fmt", ["dxf", "gcode"])
def test_round_trip_keeps_position_and_page(fmt):
    import svgwriter as svg

    doc = svg.Document(100, 50)
    doc.rect(10, 5, 20, 10, stroke="black", fill="none")
    back = svg.formats.reader(fmt).read(doc.export(fmt).encode())
    box = back[0].bbox
    assert (box.x, box.y, box.width, box.height) == pytest.approx((10, 5, 20, 10), abs=1e-3)
    assert (back.root.view_box.width, back.root.view_box.height) == pytest.approx((100, 50), abs=1e-3)


def test_hpgl_without_page_flips_about_drawing_top():
    import svgwriter as svg

    doc = svg.Document(100, 50)
    doc.rect(10, 5, 20, 10, stroke="black", fill="none")
    written = doc.export("hpgl")
    back = svg.formats.reader("hpgl").read(written.encode())
    assert back[0].bbox.y == pytest.approx(5, abs=0.1) and back.root.get("height") == pytest.approx(50, abs=0.1)
    pageless = "".join(line for line in written.splitlines() if not line.startswith("IP"))
    assert svg.formats.reader("hpgl").read(pageless.encode())[0].bbox.y == pytest.approx(0, abs=1e-3)


def layered() -> svg.Document:
    doc = svg.Document(96, 96)
    doc.rect(0, 0, 10, 10, fill="none", stroke="blue")
    outer = doc.add(svg.Layer(svg.Rect(10, 10, 20, 20, fill="none", stroke="red"), label="Outer", locked=True))
    outer.add(svg.Layer(svg.Circle(50, 50, 10, fill="none", stroke="green"), label="Inner"))
    doc.add(svg.Layer(svg.Rect(60, 60, 10, 10, fill="none", stroke="black"), label="Guides", visible=False))
    doc.add(svg.Layer(label="Spare"))
    return doc


def layer_strokes(doc: svg.Document) -> dict[str | None, list[str]]:
    found: dict[str | None, list[str]] = {}
    for element in doc.root.iter():
        if element.tag == "path":
            owner = element.parent if isinstance(element.parent, svg.Layer) else None
            found.setdefault(owner.label if owner else None, []).append(str(element.get("stroke")))
    return found


class TestLayers:
    def test_dxf_round_trip_keeps_layers(self) -> None:
        back = svg.formats.reader(".dxf").read(layered().export("dxf").encode())
        layers = {layer.label: layer for layer in back.root.iter() if isinstance(layer, svg.Layer)}
        assert list(layers) == ["Outer", "Inner", "Guides", "Spare"]
        assert layers["Inner"].parent is layers["Outer"]
        assert layers["Outer"].locked and layers["Outer"].visible
        assert not layers["Guides"].visible and not layers["Spare"].locked
        assert layer_strokes(back) == {None: ["#0000ff"], "Outer": ["#ff0000"], "Inner": ["#008000"],
                                       "Guides": ["#000000"]}

    def test_dxf_layer_table(self) -> None:
        text = layered().export("dxf")
        table = text[text.index("TABLES"):text.index("ENTITIES")].splitlines()
        assert "Outer$Inner" in table
        hidden = table.index("Guides")
        assert table[hidden + 2] == "1" and table[hidden + 4] == "-7"
        assert table[table.index("Outer") + 2] == "4"

    def test_dxf_layers_read_by_ezdxf(self, tmp_path) -> None:
        ezdxf = pytest.importorskip("ezdxf")
        layered().save(tmp_path / "x.dxf")
        drawing = ezdxf.readfile(tmp_path / "x.dxf")
        guides = drawing.layers.get("Guides")
        assert guides.is_off() and guides.is_frozen() and drawing.layers.get("Outer").is_locked()
        assert {e.dxf.layer for e in drawing.modelspace()} == {"0", "Outer", "Outer$Inner", "Guides"}

    def test_dxf_reads_foreign_layer_names(self) -> None:
        text = "\n".join(["0", "SECTION", "2", "ENTITIES", "0", "LINE", "8", "WALLS", "10", "0", "20", "0",
                          "11", "10", "21", "0", "0", "ENDSEC", "0", "EOF"])
        back = svg.formats.reader(".dxf").read(text.encode())
        assert [layer.label for layer in back.root.iter() if isinstance(layer, svg.Layer)] == ["WALLS"]

    def test_hpgl_pen_per_layer_skips_hidden(self) -> None:
        text = layered().export("hpgl", pens={"Outer/Inner": 5})
        assert [line for line in str(text).splitlines() if "SP" in line] == [
            'CO"0";SP1;', 'CO"Outer";SP2;', 'CO"Outer/Inner";SP5;', "SP0;"]
        assert text.count("PD") == 3

    def test_hpgl_layers_read_back(self) -> None:
        back = svg.formats.reader(".hpgl").read(str(layered().export("hpgl")).encode())
        assert isinstance(back, svg.Document)
        assert [layer.label for layer in back.layers.values()] == ["Outer", "Inner"]
        assert [e.tag for e in back if not isinstance(e, svg.Layer)] == ["path"]

    def test_gcode_pass_per_layer(self) -> None:
        text = layered().export("gcode", feeds={"Outer": 300}, mode="mill")
        lines = text.splitlines()
        assert [line for line in lines if line.startswith("(layer")] == [
            "(layer 0)", "(layer Outer)", "(layer Outer/Inner)"]
        outer = lines[lines.index("(layer Outer)"):lines.index("(layer Outer/Inner)")]
        assert [line.split("F")[1] for line in outer if " F" in line] == ["300"]
        back = svg.formats.reader(".gcode").read(text.encode())
        assert list(layer_strokes(back)) == [None, "Outer", "Inner"]

    def test_laser_power_per_layer(self) -> None:
        text = layered().export("gcode", mode="laser", powers={"Outer": 200})
        assert "M3 S200" in text and "M3 S1000" in text

    @pytest.mark.parametrize("fmt", ["dxf", "hpgl", "gcode"])
    def test_documents_without_layers_unchanged(self, fmt) -> None:
        text = drawing().export(fmt)
        assert "(layer" not in text and "TABLES" not in text


@pytest.mark.parametrize("mode", ["mill", "laser"])
def test_gcode_feed_is_modal(mode):
    doc = svg.Document(10, 10)
    doc.add(svg.Layer(svg.Rect(0, 0, 5, 5, stroke="black", fill="none"), label="Fast"))
    doc.add(svg.Layer(svg.Rect(1, 1, 5, 5, stroke="black", fill="none"), svg.Circle(5, 5, 2, stroke="black", fill="none"),
                      label="Slow"))
    lines = str(doc.export("gcode", mode=mode, feeds={"Slow": 300})).splitlines()
    feeds = [line.split(" F")[1] for line in lines if line.startswith("G1") and " F" in line]
    assert feeds == ["1000", "300"]
    assert sum(line.startswith("G1 X") for line in lines) > 10


class TestDxfEntities:
    def test_circles_dashes_and_text_are_native_for_cad(self, tmp_path) -> None:
        ezdxf = pytest.importorskip("ezdxf")
        doc = svg.Document(100, 60)
        doc.circle(30, 30, 10, fill="none", stroke="black", stroke_dasharray="4 2")
        doc.text("Label", x=50, y=40, font_size=12, fill="red")
        source = doc.export("dxf", text=True)
        assert isinstance(source, str)
        (tmp_path / "x.dxf").write_text(source)
        drawing = ezdxf.readfile(tmp_path / "x.dxf")
        circle, label = list(drawing.modelspace())
        assert circle.dxftype() == "CIRCLE" and circle.dxf.radius == pytest.approx(10 * MM_PER_USER_UNIT, abs=1e-3)
        assert drawing.linetypes.get(circle.dxf.linetype).dxf.description == "Dashed"
        assert label.dxftype() == "TEXT" and label.dxf.text == "Label" and drawing.header["$ACADVER"] == "AC1009"
        back = svg.formats.reader("dxf").read((tmp_path / "x.dxf").read_bytes())
        assert isinstance(back, svg.Document)
        text = next(e for e in back.root.iter() if e.tag == "text")
        assert text.characters == "Label" and float(str(text.get("font-size"))) == pytest.approx(12, abs=0.01)
        dashed = next(e for e in back.root.iter() if e.tag == "path")
        assert [float(v) for v in str(dashed.get("stroke-dasharray")).split()] == pytest.approx([4, 2], abs=0.01)

    def test_text_is_drawn_as_outlines_unless_asked(self) -> None:
        doc = svg.Document(60, 30)
        doc.text("Hi", x=5, y=20, font_size=12)
        assert "TEXT" not in str(doc.export("dxf")).split("ENTITIES")[1]

    def test_blocks_text_splines_fills_and_colors_from_cad(self, tmp_path) -> None:
        ezdxf = pytest.importorskip("ezdxf")
        dxf = ezdxf.new("R2010", setup=True)
        dxf.layers.add("Walls", color=1)
        msp = dxf.modelspace()
        msp.add_line((0, 0), (100, 0), dxfattribs={"layer": "Walls"})
        msp.add_text("Hello", height=5, dxfattribs={"insert": (10, 20), "color": 5, "rotation": 30})
        msp.add_mtext("Line one\\PLine {\\fArial;two}", dxfattribs={"insert": (50, 40), "char_height": 4})
        bolt = dxf.blocks.new("BOLT")
        bolt.add_circle((0, 0), 3)
        msp.add_blockref("BOLT", (80, 20), dxfattribs={"xscale": 2, "yscale": 2})
        msp.add_open_spline([(0, 50), (10, 70), (30, 40), (50, 60)])
        hatch = msp.add_hatch(color=3)
        hatch.paths.add_polyline_path([(60, 60), (90, 60), (90, 80), (60, 80)], is_closed=True)
        msp.add_point((5, 5))
        dxf.saveas(tmp_path / "cad.dxf")
        with pytest.warns(svg.errors.ExportLossWarning, match="reading dxf: 1 DXF entity skipped: POINT"):
            back = svg.Document.open(tmp_path / "cad.dxf", unit_mm=1.0)
        paths = [e for e in back.root.iter() if e.tag == "path"]
        texts = [e for e in back.root.iter() if e.tag == "text"]
        assert str(paths[0].get("stroke")) == "#ff0000" and isinstance(paths[0].parent, svg.Layer)
        assert [t.characters for t in texts] == ["Hello", "Line one", "Line two"]
        assert str(texts[0].get("fill")) == "#0000ff" and "rotate(-30" in str(texts[0].get("transform"))
        bolt_box = paths[1].exact_bbox
        assert bolt_box.width == pytest.approx(12, abs=0.1) and bolt_box.center.x == pytest.approx(80, abs=0.1)
        assert len(paths[2].d.nodes) > 10
        assert str(paths[3].get("fill")) == "#00ff00"
