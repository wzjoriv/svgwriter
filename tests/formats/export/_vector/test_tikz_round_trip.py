"""TikZ written by svgwriter reads back with the same geometry, paint and text, and writes back the same text."""

import shutil
import subprocess
import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._flat._flatten import flatten, polylines, to_cubic

SIZE = (120, 80)
GEOMETRY = 2e-3
STYLE = 1e-3


def _doc() -> svg.Document:
    return svg.Document(*SIZE)


def _round_trip(doc: svg.Document) -> tuple[str, svg.Document]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", svg.errors.ExportLossWarning)
        text = doc.export("tikz")
    return text, svg.Document.from_string(text, "tikz")


def _ops(item) -> list[tuple[str, tuple[float, ...]]]:
    return [(op, tuple(args)) for op, args in to_cubic(item.data)]


def _same_outline(a, b) -> None:
    """The same outline: the same operations, or (for outlines cut by a clip, whose start can move) the same curve."""
    ops_a, ops_b = _ops(a), _ops(b)
    if [op for op, _ in ops_a] == [op for op, _ in ops_b] and all(
            np.allclose(xs, ys, atol=GEOMETRY) for (_, xs), (_, ys) in zip(ops_a, ops_b, strict=True)):
        return
    assert a.source is not None and a.source.get("clip-path") is not None
    points_a, points_b = (np.array([p for points, _ in polylines(item.data, 0.01) for p in points]) for item in (a, b))
    apart = np.linalg.norm(points_a[:, None] - points_b[None], axis=-1)
    assert max(apart.min(axis=0).max(), apart.min(axis=1).max()) < 0.05


def _same_items(original: svg.Document, back: svg.Document) -> None:
    before, after = flatten(original).items, flatten(back).items
    assert len(before) == len(after)
    for a, b in zip(before, after, strict=True):
        _same_outline(a, b)
        assert (a.fill and a.fill.hex) == (b.fill and b.fill.hex)
        assert (a.stroke and a.stroke.hex) == (b.stroke and b.stroke.hex)
        assert a.evenodd == b.evenodd
        assert a.fill_opacity == pytest.approx(b.fill_opacity, abs=STYLE)
        if a.stroke is not None:
            assert a.stroke_opacity == pytest.approx(b.stroke_opacity, abs=STYLE)
            assert a.stroke_width == pytest.approx(b.stroke_width, abs=STYLE)
            assert (a.linecap, a.linejoin) == (b.linecap, b.linejoin)
            if a.linejoin == "miter":
                assert a.miter_limit == pytest.approx(b.miter_limit, abs=STYLE)
            dashes = a.dashes * (2 if len(a.dashes) % 2 else 1)  # an odd SVG pattern repeats to an even one
            assert np.allclose(dashes, b.dashes, atol=STYLE)
            assert a.dash_offset == pytest.approx(b.dash_offset, abs=STYLE)


def _same_texts(original: svg.Document, back: svg.Document) -> None:
    before, after = flatten(original, text=True).texts, flatten(back, text=True).texts
    assert len(before) == len(after)
    for a, b in zip(before, after, strict=True):
        assert a.text == b.text
        assert (a.matrix.e, a.matrix.f) == pytest.approx((b.matrix.e, b.matrix.f), abs=GEOMETRY)
        assert np.allclose([a.matrix.a, a.matrix.b], [b.matrix.a, b.matrix.b], atol=STYLE)
        assert a.size == pytest.approx(b.size, abs=1e-4)
        assert (a.bold, a.italic) == (b.bold, b.italic)
        assert (a.fill and a.fill.hex) == (b.fill and b.fill.hex)
        assert a.opacity == pytest.approx(b.opacity, abs=STYLE)


def _stable(text: str, back: svg.Document) -> None:
    again = back.export("tikz")
    assert svg.Document.from_string(again, "tikz").export("tikz") == again
    assert again == text


def _rect_rounded(doc):
    doc.rect(5, 5, 40, 30, rx=6, fill="teal")


def _circle(doc):
    doc.circle(60, 40, 20, fill="none", stroke="crimson", stroke_width=3)


def _ellipse(doc):
    doc.ellipse(60, 40, 30, 15, fill="gold", stroke="black")


def _line(doc):
    doc.line(0, 0, 100, 70, stroke="blue", stroke_width=4, stroke_linecap="round")


def _polyline(doc):
    doc.polyline([(5, 5), (50, 60), (100, 10)], fill="none", stroke="black", stroke_linejoin="bevel")


