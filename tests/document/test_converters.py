"""``svg.registry.converter``: Python objects out (``doc.to``, ``doc.draw_on``) and in (``doc.add``, ``from_object``)."""

from __future__ import annotations

import re
import sys
import types
from importlib import metadata

import numpy as np
import pytest
import skia

import svgwriter as svg

CONVERTERS = svg.registry.converter


def _red(width: int = 4, height: int = 2) -> svg.Document:
    doc = svg.Document(width, height)
    doc.rect(0, 0, width, height, fill="red")
    return doc


class Box:
    def __init__(self, width: float) -> None:
        self.width = width


class BoxConverter(svg.Converter):
    def reads(self, item: object) -> bool:
        return isinstance(item, Box)

    def read(self, item: Box) -> svg.Element:
        return svg.rect(0, 0, item.width, 10, fill="navy")

    def to(self, document: svg.Document, *, scale: float = 1) -> Box:
        return Box(document.root.width * scale)


@pytest.fixture
def box():
    CONVERTERS(name="box")(BoxConverter)
    yield
    CONVERTERS.unregister("box")


def test_built_in_converters_in_reading_order():
    assert CONVERTERS.list() == ["graph", "numpy", "matplotlib", "pil", "skia", "shapely", "ipython"]
    assert CONVERTERS.writers() == ["numpy", "matplotlib", "pil", "skia", "shapely"]
    assert CONVERTERS.kind == "converter" and CONVERTERS.group == "svgwriter.converter"
    assert svg.registry.KINDS["converter"] is CONVERTERS
    assert repr(CONVERTERS.get("skia")) == "<skia converter>"


def test_numpy_out_and_in():
    pixels = _red().to("numpy")
    assert pixels.shape == (2, 4, 4) and pixels[0, 0].tolist() == [1.0, 0.0, 0.0, 1.0]
    assert _red().to("numpy", scale=2).shape == (4, 8, 4)
    np.testing.assert_array_equal(pixels, _red().rasterize())
    back = svg.Document.from_object(pixels)
    assert (back.root.width, back.root.height) == (4.0, 2.0)
    assert np.allclose(back.rasterize(), pixels, atol=1 / 255)
    assert svg.group().add(pixels).tag == "image"


def test_pil_out_and_in():
    image_module = pytest.importorskip("PIL.Image")
    image = _red().to("pil", scale=2)
    assert isinstance(image, image_module.Image) and image.mode == "RGBA" and image.size == (8, 4)
    assert image.getpixel((0, 0)) == (255, 0, 0, 255)
    added = svg.Document(10, 10).add(image)
    assert added.tag == "image"
    back = svg.Document.from_object(image)
    assert (back.root.width, back.root.height) == (8.0, 4.0)
    assert back.to("pil").getpixel((1, 1)) == (255, 0, 0, 255)


def test_pil_reads_like_its_png_representation():
    pytest.importorskip("PIL.Image")
    image = _red().to("pil")
    via_pil = svg.Document(10, 10).add(image)
    via_png = svg.Document(10, 10).add(types.SimpleNamespace(_repr_png_=image._repr_png_))
    assert str(via_pil) == str(via_png)


def test_skia_picture_out_and_in():
    picture = _red().to("skia")
    assert isinstance(picture, skia.Picture) and picture.cullRect() == skia.Rect(0, 0, 4, 2)
    surface = skia.Surface(4, 2)
    surface.getCanvas().drawPicture(picture)
    assert surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[1, 3].tolist() == [255, 0, 0, 255]
    back = svg.Document.from_object(picture)
    assert back.root.get("width") is not None and "<rect" in str(back)
    assert np.allclose(back.rasterize(), _red().rasterize(), atol=1 / 255)
    assert svg.group().add(picture).tag == "g"


def test_skia_path_in():
    path = skia.Path()
    path.addRect(skia.Rect(1, 2, 5, 6))
    element = svg.group().add(path)
    assert element.tag == "path" and element.bbox == svg.BBox(1, 2, 4, 4)
    doc = svg.Document.from_object(path)
    assert doc.root.view_box == svg.ViewBox(1, 2, 4, 4)


