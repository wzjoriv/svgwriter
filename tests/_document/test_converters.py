"""``vs.registry.converter``: Python objects out (``doc.to``, ``doc.draw_on``) and in (``doc.add``, ``from_object``)."""

from __future__ import annotations

import subprocess
import sys
import types

import numpy as np
import pytest
import skia

import vecscript as vs

CONVERTERS = vs.registry.converter


def _red(width: int = 4, height: int = 2) -> vs.Document:
    doc = vs.Document(width, height)
    doc.rect(0, 0, width, height, fill="red")
    return doc


class Box:
    def __init__(self, width: float) -> None:
        self.width = width


class BoxConverter(vs.formats.Converter):
    def reads(self, item: object) -> bool:
        return isinstance(item, Box)

    def read(self, item: Box) -> vs.Element:
        return vs.rect(0, 0, item.width, 10, fill="navy")

    def to(self, document: vs.Document, *, scale: float = 1) -> Box:
        width = document.root.width
        assert isinstance(width, float)
        return Box(width * scale)


@pytest.fixture
def box():
    CONVERTERS(name="box")(BoxConverter)
    yield
    CONVERTERS.unregister("box")


def test_built_in_converters_in_reading_order():
    assert CONVERTERS.list() == ["map", "graph", "numpy", "matplotlib", "pil", "skia", "shapely", "ipython"]
    assert CONVERTERS.writers() == ["numpy", "matplotlib", "pil", "skia", "shapely"]
    assert CONVERTERS.drawers() == ["matplotlib", "skia"]
    assert CONVERTERS.kind == "converter" and CONVERTERS.group == "vecscript.converter"
    assert vs.registry.converter is CONVERTERS
    assert repr(CONVERTERS.get("skia")) == "<skia converter>"


def test_numpy_out_and_in():
    pixels = _red().to_object("numpy")
    assert pixels.shape == (2, 4, 4) and pixels[0, 0].tolist() == [1.0, 0.0, 0.0, 1.0]
    assert _red().to_object("numpy", scale=2).shape == (4, 8, 4)
    np.testing.assert_array_equal(pixels, _red().rasterize())
    back = vs.Document.from_object(pixels)
    assert (back.root.width, back.root.height) == (4.0, 2.0)
    assert np.allclose(back.rasterize(), pixels, atol=1 / 255)
    assert vs.group().add(pixels).tag == "image"


def test_pil_out_and_in():
    image_module = pytest.importorskip("PIL.Image")
    image = _red().to_object("pil", scale=2)
    assert isinstance(image, image_module.Image) and image.mode == "RGBA" and image.size == (8, 4)
    assert image.getpixel((0, 0)) == (255, 0, 0, 255)
    added = vs.Document(10, 10).add(image)
    assert added.tag == "image"
    back = vs.Document.from_object(image)
    assert (back.root.width, back.root.height) == (8.0, 4.0)
    assert back.to_object("pil").getpixel((1, 1)) == (255, 0, 0, 255)


def test_pil_reads_like_its_png_representation():
    pytest.importorskip("PIL.Image")
    image = _red().to_object("pil")
    via_pil = vs.Document(10, 10).add(image)
    via_png = vs.Document(10, 10).add(types.SimpleNamespace(_repr_png_=image._repr_png_))
    assert str(via_pil) == str(via_png)


def test_skia_picture_out_and_in():
    picture = _red().to_object("skia")
    assert isinstance(picture, skia.Picture) and picture.cullRect() == skia.Rect(0, 0, 4, 2)
    surface = skia.Surface(4, 2)
    surface.getCanvas().drawPicture(picture)
    assert surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[1, 3].tolist() == [255, 0, 0, 255]
    back = vs.Document.from_object(picture)
    assert back.root.get("width") is not None and "<rect" in str(back)
    assert np.allclose(back.rasterize(), _red().rasterize(), atol=1 / 255)
    assert vs.group().add(picture).tag == "g"


def test_skia_path_in():
    path = skia.Path()
    path.addRect(skia.Rect(1, 2, 5, 6))
    element = vs.group().add(path)
    assert element.tag == "path" and element.bbox == vs.BBox(1, 2, 4, 4)
    doc = vs.Document.from_object(path)
    assert doc.root.view_box == vs.ViewBox(1, 2, 4, 4)


def test_draw_on_an_existing_canvas():
    surface = skia.Surface(8, 4)
    canvas = surface.getCanvas()
    canvas.scale(2, 2)
    _red().draw_on(canvas)
    pixels = surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    assert pixels[3, 7].tolist() == [255, 0, 0, 255]


def test_draw_on_follows_the_view_box():
    doc = vs.Document(4, 4, view_box=(0, 0, 2, 2))
    doc.rect(1, 1, 1, 1, fill="red")
    surface = skia.Surface(4, 4)
    doc.draw_on(surface.getCanvas())
    pixels = surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    assert pixels[3, 3, 3] == 255 and pixels[0, 0, 3] == 0


def test_matplotlib_round_trip_for_an_element():
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    vs.Document.from_object(vs.rect(0, 0, 10, 5, fill="teal")).draw_on(ax)
    doc = vs.Document(200, 200)
    assert doc.add(fig).tag == "g"
    assert any(e.tag == "path" for e in doc.root.iter())
    back = vs.Document.from_object(fig)
    assert back.root.get("width") is not None and any(e.tag == "path" for e in back.root.iter())
    plt.close(fig)


def test_missing_pillow_says_what_to_install(monkeypatch):
    for loaded in [key for key in sys.modules if key == "PIL" or key.startswith("PIL.")]:
        monkeypatch.delitem(sys.modules, loaded)
    monkeypatch.setitem(sys.modules, "PIL", None)
    with pytest.raises(ImportError, match=r"needs pillow.*pillow"):
        _red().to_object("pil")