def _polygon(doc):
    doc.polygon([(50, 5), (90, 70), (10, 70)], fill="rgb(10,200,30)", stroke="navy", stroke_linejoin="round")


def _path(doc):
    doc.path("M10 10 L40 10 C60 10 60 40 40 40 Q20 60 10 40 A20 15 30 0 1 30 70 Z M70 10 h30 v30 h-30 Z",
             fill="orange", fill_rule="evenodd", stroke="black", stroke_width=1.5)


def _transforms(doc):
    outer = doc.group().translate(20, 10).rotate(20)
    outer.rect(0, 0, 30, 20, fill="red")
    inner = outer.group(transform="matrix(1 0.2 0.1 1 5 5)").scale(1.5, 0.8)
    inner.circle(20, 20, 8, fill="blue")


def _paints(doc):
    doc.rect(5, 5, 30, 30, fill="rgba(255,0,0,0.3)", stroke="#123456", stroke_opacity=0.6, stroke_width=2)
    doc.rect(45, 5, 30, 30, fill="cornflowerblue", opacity=0.5)
    doc.rect(85, 5, 30, 30, fill="none", stroke="purple", stroke_width=3, stroke_miterlimit=2)


def _dashes(doc):
    doc.line(5, 10, 115, 10, stroke="black", stroke_width=2, stroke_dasharray="8 4")
    doc.line(5, 30, 115, 30, stroke="black", stroke_width=2, stroke_dasharray="6 3 2", stroke_dashoffset=5)
    doc.line(5, 50, 115, 50, stroke="green", stroke_width=6, stroke_linecap="square")


def _marker(doc):
    doc.line(10, 40, 100, 40, stroke="black", stroke_width=2, marker_end=svg.markers.arrow())


def _clip(doc):
    doc.rect(0, 0, 120, 80, fill="red", clip_path=svg.ClipPath(svg.circle(50, 40, 20)))


def _ids(doc):
    doc.group(id="layer").rect(10, 10, 30, 30, fill="black", id="box")


SHAPES = [_rect_rounded, _circle, _ellipse, _line, _polyline, _polygon, _path, _transforms, _paints, _dashes,
          _marker, _clip, _ids]


@pytest.mark.parametrize("draw", SHAPES, ids=lambda f: f.__name__.strip("_"))
def test_shapes_read_back_alike(draw):
    doc = _doc()
    draw(doc)
    text, back = _round_trip(doc)
    _same_items(doc, back)
    _stable(text, back)


def _texts(doc):
    doc.text("Hi there", x=10, y=20, font_size=14, font_weight="bold", fill="purple")
    doc.text("mid", x=60, y=40, font_size=12, text_anchor="middle", font_style="italic", font_family="serif")
    doc.text("It & 50% $_#", x=10, y=60, font_size=10, opacity=0.5, font_family="monospace").rotate(30)
    doc.text(svg.TSpan("line one", x=80, dy=0), svg.TSpan("line two", x=80, dy=12), x=80, y=60, font_size=9,
             fill="rgb(0,100,200)")


def test_text_reads_back_alike():
    doc = _doc()
    _texts(doc)
    text, back = _round_trip(doc)
    _same_texts(doc, back)
    assert [t.text for t in flatten(back, text=True).texts][2] == "It & 50% $_#"
    _stable(text, back)


def test_gradients_read_back_as_shadings():
    doc = _doc()
    doc.rect(5, 5, 50, 50, fill=svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(0.5, "gold"), svg.Stop(1, "blue")))
    doc.circle(85, 40, 25, fill=svg.RadialGradient(svg.Stop(0, "white"), svg.Stop(1, "navy")))
    text, back = _round_trip(doc)
    servers = [e.tag for e in back.root.iter() if e.tag.endswith("Gradient")]
    assert servers == ["linearGradient", "radialGradient"]
    _stable(text, back)


def test_millimeter_documents_keep_their_physical_size():
    doc = svg.Document("60mm", "40mm", view_box=(0, 0, 60, 40))
    doc.rect(5, 5, 20, 10, fill="blue", stroke="black", stroke_width=0.5)
    text, back = _round_trip(doc)
    mm = 96 / 25.4
    assert float(back.root.get("width")) == pytest.approx(60 * mm, abs=1e-2)
    _same_items(doc, back)
    _stable(text, back)


