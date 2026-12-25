from __future__ import annotations

import numpy as np
import pytest

import vecscript as vs


class Foreign:
    """Stands in for a plot or diagram object from another library."""

    def _repr_svg_(self) -> str:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10" version="1.1"><rect width="20" height="10" fill="red"/></svg>'


class TestAccess:
    def test_index_slice_id_iteration(self) -> None:
        doc = vs.Document(100, 100)
        doc.accessible_title("T")
        doc.define(vs.LinearGradient(id="g"))
        a = doc.rect(0, 0, 1, 1, id="logo")
        b = doc.circle(5, 5, 1)
        assert doc[0] is a and doc[-1] is b and doc[0:2] == [a, b] and list(doc) == [a, b] and len(doc) == 2
        assert doc["logo"] is a and doc["g"].tag == "linearGradient"
        assert "logo" in doc and a in doc and "nope" not in doc and vs.Rect(0, 0, 1, 1) not in doc

    def test_errors(self) -> None:
        doc = vs.Document(10, 10)
        with pytest.raises(KeyError, match="nope"):
            _ = doc["nope"]
        with pytest.raises(IndexError):
            _ = doc[0]


class TestIngest:
    def test_repr_svg_objects_become_nested_svg(self) -> None:
        doc = vs.Document(100, 100)
        nested = doc.add(Foreign())
        doc += Foreign()
        assert isinstance(nested, vs.Group) and isinstance(nested[0], vs.Svg) and len(doc) == 2
        assert nested.parent is doc.root and not nested[0].has("version") and nested.find(vs.Rect) is not None
        pixels = doc.rasterize()
        assert np.allclose(pixels[5, 5], (1, 0, 0, 1))

    def test_ingest_moves_with_transforms(self) -> None:
        doc = vs.Document(100, 100)
        doc.add(Foreign()).translate(50, 50)
        assert np.allclose(doc.rasterize()[55, 55], (1, 0, 0, 1))

    def test_empty_repr(self) -> None:
        class Empty:
            def _repr_svg_(self) -> None:
                return None

        with pytest.raises(TypeError, match="no SVG"):
            vs.Document(10, 10).add(Empty())


class TestAutoSize:
    def test_size_follows_content(self) -> None:
        doc = vs.Document()
        doc.rect(10, 20, 30, 40, fill="red")
        doc.circle(100, 100, 10).translate(5, 0)
        assert doc.auto_size
        text = doc.to_string()
        assert 'viewBox="10 20 105 90"' in text and 'width="105"' in text
        assert not doc.root.has("viewBox")
        assert doc.rasterize().shape == (90, 105, 4)

    def test_stroke_and_fit(self) -> None:
        doc = vs.Document()
        doc.rect(0, 0, 10, 10, stroke="black", stroke_width=2)
        assert doc.content_bbox() == (-1, -1, 12, 12)
        doc.fit_to_content(padding=1)
        assert not doc.auto_size and doc.root.view_box == (-2, -2, 14, 14)

    def test_explicit_size_wins_and_empty_document(self) -> None:
        assert not vs.Document(5, 5).auto_size
        assert vs.Document().content_bbox().empty and "viewBox" not in vs.Document().to_string()


class TestNotebook:
    def test_repr_svg_and_png(self) -> None:
        doc = vs.Document()
        doc.circle(5, 5, 5, fill="blue")
        assert doc._repr_svg_().startswith("<svg") and "viewBox" in doc._repr_svg_()
        assert doc._repr_png_()[:4] == bytes.fromhex("89504e47")


def test_save_auto_sized(tmp_path) -> None:
    doc = vs.Document()
    doc.rect(0, 0, 7, 3)
    doc.save(tmp_path / "x.svg")
    assert 'viewBox="0 0 7 3"' in (tmp_path / "x.svg").read_text()


