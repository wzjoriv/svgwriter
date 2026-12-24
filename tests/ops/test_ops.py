from __future__ import annotations

import math
import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import ops
from svgwriter.model.pathdata import PathData
from svgwriter.ops import _skia

FONT = "Arial, DejaVu Sans, Liberation Sans, sans-serif"


class TestErrors:
    def test_bad_geometry_type(self) -> None:
        with pytest.raises(TypeError, match="expected a shape"):
            _skia.geometry_data(5)  # type: ignore[arg-type]

    def test_operators_reject_non_geometry(self) -> None:
        with pytest.raises(TypeError):
            _ = svg.Circle(0, 0, 1) | 5  # type: ignore[operator]
        with pytest.raises(TypeError):
            _ = svg.Circle(0, 0, 1) - object()  # type: ignore[operator]


class TestBooleanOps:
    def test_operators_return_paths(self) -> None:
        a = svg.Circle(50, 50, 40, fill="red", id="a")
        b = svg.Rect(50, 0, 60, 100)
        for result in (a | b, a & b, a - b, a ^ b):
            assert isinstance(result, svg.Path) and len(result.d) > 2
            assert result.get("fill") == "red" and result.id is None
        assert (a | b).exact_bbox == svg.BBox(10, 0, 100, 100)
        assert (a & b).exact_bbox == svg.BBox(50, 10, 40, 80)
        assert (a - b).exact_bbox == svg.BBox(10, 10, 40, 80)

    def test_reflected_operators_with_path_data(self) -> None:
        square = PathData("M0 0 H10 V10 H0 Z")
        circle = svg.Circle(10, 10, 5, fill="blue")
        assert isinstance(square | circle, svg.Path)
        assert isinstance(square & circle, svg.Path)
        assert (square - circle).contains(1, 1)
        assert not (square - circle).contains(9, 9)
        assert isinstance("M0 0 H10 V10 H0 Z" ^ circle, svg.Path)

    def test_in_place_operators_on_paths(self) -> None:
        p = svg.Path("M0 0 H10 V10 H0 Z", transform="translate(5)")
        same = p
        p |= svg.Rect(10, 0, 10, 10)
        assert p is same and not p.has("transform")
        assert p.exact_bbox == svg.BBox(5, 0, 15, 10)
        p -= svg.Rect(5, 0, 5, 10)
        p &= svg.Rect(0, 0, 18, 10)
        p ^= svg.Rect(12, 0, 2, 10)
        assert p.exact_bbox == svg.BBox(10, 0, 8, 10)

    def test_union_of_many_and_methods(self) -> None:
        dots = [svg.Circle(x, 0, 1) for x in range(0, 10, 3)]
        merged = dots[0].union(*dots[1:])
        assert len(merged.d.subpaths()) == 4
        assert dots[0].intersection(dots[1]).d == PathData()
        assert len(ops.union(dots[0]).subpaths()) == 1
        assert ops.xor(dots[0], dots[0]) == PathData()

    def test_transforms_and_fill_rule_are_honoured(self) -> None:
        moved = svg.Rect(0, 0, 10, 10, transform="translate(100)")
        assert (moved | svg.Rect(100, 0, 1, 1)).exact_bbox.x == 100
        donut = svg.Path("M0 0 H10 V10 H0 Z M2 2 H8 V8 H2 Z", fill_rule="evenodd")
        assert not donut.contains(5, 5) and donut.contains(1, 1)
        merged = donut | svg.Rect(20, 0, 1, 1)
        assert not merged.has("fill-rule") and not merged.contains(5, 5)

    def test_text_outlines_take_part(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            label = svg.Text("H", x=10, y=50, font_size=40, font_family=FONT)
            stencil = svg.Rect(0, 0, 60, 60, fill="black") - label
            assert isinstance(stencil, svg.Path)
            assert stencil.exact_bbox == svg.BBox(0, 0, 60, 60)
            assert len(stencil.d.subpaths()) >= 2
            assert label.to_path().exact_bbox.width > 0


class TestMeasurement:
    def test_length_and_points(self) -> None:
        circle = svg.Circle(0, 0, 10)
        assert math.isclose(circle.length, 2 * math.pi * 10, rel_tol=1e-3)
        start = circle.at_length(0)
        assert math.isclose(start.x, 10) and math.isclose(start.y, 0, abs_tol=1e-6)  # SVG starts circles at 3 o'clock
        line = svg.Path("M0 0 H10 M0 5 H10")
        assert line.length == 20
        assert line.at_length(15) == svg.Point(5, 5)
        assert line.at_length(100) == svg.Point(10, 5)
        assert ops.tangent_at_length(line, 2) == svg.Point(1, 0)

    def test_zero_length(self) -> None:
        with pytest.raises(ValueError, match="zero length"):
            ops.at_length(PathData("M0 0"), 1)

    def test_bounds_are_exact_for_curves(self) -> None:
        circle = svg.Circle(5, 5, 5)
        assert circle.exact_bbox == svg.BBox(0, 0, 10, 10)
        assert ops.exact_bbox("M0 0 C0 10 10 10 10 0").height == pytest.approx(7.5)

    def test_contains(self) -> None:
        assert svg.Rect(0, 0, 5, 5).contains(1, 1)
        assert not svg.Rect(0, 0, 5, 5, transform="translate(10)").contains(1, 1)

    def test_simplify(self) -> None:
        bow = svg.Path("M0 0 L10 10 L10 0 L0 10 Z", fill="green")
        simple = bow.simplify()
        assert simple.get("fill") == "green" and len(simple.d.subpaths()) == 2

    def test_stroke_to_path(self) -> None:
        line = svg.Line(0, 0, 10, 0, stroke="red", stroke_width=4, stroke_linecap="round")
        outline = line.stroked()
        assert outline.get("fill") == "red" and not outline.has("stroke")
        assert outline.exact_bbox == svg.BBox(-2, -2, 14, 4)
        assert ops.exact_bbox(ops.stroked(line, 2, cap="butt")) == svg.BBox(0, -1, 10, 2)
        assert line.stroked(2, cap="square", join="bevel", miter_limit=2).exact_bbox.width == 12


class TestText:
    def test_text_outline_as_path(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            path = svg.Path(svg.ops.text_outline("Hello", font_family=FONT, font_size=24, x=10, y=40), fill="navy")
        assert isinstance(path, svg.Path) and path.get("fill") == "navy"
        box = path.exact_bbox
        assert 10 <= box.x < 14 and box.y < 40 and box.y + box.height <= 41

    def test_anchor_weight_italic(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            start = ops.exact_bbox(ops.text_outline("Mid", font_family=FONT, font_size=20, text_anchor="start"))
            middle = ops.exact_bbox(ops.text_outline("Mid", font_family=FONT, font_size=20, text_anchor="middle"))
            end = ops.exact_bbox(ops.text_outline("Mid", font_family=FONT, font_size=20, text_anchor="end"))
            assert start.x > middle.x > end.x
            regular = ops.text_width("Wide", font_family=FONT, font_size=20)
            bold = ops.text_width("Wide", font_family=FONT, font_size=20, font_weight="bold")
            assert bold >= regular > 0
            assert ops.text_width("x", font_family=FONT, font_size=20, font_weight=300, font_style="italic") > 0

    @pytest.mark.parametrize("content", ["Hello world", "Hé wörld", "a  b"])
    @pytest.mark.parametrize("spacing", [{"letter_spacing": 3}, {"word_spacing": 7}, {"letter_spacing": "0.1em",
                                                                                      "word_spacing": -2}])
    def test_spacing_matches_the_element(self, content: str, spacing: dict) -> None:
        element = svg.Text(content, x=0, y=30, font_family=FONT, font_size=20, xml_space="preserve", **spacing)
        boxes = element.glyph_boxes()
        laid = boxes[-1].x + boxes[-1].advance - boxes[0].x
        assert ops.text_width(content, font_family=FONT, font_size=20, **spacing) == pytest.approx(laid)
        outline = ops.text_outline(content, font_family=FONT, font_size=20, y=30, **spacing)
        drawn, shape = element.bbox, outline.bbox
        assert drawn is not None and shape is not None and shape.width == pytest.approx(drawn.width, abs=1e-3)
        assert ops.text_width(content, font_family=FONT, font_size=20, **spacing) != pytest.approx(
            ops.text_width(content, font_family=FONT, font_size=20))

    def test_unknown_font_warns_and_falls_back(self) -> None:
        with pytest.warns(UserWarning, match="not found"):
            data = ops.text_outline("A", font_family="No Such Font Family 123", font_size=20)
        assert len(data) > 0

    def test_empty_text(self) -> None:
        assert ops.text_outline("", font_family="sans-serif") == PathData()


class TestRasterize:
    def test_array_output(self) -> None:
        doc = svg.Document(20, 10)
        doc.rect(0, 0, 20, 10, fill="red")
        pixels = ops.rasterize(doc, scale=2, background="white")
        assert pixels.shape == (20, 40, 4) and pixels.dtype == np.float32
        assert np.allclose(pixels[5, 5], (1, 0, 0, 1))

    def test_transparent_background(self) -> None:
        assert ops.rasterize(svg.Document(3, 3))[..., 3].max() == 0

    def test_size_fallbacks(self) -> None:
        assert ops.rasterize(svg.Document(root=svg.Svg(view_box=(0, 0, 7, 3)))).shape == (3, 7, 4)
        assert ops.rasterize(svg.Document(root=svg.Svg())).shape[:2] == (300, 300)

    def test_png_and_formats(self) -> None:
        doc = svg.Document(20, 10)
        png = doc.export("png", scale=2)
        assert png[:4] == bytes.fromhex("89504e47") and int.from_bytes(png[16:20], "big") == 40
        pixels = np.ones((2, 2, 4), np.float32)
        assert ops.encode(pixels, "jpeg")[:2] == bytes.fromhex("ffd8")
        assert ops.encode((pixels * 255).astype(np.uint8), "webp")[8:12] == b"WEBP"
        with pytest.raises(ValueError, match="unknown image format"):
            ops.encode(pixels, "bmp")

    def test_bad_svg(self) -> None:
        with pytest.raises(svg.errors.SvgParseError):
            ops.rasterize("<nope")

    def test_markup_and_seconds(self) -> None:
        doc = svg.Document(10, 10)
        dot = doc.rect(0, 0, 10, 10, fill="red", opacity=0)
        dot.animate.fade_in(1)
        assert ops.rasterize(doc.to_string()).shape == (10, 10, 4)
        assert ops.rasterize(doc, seconds=0.0)[5, 5, 3] == 0.0
        assert ops.rasterize(doc, seconds=2.0)[5, 5, 3] == 1.0


class TestTextRendering:
    def test_text_is_drawn(self) -> None:
        doc = svg.Document(100, 40)
        doc.text("Hello", x=10, y=30, font_size=20, fill="navy")
        pixels = ops.rasterize(doc)
        assert pixels[..., 3].max() == 1.0 and doc.root.find(svg.Text) is not None

    def test_text_element_rasterize_and_clip_by_text(self) -> None:
        assert svg.Text("Hi", x=0, y=20, font_size=20).rasterize()[..., 3].max() == 1.0
        doc = svg.Document(60, 30)
        doc.rect(0, 0, 60, 30, fill="black").clip(svg.Text("W", x=0, y=25, font_size=30))
        alpha = ops.rasterize(doc)[..., 3]
        assert 0 < alpha.mean() < 0.9

    def test_rendered_text_inherits_font_from_ancestors_and_css(self) -> None:
        doc = svg.Document(200, 60)
        doc.add_style(".big { font-size: 40px }")
        small = svg.Text("Wg", x=0, y=50, class_="big")
        doc.group(font_size=10).add(svg.Text("Wg", x=100, y=50))
        doc += small
        alpha = ops.rasterize(doc)[..., 3]
        assert alpha[:, :90].sum() > 4 * alpha[:, 100:].sum()


def test_gradient_on_ellipse_renders() -> None:
    doc = svg.Document(100, 100)
    doc.add(svg.ellipse(50, 50, 40, 20, fill=svg.LinearGradient.horizontal("red", "blue")).rotate(10))
    middle = ops.rasterize(doc)[50, 50]
    assert middle[0] > 0.3 and middle[2] > 0.3 and doc[0].tag == "ellipse"


def test_fraction_probes_match_the_element_methods() -> None:
    square = svg.rect(0, 0, 10, 10)
    assert ops.at(square, 0.25) == square.at(0.25)
    assert ops.tangent_at(square, 0.3) == square.tangent_at(0.3)
    assert ops.normal_at(square, 0.125) == square.normal_at(0.125) == (0, -1)
    assert ops.normal_at_length(square, 15) == square.normal_at_length(15)


def test_rasterize_and_export_settle_layout_groups():
    from svgwriter.ops import rasterize

    def stacked():
        doc = svg.Document(60, 60)
        doc += svg.VStack(svg.rect(0, 0, 20, 20), svg.rect(0, 0, 20, 20), gap=10)
        return doc

    pixels = rasterize(stacked())
    assert pixels[45, 5, 3] == 1.0 and pixels[25, 5, 3] == 0.0
    import skia

    image = skia.Image.MakeFromEncoded(skia.Data(stacked().export("png"))).toarray()
    assert image[45, 5, 3] == 255