def test_view_box_offset_is_kept():
    doc = svg.Document(120, 80, view_box=(-20, -10, 60, 40))
    doc.rect(-10, -5, 20, 10, fill="green")
    text, back = _round_trip(doc)
    assert flatten(back).items[0].data.bbox == flatten(doc).items[0].data.bbox
    _stable(text, back)


@pytest.mark.parametrize(("draw", "loss"), [
    (lambda d: d.group(opacity=0.5).add_all([svg.rect(10, 10, 40, 40, fill="red"),
                                             svg.rect(30, 30, 40, 40, fill="blue")]), "group opacity"),
    (lambda d: d.rect(0, 0, 50, 50, fill=svg.LinearGradient(*(svg.Stop(i / 3, c) for i, c in
                                                             enumerate(["red", "gold", "green", "blue"])))),
     "gradient reduced"),
    (lambda d: d.rect(0, 0, 50, 50, fill="red", filter=svg.filters.drop_shadow()), "filter dropped"),
], ids=["group-opacity", "gradient-stops", "filter"])
def test_what_tikz_cannot_hold_is_reported(draw, loss):
    doc = _doc()
    draw(doc)
    with pytest.warns(svg.errors.ExportLossWarning, match=loss):
        doc.export("tikz")


def test_tex_writes_a_standalone_document_and_tikz_a_snippet(tmp_path):
    doc = _doc()
    doc.rect(10, 10, 20, 20, fill="red")
    doc.save(tmp_path / "a.tikz")
    doc.save(tmp_path / "a.tex")
    snippet, full = (tmp_path / "a.tikz").read_text(), (tmp_path / "a.tex").read_text()
    assert snippet.startswith("\\definecolor") and "documentclass" not in snippet
    assert full.startswith("\\documentclass") and "\\end{document}" in full
    assert "documentclass" in doc.export("tex") and "documentclass" in doc.export("tikz", standalone=True)
    assert "documentclass" not in doc.export("tex", standalone=False)
    for name in ("a.tikz", "a.tex"):
        _same_items(doc, svg.Document.open(tmp_path / name))