def test_documents_embed_as_a_placeable_nested_svg_copy():
    import vecscript as vs

    inner = vs.Document(50, 50)
    rect = inner.rect(0, 0, 50, 50, fill="red")
    outer = vs.Document(200, 100)
    holder = outer.add(inner).place(100, 50)
    rect.set("fill", "blue")
    assert holder.tag == "g" and holder[0].tag == "svg" and holder[0].get("version") is None
    assert outer.rasterize()[50, 100].round(2).tolist() == [1, 0, 0, 1]


def test_nested_documents_keep_their_own_theme():
    import vecscript as vs

    def card(theme: str | vs.Theme) -> vs.Document:
        doc = vs.Document(20, 10, theme=theme)
        doc.rect(0, 0, 20, 10).as_role("background")
        return doc

    sheet = vs.Document(theme="default")
    sheet += vs.HStack(card(vs.themes.get("default").dark), card("default"))
    pixels = sheet.rasterize()
    assert pixels[5, 5, :3].sum() < 0.5 and pixels[5, 25, :3].sum() > 2.9
    assert "role-" not in sheet.to_string().split("</style>")[-1]


def test_nested_document_role_keeps_its_own_overrides():
    import vecscript as vs

    inner = vs.Document(20, 10, color_scheme="dark")
    inner.text("hi", x=0, y=8).as_role("title").update(fill="red")
    copy = vs.Document().add(inner).find(vs.Text)
    assert copy.style["fill"] == "red" and copy.style["font-weight"] == "700"


def test_id_lookup_stays_correct_after_edits():
    import vecscript as vs

    doc = vs.Document(10, 10)
    a = doc.rect(0, 0, 1, 1, id="a")
    assert doc["a"] is a
    a.id = "b"
    assert doc.root.get_element_by_id("a") is None and doc["b"] is a
    doc.root.remove(a)
    assert "b" not in doc
    c = doc.circle(1, 1, 1, id="b")
    assert doc["b"] is c
    copy = doc.root.clone()
    assert copy.get_element_by_id("b") is not c and copy.get_element_by_id("b").parent is copy


class TestDrawableObjects:
    def test_vecscript_protocol_draws_any_object(self):
        import vecscript as vs

        class Network:
            def __vecscript__(self):
                layer = vs.group()
                for row in range(3):
                    layer.circle(10, 10 + row * 20, 5)
                return layer

        doc = vs.Document(100, 100)
        assert doc.add(Network()).tag == "g" and len(doc[0]) == 3
        group = vs.group()
        assert group.add(Network()).tag == "g"

    def test_protocol_may_return_a_document_or_another_drawable(self):
        import vecscript as vs

        class Wrapped:
            def __vecscript__(self):
                inner = vs.Document(10, 10)
                inner.rect(0, 0, 10, 10)
                return inner

        assert vs.Document(20, 20).add(Wrapped())[0].tag == "svg"

    def test_raster_reprs_and_arrays_become_images(self):
        import numpy as np

        import vecscript as vs

        class Picture:
            def _repr_png_(self):
                return vs.Image(np.zeros((4, 6, 3))).encode()

        doc = vs.Document(20, 20)
        assert doc.add(Picture()).shape == (4, 6)
        assert doc.add(np.ones((3, 5))).shape == (3, 5)

    def test_bad_protocol_result_is_reported(self):
        import pytest

        import vecscript as vs

        class Broken:
            def __vecscript__(self):
                return None

        with pytest.raises(TypeError, match="__vecscript__"):
            vs.Document(5, 5).add(Broken())


def test_value_objects_draw_themselves():
    import numpy as np

    import vecscript as vs
    from vecscript.model.elements.structure import Pixels

    objects = [vs.Color.from_string("teal"), vs.PathData("M0 0 L10 10"), vs.BBox(0, 0, 10, 5),
               vs.Matrix.rotate(30), Pixels.from_array(np.zeros((2, 3)))]
    doc = vs.Document(100, 100)
    for value in objects:
        assert value._repr_svg_().startswith("<svg")
        doc.add(value)
    assert len(doc) == len(objects)