def test_draw_on_an_existing_canvas():
    surface = skia.Surface(8, 4)
    canvas = surface.getCanvas()
    canvas.scale(2, 2)
    _red().draw_on(canvas)
    pixels = surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    assert pixels[3, 7].tolist() == [255, 0, 0, 255]


def test_draw_on_follows_the_view_box():
    doc = svg.Document(4, 4, view_box=(0, 0, 2, 2))
    doc.rect(1, 1, 1, 1, fill="red")
    surface = skia.Surface(4, 4)
    doc.draw_on(surface.getCanvas())
    pixels = surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    assert pixels[3, 3, 3] == 255 and pixels[0, 0, 3] == 0


def test_matplotlib_out_draws_editable_patches():
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    doc = svg.Document(120, 60)
    doc.circle(90, 30, 20, fill=(0, 0.5, 0.5, 0.6), stroke="black", stroke_width=2)
    doc.path(fill="none", stroke="red").move_to(0, 0).curve_to(10, 20, 30, 20, 40, 0)
    fig, ax = plt.subplots()
    artists = doc.to("matplotlib", ax=ax)
    assert len(artists) == 2 and ax.yaxis_inverted()
    circle, curve = artists
    assert circle.get_facecolor()[3] == pytest.approx(0.6) and circle.get_linewidth() == pytest.approx(1.5)
    assert curve.get_facecolor()[3] == 0 and 4 in curve.get_path().codes
    plt.close(fig)


def test_matplotlib_round_trip_for_an_element():
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    svg.Document.from_object(svg.rect(0, 0, 10, 5, fill="teal")).to("matplotlib", ax=ax, flip=False)
    assert not ax.yaxis_inverted()
    doc = svg.Document(200, 200)
    assert doc.add(fig).tag == "g"
    assert any(e.tag == "path" for e in doc.root.iter())
    back = svg.Document.from_object(fig)
    assert back.root.get("width") is not None and any(e.tag == "path" for e in back.root.iter())
    plt.close(fig)


def test_matplotlib_needs_axes():
    with pytest.raises(TypeError, match=r"doc.to\('matplotlib', ax=ax\)"):
        _red().to("matplotlib")
    with pytest.raises(TypeError, match="takes ax= and flip="):
        _red().to("matplotlib", ax=object(), scale=2)


@pytest.mark.parametrize(("name", "module", "hint"), [("pil", "PIL", "pillow"),
                                                       ("matplotlib", "matplotlib", "pysvgwriter[plot]")])
def test_missing_optional_dependencies_say_what_to_install(monkeypatch, name, module, hint):
    for loaded in [key for key in sys.modules if key == module or key.startswith(module + ".")]:
        monkeypatch.delitem(sys.modules, loaded)
    monkeypatch.setitem(sys.modules, module, None)
    if module == "matplotlib":
        monkeypatch.setitem(sys.modules, "matplotlib.patches", None)
    with pytest.raises(ImportError, match=rf"needs {'pillow' if name == 'pil' else 'matplotlib'}.*{re.escape(hint)}"):
        _red().to(name, **({"ax": object()} if name == "matplotlib" else {}))


def test_graphs_and_repr_objects_still_go_through_add():
    nx = pytest.importorskip("networkx")
    graph = nx.Graph([("a", "b")])
    assert svg.graphs.is_graph(graph)
    assert svg.Document(100, 100).add(graph).tag == svg.graphs.draw(graph).tag
    assert svg.Document.from_object(graph).root.view_box is not None

    class Badge:
        def _repr_svg_(self) -> str:
            return '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10" version="1.1"><circle r="3"/></svg>'

    group = svg.Document(30, 30).add(Badge())
    assert group.tag == "g" and group[0].tag == "svg" and group[0].get("version") is None
    assert svg.Document.from_object(Badge()).root.width == 20


def test_repr_svg_returning_nothing_is_an_error():
    class Empty:
        def _repr_svg_(self) -> None:
            return None

    with pytest.raises(TypeError, match=r"_repr_svg_\(\) returned no SVG"):
        svg.Document(10, 10).add(Empty())