def test_combined_drawing_renders_alike():
    doc = _doc()
    for draw in SHAPES:
        draw(doc)
    doc.rect(70, 50, 40, 25, fill=svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue")))
    _texts(doc)
    text, back = _round_trip(doc)
    back.root.set("width", SIZE[0])
    back.root.set("height", SIZE[1])
    original = doc.rasterize(pixels=SIZE, background="white")[..., :3]
    again = back.rasterize(pixels=SIZE, background="white")[..., :3]
    assert np.abs(original - again).mean() < 0.01
    _stable(text, back)


def test_tikz_nodes_on_one_baseline_join_one_text() -> None:
    from svgwriter.formats.export._vector._tikz_read import read_tikz

    doc = svg.Document(300, 40)
    line = doc.text("Hello ", x=10, y=25, font_size=16)
    line.span("Bold", font_weight="bold", fill="red")
    source = doc.export("tikz")
    assert isinstance(source, str)
    (text,) = [e for e in read_tikz(source).root.iter() if isinstance(e, svg.Text)]
    assert text.text_content == "Hello Bold"
    (span,) = [e for e in text.iter() if e.tag == "tspan"]
    assert span.get("font-weight") == "bold" and span.get("fill") == "#ff0000"


def test_tikz_reports_dropped_stop_opacity() -> None:
    doc = svg.Document(40, 20)
    gradient = doc.defs.add(svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue", stop_opacity=0.3), id="g"))
    doc.rect(0, 0, 40, 20, fill=gradient)
    with pytest.warns(svg.errors.ExportLossWarning, match="1 gradient stop opacity dropped"):
        doc.export("tikz")
    opaque = svg.Document(40, 20)
    solid = opaque.defs.add(svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue"), id="g"))
    opaque.rect(0, 0, 40, 20, fill=solid)
    with warnings.catch_warnings():
        warnings.simplefilter("error", svg.errors.ExportLossWarning)
        opaque.export("tikz")


def test_tikz_keeps_a_named_font_in_a_comment_and_reads_it_back() -> None:
    doc = svg.Document(100, 40)
    doc.text("Named", x=5, y=20, font_family="DejaVu Serif, serif", font_weight="bold")
    doc.text("Generic", x=5, y=35, font_family="monospace")
    source = str(doc.export("tikz"))
    named, generic = [line for line in source.splitlines() if "\\node" in line]
    assert named.endswith("{Named};% font-family: DejaVu Serif") and "\\rmfamily\\bfseries" in named
    assert generic.endswith("{Generic};")
    texts = [element for element in svg.Document.from_string(source, "tikz").root.iter() if element.tag == "text"]
    assert [(text.get("font-family"), text.get("font-weight")) for text in texts] == [
        ("DejaVu Serif, serif", "bold"), ("monospace", None)]


@pytest.mark.parametrize("draw", [
    lambda d: d.text("t", x=10, y=40, font_size=30, fill="black", stroke="red"),
    lambda d: d.text("t", x=10, y=40, font_size=30, fill="none", stroke="red"),
    lambda d: d.text("under", x=10, y=40, font_size=20, text_decoration="underline"),
    lambda d: d.text("日本 and Ωμέγα", x=5, y=40, font_size=12),
], ids=["stroked", "outlined", "underlined", "not-latin"])
def test_text_latex_cannot_set_is_drawn_as_its_outlines(draw) -> None:
    doc = _doc()
    draw(doc)
    with warnings.catch_warnings():
        warnings.simplefilter("error", svg.errors.ExportLossWarning)
        source = str(doc.export("tikz"))
    assert "\\node" not in source and "\\path" in source
    back = svg.Document.from_string(source, "tikz")
    back.root.set("width", SIZE[0])
    back.root.set("height", SIZE[1])
    original = doc.rasterize(pixels=SIZE, background="white")[..., :3]
    assert np.abs(original - back.rasterize(pixels=SIZE, background="white")[..., :3]).mean() < 0.005


def test_latin_text_with_accents_and_symbols_stays_a_node() -> None:
    doc = _doc()
    doc.text("Café – 5 € “ok”", x=5, y=40, font_size=12)
    (node,) = [line for line in str(doc.export("tikz")).splitlines() if "\\node" in line]
    assert node.endswith("{Café – 5 € “ok”};% font-family: Helvetica")


def test_text_keeps_its_place_in_the_paint_order() -> None:
    doc = _doc()
    doc.text("under", x=10, y=40, font_size=20)
    doc.rect(0, 0, *SIZE, fill="white")
    source = str(doc.export("tikz"))
    assert source.index("\\node") < source.index("\\path[fill")
    assert svg.Document.from_string(source, "tikz").rasterize(background="white")[..., :3].min() == 1.0


def test_group_and_viewport_clips_become_tikz_clips() -> None:
    doc = _doc()
    window = doc.add(svg.Svg(x=10, y=10, width=40, height=40, view_box="0 0 10 10"))
    window.add(svg.circle(5, 5, 6, fill="red", stroke="black"))
    group = doc.group(clip_path=svg.ClipPath(svg.circle(90, 40, 20)))
    group.rect(60, 0, 60, 80, fill="blue")
    group.text("clipped", x=70, y=45, font_size=14)
    text, back = _round_trip(doc)
    assert text.count("\\begin{scope}") == 2 and text.count("\\clip") == 2
    back.root.set("width", SIZE[0])
    back.root.set("height", SIZE[1])
    original = doc.rasterize(pixels=SIZE, background="white")[..., :3]
    assert np.abs(original - back.rasterize(pixels=SIZE, background="white")[..., :3]).mean() < 0.005
    _stable(text, back)


def test_hand_written_clips_last_to_the_end_of_their_scope() -> None:
    source = (r"\begin{tikzpicture}\begin{scope}\clip (0,0) rectangle (1,1);\fill[red] (0,0) circle (1);"
              r"\end{scope}\fill[blue] (3,0) circle (1);\end{tikzpicture}")
    red, blue = svg.Document.from_string(source, "tikz")
    assert red.get("clip-path") is not None and blue.get("clip-path") is None


@pytest.mark.skipif(shutil.which("pdflatex") is None, reason="no TeX installed")
def test_standalone_output_compiles(tmp_path) -> None:
    doc = _doc()
    for draw in SHAPES:
        draw(doc)
    _texts(doc)
    doc.text("Café – € “ok” 日本", x=5, y=75, font_size=8)
    doc.group(clip_path=svg.ClipPath(svg.circle(60, 40, 30))).rect(0, 0, *SIZE, fill="gold", opacity=0.3)
    (tmp_path / "figure.tex").write_text(doc.export("tex"), encoding="utf-8")
    run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "figure.tex"], cwd=tmp_path,
                         capture_output=True, text=True, errors="replace", timeout=300, check=False)
    assert run.returncode == 0, run.stdout[-2000:]
    assert "Missing character" not in (tmp_path / "figure.log").read_text(errors="replace")