def test_from_string_reads_any_text_format() -> None:
    chart = vs.Document.from_string("flowchart LR\n  A --> B", "mermaid")
    assert any(e.tag == "text" for e in chart.root.iter())
    notes = vs.Document.from_string("# Title\n\nSome text", "markdown")
    assert any(e.tag == "text" for e in notes.root.iter())
    tikz = vs.Document.from_string(r"\draw (0,0) -- (10,10);", "tikz")
    assert any(e.tag == "path" for e in tikz.root.iter())
    assert vs.Document.from_string(b"line one\nline two", "txt") is not None


def test_from_string_rejects_unknown_formats_and_svg_only_options() -> None:
    import pytest

    with pytest.raises(ValueError, match="no format can read 'nope'"):
        vs.Document.from_string("x", "nope")
    with pytest.raises(TypeError):
        vs.Document.from_string("flowchart LR\n  A --> B", "mermaid", strictness=vs.types.Strictness.STRICT)


def test_attribute_typos_suggest() -> None:
    doc = vs.Document(10, 10)
    with pytest.raises(AttributeError, match="'Document' object has no attribute 'sav'; did you mean 'save'"):
        doc.sav  # noqa: B018
    with pytest.raises(AttributeError, match="did you mean 'circle'"):
        doc.circel  # noqa: B018
    with pytest.raises(AttributeError) as raised:
        doc._private_missing  # noqa: B018
    assert "did you mean" not in str(raised.value)
    assert getattr(doc, "nope", None) is None


@pytest.mark.parametrize(("mistake", "advice"), [("doc.sav", "did you mean 'save'"),
                                               ("doc.circel", "did you mean 'circle'"),
                                               ("dot.z", "use .z_index"),
                                               ("dot.rotate = 3", "call it instead of assigning")])
def test_a_shown_error_advises_once(mistake: str, advice: str) -> None:
    import traceback

    doc, dot = vs.Document(10, 10), vs.circle(0, 0, 1)
    with pytest.raises(AttributeError) as raised:
        exec(mistake, {"doc": doc, "dot": dot})
    shown = "".join(traceback.format_exception_only(raised.value))
    assert advice in shown
    assert "Did you mean:" not in shown, shown  # Python's own suggestion, added after ours


def test_root_svg_bbox_is_content_and_nested_svg_is_viewport():
    doc = vs.Document(200, 200)
    assert doc.root.bbox.empty
    doc.rect(10, 20, 30, 40, stroke="black", stroke_width=4)
    assert doc.root.bbox == vs.BBox(10, 20, 30, 40)
    assert doc.content_bbox() == vs.BBox(8, 18, 34, 44)
    inner = doc.add(vs.Svg(x=50, y=60, width=10, height=10))
    inner.rect(0, 0, 500, 500)
    assert inner.bbox == vs.BBox(50, 60, 10, 10)
    assert doc.root.bbox == vs.BBox(10, 20, 50, 50)


def test_open_with_a_view_fragment_shows_that_view(tmp_path):
    page = tmp_path / "map.svg"
    page.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><view id="north" '
                    'viewBox="0 0 50 20" preserveAspectRatio="none"/><rect id="r" width="10" height="10"/></svg>',
                    encoding="utf-8")
    north = vs.Document.open(f"{page}#north")
    assert (str(north.root.get("viewBox")), str(north.root.get("preserveAspectRatio"))) == ("0 0 50 20", "none")
    spec = vs.Document.open(f"{page}#svgView(viewBox(10,10,30,30);transform(rotate(20)))")
    assert str(spec.root.get("viewBox")) == "10 10 30 30"
    assert spec.root[-1].tag == "g" and "rotate(20" in str(spec.root[-1].get("transform"))
    assert str(vs.Document.open(f"{page}#r").root.get("viewBox")) == "0 0 100 100"  # an element: the whole page