def test_documents_elements_and_protocol_objects_in_from_object():
    source = _red()
    copy = svg.Document.from_object(source)
    assert copy is not source and str(copy) == str(source)
    circle = svg.circle(5, 5, 5)
    doc = svg.Document.from_object(circle)
    assert circle.parent is None and doc.root.view_box == svg.ViewBox(0, 0, 10, 10)

    class Dot:
        def __svgwriter__(self) -> svg.Element:
            return svg.circle(0, 0, 2)

    assert svg.Document.from_object(Dot()).root.view_box == svg.ViewBox(-2, -2, 4, 4)
    with pytest.raises(TypeError, match="no converter reads object; svg.registry.converter adds one"):
        svg.Document.from_object(object())


def test_unknown_and_read_only_converters():
    with pytest.raises(svg.errors.UnknownNameError, match=r"did you mean 'numpy'"):
        _red().to("numpyy")
    with pytest.raises(TypeError, match="only reads objects; converters that make objects: numpy"):
        _red().to("graph")


def test_custom_converter_in_and_out(box):
    doc = svg.Document(40, 20)
    assert doc.add(Box(30)).get("width") == 30
    assert doc.to("box").width == 40 and doc.to("box", scale=2).width == 80
    assert svg.Document.from_object(Box(12)).root.view_box == svg.ViewBox(0, 0, 12, 10)
    assert CONVERTERS.get("box").name == "box" and "box" in CONVERTERS.writers()


def test_yours_are_tried_before_the_built_in_ones():
    @CONVERTERS(name="zz_arrays")
    class Arrays(svg.Converter):
        def reads(self, item: object) -> bool:
            return isinstance(item, np.ndarray)

        def read(self, item: np.ndarray) -> svg.Element:
            return svg.text(str(item.shape))

    try:
        assert svg.group().add(np.zeros((2, 2, 4))).tag == "text"
    finally:
        CONVERTERS.unregister("zz_arrays")
    assert svg.group().add(np.zeros((2, 2, 4))).tag == "image"


def test_registration_forms_and_errors():
    class Named(svg.Converter):
        name = "zz_named"

    class Plain(svg.Converter):
        pass

    assert CONVERTERS(Named) is Named and CONVERTERS.register(Plain) is Plain
    try:
        assert {"zz_named", "plain"} <= set(CONVERTERS.list())
        with pytest.raises(ValueError, match="already registered"):
            CONVERTERS(Named)
    finally:
        CONVERTERS.unregister("zz_named")
        CONVERTERS.unregister("plain")
    with pytest.raises(TypeError, match="svg.Converter subclass or instance"):
        CONVERTERS(name="zz_bad")(lambda item: item)


def test_a_converter_must_read_into_an_element():
    @CONVERTERS(name="zz_wrong")
    class Wrong(svg.Converter):
        def reads(self, item: object) -> bool:
            return isinstance(item, Box)

        def read(self, item: Box) -> str:  # type: ignore[override]
            return "<rect/>"

    try:
        with pytest.raises(TypeError, match="not an element or document"):
            svg.group().add(Box(1))
    finally:
        CONVERTERS.unregister("zz_wrong")


def test_plugins_load_from_entry_points(monkeypatch):
    module = types.ModuleType("svgwriter_zz_converter")
    module.BoxConverter = BoxConverter  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, module.__name__, module)
    point = metadata.EntryPoint("zz_box", f"{module.__name__}:BoxConverter", CONVERTERS.group)
    monkeypatch.setattr(metadata, "entry_points", lambda group: [point] if group == CONVERTERS.group else [])
    monkeypatch.setattr(CONVERTERS, "_plugins_loaded", False)
    try:
        assert svg.Document(30, 10).add(Box(7)).get("width") == 7
        assert svg.Document(30, 10).to("zz_box").width == 30
    finally:
        CONVERTERS.unregister("zz_box")


def test_old_ops_name_is_gone():
    assert not hasattr(svg.ops, "to_matplotlib")
    assert callable(svg.ops.to_skia) and callable(svg.ops.from_skia)
    data = svg.ops.from_skia(svg.ops.to_skia(svg.PathData("M0 0 H10 V10 Z")))
    assert str(data).startswith("M0 0")