def test_graphs_and_repr_objects_still_go_through_add():
    nx = pytest.importorskip("networkx")
    graph = nx.Graph([("a", "b")])
    assert vs.graphs.is_graph(graph)
    assert vs.Document(100, 100).add(graph).tag == vs.graphs.draw(graph).tag
    assert vs.Document.from_object(graph).root.view_box is not None

    class Badge:
        def _repr_svg_(self) -> str:
            return '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10" version="1.1"><circle r="3"/></svg>'

    group = vs.Document(30, 30).add(Badge())
    assert group.tag == "g" and group[0].tag == "svg" and group[0].get("version") is None
    assert vs.Document.from_object(Badge()).root.width == 20


def test_repr_svg_returning_nothing_is_an_error():
    class Empty:
        def _repr_svg_(self) -> None:
            return None

    with pytest.raises(TypeError, match=r"_repr_svg_\(\) returned no SVG"):
        vs.Document(10, 10).add(Empty())


def test_documents_elements_and_protocol_objects_in_from_object():
    source = _red()
    copy = vs.Document.from_object(source)
    assert copy is not source and str(copy) == str(source)
    circle = vs.circle(5, 5, 5)
    doc = vs.Document.from_object(circle)
    assert circle.parent is None and doc.root.view_box == vs.ViewBox(0, 0, 10, 10)

    class Dot:
        def __vecscript__(self) -> vs.Element:
            return vs.circle(0, 0, 2)

    assert vs.Document.from_object(Dot()).root.view_box == vs.ViewBox(-2, -2, 4, 4)
    with pytest.raises(TypeError, match=r"cannot draw object objects: from_object\(\) takes elements.*register a converter"):
        vs.Document.from_object(object())


def test_unknown_and_read_only_converters():
    with pytest.raises(vs.errors.UnknownNameError, match=r"did you mean 'numpy'"):
        _red().to_object("numpyy")
    with pytest.raises(TypeError, match="only reads objects; converters that make objects: numpy"):
        _red().to_object("graph")


def test_custom_converter_in_and_out(box):
    doc = vs.Document(40, 20)
    assert doc.add(Box(30)).get("width") == 30
    assert doc.to_object("box").width == 40 and doc.to_object("box", scale=2).width == 80
    assert vs.Document.from_object(Box(12)).root.view_box == vs.ViewBox(0, 0, 12, 10)
    assert CONVERTERS.get("box").name == "box" and "box" in CONVERTERS.writers()


def test_yours_are_tried_before_the_built_in_ones():
    @CONVERTERS(name="zz_arrays")
    class Arrays(vs.formats.Converter):
        def reads(self, item: object) -> bool:
            return isinstance(item, np.ndarray)

        def read(self, item: np.ndarray) -> vs.Element:
            return vs.text(str(item.shape))

    try:
        assert vs.group().add(np.zeros((2, 2, 4))).tag == "text"
    finally:
        CONVERTERS.unregister("zz_arrays")
    assert vs.group().add(np.zeros((2, 2, 4))).tag == "image"


def test_registration_forms_and_errors():
    class Named(vs.formats.Converter):
        name = "zz_named"

    class Plain(vs.formats.Converter):
        pass

    assert CONVERTERS(Named) is Named and CONVERTERS.register(Plain) is Plain
    try:
        assert {"zz_named", "plain"} <= set(CONVERTERS.list())
        with pytest.raises(ValueError, match="already registered"):
            CONVERTERS(Named)
    finally:
        CONVERTERS.unregister("zz_named")
        CONVERTERS.unregister("plain")
    with pytest.raises(TypeError, match="vs.formats.Converter subclass or instance"):
        CONVERTERS(name="zz_bad")(lambda item: item)


def test_a_converter_must_read_into_an_element():
    @CONVERTERS(name="zz_wrong")
    class Wrong(vs.formats.Converter):
        def reads(self, item: object) -> bool:
            return isinstance(item, Box)

        def read(self, item: Box) -> str:  # type: ignore[override]
            return "<rect/>"

    try:
        with pytest.raises(TypeError, match="not an element or document"):
            vs.group().add(Box(1))
    finally:
        CONVERTERS.unregister("zz_wrong")


def test_plugins_load_from_entry_points(entry_point):
    entry_point(CONVERTERS, "zz_box", BoxConverter)
    try:
        assert vs.Document(30, 10).add(Box(7)).get("width") == 7
        assert vs.Document(30, 10).to_object("zz_box").width == 30
    finally:
        CONVERTERS.unregister("zz_box")


def test_old_ops_name_is_gone():
    assert not hasattr(vs.ops, "to_matplotlib")
    assert callable(vs.ops.to_skia) and callable(vs.ops.from_skia)
    data = vs.ops.from_skia(vs.ops.to_skia(vs.PathData("M0 0 H10 V10 Z")))
    assert str(data).startswith("M0 0")


def test_built_ins_stay_built_in_when_converters_are_imported_first():
    """Importing the converters module before the registry loads them must not turn them into user entries."""
    script = (
        "import vecscript._document.converters\n"
        "from vecscript._internal._presets import CONVERTERS\n"
        "import vecscript as vs\n"
        "assert not CONVERTERS.user, list(CONVERTERS.user)\n"
        "assert vs.registry.converter.list() == ['map', 'graph', 'numpy', 'matplotlib', 'pil', 'skia', 'shapely', 'ipython']\n"
        "class Shape:\n"
        "    __geo_interface__ = {'type': 'Point', 'coordinates': (1, 2)}\n"
        "    def _repr_svg_(self): return '<svg xmlns=\"http://www.w3.org/2000/svg\"/>'\n"
        "assert CONVERTERS.reader(Shape()).name == 'shapely'\n"
    )
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
