from __future__ import annotations

from typing import Any

import pytest

import svgwriter as svg
from svgwriter.model.attributes import Style
from svgwriter.model.color import Color, PaintKeyword, PaintRef
from svgwriter.model.elements import Category, ContentModel, Element, UnknownElement
from svgwriter.model.pathdata import BBox, PathData
from svgwriter.model.transform import Transform
from svgwriter.model.units import Length
from tests.conftest import SVG_NS, make, roundtrip, wellformed


def test_every_svg11_element_is_registered() -> None:
    assert len(svg.Element.registered()) == 77
    assert not {"script", "foreignObject", "cursor"} & set(svg.Element.registered())


def test_every_element_serializes(any_tag: str) -> None:
    element = make(any_tag)
    assert element.tag == any_tag
    node = wellformed(element.to_string())
    written = "animate" if any_tag == "animateColor" else any_tag  # animateColor writes <animate>
    assert node.tag in (written, SVG_NS + written)


def test_every_element_round_trips(any_tag: str) -> None:
    element = make(any_tag)
    first, second = roundtrip(element)
    assert first == second
    expected = svg.Animate if any_tag == "animateColor" else type(element)  # written as <animate>
    assert type(svg.io.parse(first)) is expected


def test_categories() -> None:
    shapes = set(svg.Element.registered(Category.SHAPE))
    assert shapes == {"rect", "circle", "ellipse", "line", "polyline", "polygon", "path"}
    assert len(svg.Element.registered(Category.FILTER_PRIMITIVE)) == 16
    assert set(svg.Element.registered(Category.LIGHT_SOURCE)) == {"feDistantLight", "fePointLight", "feSpotLight"}
    assert Category.GROUPING is Category.CONTAINER


class TestBasicShapes:
    def test_rect_attributes(self) -> None:
        r = svg.Rect(1, 2, 30, 40, rx=5, fill="red", stroke_width=2)
        assert str(r) == '<rect x="1" y="2" width="30" height="40" rx="5" fill="red" stroke-width="2"/>'
        assert r.bbox == BBox(1, 2, 30, 40)

    def test_rect_factories(self) -> None:
        sq = svg.Rect.square(10, fill="blue")
        assert (sq.get("width"), sq.get("height"), sq.get("fill")) == (10, 10, "blue")
        assert isinstance(sq, svg.Rect)
        assert svg.Rect.from_bbox(BBox(1, 2, 3, 4)).bbox == BBox(1, 2, 3, 4)

    def test_circle(self) -> None:
        c = svg.Circle(10, 10, 5)
        assert c.bbox == BBox(5, 5, 10, 10)
        assert c.area == pytest.approx(78.5398, rel=1e-4)
        assert svg.Circle.from_bbox(BBox(0, 0, 10, 20)).get("r") == 5

    def test_ellipse_line(self) -> None:
        assert svg.Ellipse(10, 10, 5, 2).bbox == BBox(5, 8, 10, 4)
        line = svg.Line(0, 0, 3, 4)
        assert line.length == 5
        assert line.bbox == BBox(0, 0, 3, 4)

    def test_lengths_with_units(self) -> None:
        r = svg.Rect(svg.mm(10), 0, "1in", svg.percent(50))
        assert 'x="10mm"' in str(r) and 'width="1in"' in str(r) and 'height="50%"' in str(r)
        assert r.width == Length(1, svg.Unit.IN)

    def test_polyline_polygon(self) -> None:
        pl = svg.Polyline([(0, 0), (10, 0), (10, 10)])
        assert str(pl) == '<polyline points="0,0 10,0 10,10"/>'
        pg = svg.Polygon("0,0 4,0 4,3")
        assert pg.area == 6
        assert pg.bbox == BBox(0, 0, 4, 3)
        hexagon = svg.Polygon.regular(0, 0, 10, 6)
        assert len(hexagon.points) == 6
        with pytest.raises(ValueError):
            svg.Polyline("1 2 3")

    def test_path(self) -> None:
        p = svg.Path("M0 0 L10 10", path_length=100)
        assert isinstance(p.d, PathData)
        assert p.bbox == BBox(0, 0, 10, 10)
        assert str(p) == '<path d="M0 0 L10 10" pathLength="100"/>'
        closed = svg.Path.from_points([(0, 0), (1, 0), (1, 1)], closed=True)
        assert str(closed.d) == "M0 0 L1 0 L1 1 Z"
        assert not hasattr(svg.Path, "build")

    def test_descriptor_reads_parsed_strings(self) -> None:
        rect = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><rect x="2mm" width="5" fill="url(#g) red"/></svg>').find(svg.Rect)
        assert rect is not None
        assert rect.x == Length(2, svg.Unit.MM)
        assert rect.width == 5.0 and isinstance(rect.width, float)
        assert rect.fill == PaintRef(svg.types.FuncIRI("#g"), Color(1, 0, 0))
        assert rect.y == 0.0 and rect.get("y") is None and rect.opacity is None
        del rect.x
        assert rect.x == 0.0 and rect.get("x") is None
        rect.width = None
        assert rect.width == 0.0 and "width" not in rect.attributes


class TestKeywordForwarding:
    def test_deep_chain_reaches_every_group(self) -> None:
        rect = svg.Rect(
            0, 0, 1, 1,
            id="r",
            xml_lang="en",
            required_features="http://www.w3.org/TR/SVG11/feature#Shape",
            system_language=["en", "fr"],
            class_=["a", "b"],
            style={"pointer-events": "none"},
            fill="red",
            transform="rotate(5)",
            external_resources_required=False,
        )
        attrs = rect.attributes
        assert next(iter(attrs)) == "id"
        assert attrs["xml:lang"] == "en"
        assert attrs["systemLanguage"] == "en,fr"
        assert attrs["class"] == "a b"
        assert str(attrs["style"]) == "pointer-events:none"
        assert attrs["externalResourcesRequired"] is False
        assert rect.transform.isclose(Transform().rotate(5))

    def test_unknown_presentation_attributes_pass_through(self) -> None:
        g = svg.Group(shape_rendering="crispEdges", marker_end="url(#m)", attributes={"data:x": "1"})
        assert g.get("shape-rendering") == "crispEdges"
        assert g.get("marker-end") == "url(#m)"
        assert g.get("data:x") == "1"

    def test_kwargs_pop_before_forwarding(self) -> None:
        t = svg.Text("x", decoration=svg.types.TextDecoration.LINE_THROUGH | svg.types.TextDecoration.BLINK)
        assert t.to_string(pretty=False, xml_declaration=False) == '<text text-decoration="line-through blink">x</text>'
        assert svg.types.TextDecoration.NONE.svg_value() == "none"

    def test_mro_has_every_group(self) -> None:
        names = [c.__name__ for c in svg.Rect.__mro__]
        for group in ("Transformable", "PresentationAttributes", "StyleAttributes", "ConditionalAttributes", "CoreAttributes", "Element"):
            assert group in names


class TestElementApi:
    def test_ids_and_references(self) -> None:
        grad = svg.LinearGradient()
        rect = svg.Rect(0, 0, 1, 1, fill=grad)
        assert grad.id is not None
        assert rect.get("fill") == svg.types.FuncIRI("#" + grad.id)
        use = svg.Use.of(rect)
        assert use.get("xlink:href") == svg.types.IRI("#" + str(rect.ensure_id()))
        assert use.target == rect.id
        with pytest.raises(ValueError):
            rect.id = "1bad id"

    def test_id_is_first_attribute(self) -> None:
        r = svg.Rect(1, 2, 3, 4)
        r.id = "late"
        assert list(r.attributes)[0] == "id"
        r.id = None
        assert "id" not in r.attributes

    def test_set_get_update(self) -> None:
        r = svg.Rect(0, 0, 1, 1)
        assert r.set("stroke_linecap", "round") is r
        assert r.get("stroke-linecap") == "round"
        assert r.get("missing", 42) == 42
        r.update({"opacity": 0.5}, fill=None)
        assert r.has("opacity") and not r.has("fill")
        r.discard("opacity")
        assert not r.has("opacity")

    def test_presentation_descriptor(self) -> None:
        r = svg.Rect(0, 0, 1, 1, fill="none", opacity="0.5")
        r.attributes["fill"] = "none"
        assert r.fill is PaintKeyword.NONE
        assert r.opacity == 0.5

    def test_style_property_and_css_moves(self) -> None:
        r = svg.Rect(0, 0, 1, 1, fill="red", stroke="blue", style="mix-blend-mode:multiply")
        r.inline_style()
        assert str(r.attributes["style"]) == "mix-blend-mode:multiply;fill:red;stroke:blue"
        assert "fill" not in r.attributes
        r.expand_style()
        assert r.attributes["fill"] == "red"
        assert dict(r.style) == {"mix-blend-mode": "multiply"}
        assert isinstance(r.style, Style)
        r.style = None
        assert "style" not in r.attributes

    def test_classes(self) -> None:
        g = svg.Group(class_="a")
        g.add_class("b", "a")
        assert g.classes == ["a", "b"]

    def test_children(self) -> None:
        g = svg.Group()
        a, b = g.add(svg.Rect(0, 0, 1, 1)), g.add(svg.Circle(0, 0, 1))
        assert list(g) == [a, b]
        assert g[1] is b and g[:1] == [a]
        other = svg.Group()
        other.add(a)
        assert a.parent is other and len(g) == 1
        g.insert(0, a)
        assert g[0] is a
        g.remove(a)
        assert a.parent is None
        g.clear()
        assert len(g) == 0

    def test_content_model_enforced(self) -> None:
        with pytest.raises(TypeError):
            svg.Rect(0, 0, 1, 1).add("text")
        with pytest.raises(TypeError):
            svg.elements.GlyphRef().add(svg.Rect(0, 0, 1, 1))
        with pytest.raises(TypeError):
            svg.Group().add(42)  # type: ignore[type-var]
        assert ContentModel.MIXED == ContentModel.TEXT | ContentModel.ELEMENTS

    def test_iteration_and_search(self) -> None:
        root = svg.Svg(svg.Group(svg.Rect(0, 0, 1, 1, id="a"), svg.Group(svg.Rect(0, 0, 1, 1, id="b"))), svg.Circle(0, 0, 1))
        assert [e.tag for e in root.iter()] == ["svg", "g", "rect", "g", "rect", "circle"]
        assert [e.tag for e in root.iter(max_depth=1)] == ["svg", "g", "circle"]
        assert len(root.find_all("rect")) == 2
        assert root.find(svg.Circle) is not None
        assert root.find("ellipse") is None
        b = root.get_element_by_id("b")
        assert b is not None and b.root is root

    def test_text_property(self) -> None:
        t = svg.Text("Hello ", svg.TSpan("world"))
        assert t.text_content == "Hello world"
        t.text_content = "Bye "
        assert t.children == ["Bye "]
        assert t.span("!", fill="red").text_content == "!"
        assert t.text_content == "Bye !"

    def test_text_content_resets_positions(self) -> None:
        t = svg.Text("abc", x=[0, 5, 10], y=[1, 2, 3], dx=[1, 1], rotate=[10, 20])
        t.text_content = "xy"
        assert (t.get("x"), t.get("y"), t.get("dx"), t.get("rotate")) == (0, 1, None, None)
        assert len(t) == 2

    def test_container_text_is_the_factory(self) -> None:
        g = svg.group()
        label = g.text("hi", x=1, y=2)
        assert label.parent is g and g.text_content == "hi"

    def test_copy_is_deep_and_detached(self) -> None:
        g = svg.Group(svg.Rect(1, 1, 1, 1), fill="red")
        clone = svg.Svg(g).find(svg.Group).clone()  # type: ignore[union-attr]
        assert clone.parent is None
        clone.find(svg.Rect).set("x", 9)  # type: ignore[union-attr]
        assert g.find(svg.Rect).get("x") == 1  # type: ignore[union-attr]
        assert clone.find(svg.Rect).parent is clone  # type: ignore[union-attr]

    def test_repr(self) -> None:
        assert repr(svg.Circle(1, 2, 3)) == "<Circle circle cx='1' cy='2' r='3'>"

    def test_unknown_element(self) -> None:
        u = UnknownElement("blink", "x", namespace="urn:x")
        assert u.tag == "blink" and u.text_content == "x"
        assert Element.lookup("blink") is None


class TestStructure:
    def test_svg_root_defaults(self) -> None:
        root = svg.Svg.with_size(100, 50)
        assert root.view_box == svg.ViewBox(0, 0, 100, 50)
        assert root.get("version") == "1.1"
        root.view_box = "0 0 10 10"
        assert root.view_box == svg.ViewBox(0, 0, 10, 10)
        root.view_box = None
        assert root.view_box is None

    def test_defs_created_once(self) -> None:
        root = svg.Svg(svg.Rect(0, 0, 1, 1))
        assert root.defs is root.defs
        assert root[0] is root.defs

    def test_symbol_use_switch_a(self) -> None:
        sym = svg.Symbol(svg.Circle(5, 5, 5), id="dot", view_box=(0, 0, 10, 10))
        use = svg.Use(sym, 3, 4, width=10)
        assert str(use) == '<use xmlns:xlink="http://www.w3.org/1999/xlink" x="3" y="4" width="10" xlink:href="#dot"/>'
        sw = svg.elements.Switch(svg.Text("fr", system_language="fr"), svg.Text("other"))
        assert len(sw) == 2
        link = svg.A(svg.Rect(0, 0, 1, 1), href="https://example.org", target="_blank")
        assert link.get("target") == "_blank"

    def test_descriptive(self) -> None:
        assert str(svg.Title("T")) == "<title>T</title>"
        assert str(svg.Desc("a < b")) == "<desc>a &lt; b</desc>"
        assert str(svg.Title()) == "<title/>"

    def test_style_tag_accepts_style_sheet(self) -> None:
        sheet = svg.types.StyleSheet().rule("rect", fill="red")
        el = svg.StyleTag(sheet)
        assert el.css == "rect { fill:red }"
        el.css = "circle { fill: blue }"
        assert str(el) == '<style type="text/css">circle { fill: blue }</style>'

    def test_external_elements(self) -> None:
        img = svg.Image("pic.png", 0, 0, 10, 10, preserve_aspect_ratio=svg.PreserveAspectRatio(svg.types.Align.NONE))
        assert 'preserveAspectRatio="none"' in str(img)
        view = svg.elements.View(id="zoom", view_box="0 0 5 5", view_target="r")
        assert 'viewTarget="r"' in str(view)
        profile = svg.elements.ColorProfile("cmyk", "cmyk.icc", rendering_intent="perceptual")
        assert profile.get("rendering-intent") == "perceptual"

    def test_web_only_content_is_gone(self) -> None:
        assert not hasattr(svg, "Script") and not hasattr(svg, "ForeignObject") and not hasattr(svg, "Cursor")
        for name in ("onclick", "onload"):
            with pytest.raises(ValueError, match="static graphics"):
                attributes: dict[str, Any] = {name: "x"}
                svg.Rect(**attributes)
        parsed = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><foreignObject/><rect onclick="go()" cursor="help"/></svg>')
        assert isinstance(parsed.children[0], UnknownElement)
        assert parsed.find(svg.Rect).attributes == {"cursor": "help"}  # type: ignore[union-attr]
        with pytest.raises(svg.errors.SvgParseError):
            svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><rect onclick="go()"/></svg>', strictness=svg.types.Strictness.STRICT)


class TestText:
    def test_positioning_lists(self) -> None:
        t = svg.Text("abc", x=[1, 2, 3], dy=(0, 1), rotate=[10, 20], text_length=30, length_adjust="spacing")
        assert 'x="1 2 3"' in str(t) and 'rotate="10 20"' in str(t) and 'textLength="30"' in str(t)

    def test_text_path_tref_altglyph(self) -> None:
        curve = svg.Path("M0 0 C10 10 20 10 30 0", id="curve")
        tp = svg.TextPath("along", href=curve, start_offset=svg.percent(50), method="align")
        assert str(tp) == '<textPath xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="#curve" startOffset="50%" method="align">along</textPath>'
        assert str(svg.elements.TRef("#t")) == '<tref xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="#t"/>'
        alt = svg.elements.AltGlyph("x", href="#g", glyph_ref="g1", format="svg")
        assert 'glyphRef="g1"' in str(alt)
        item = svg.elements.AltGlyphItem()
        item.add(svg.elements.GlyphRef("#a", glyph_ref="a"))
        definition = svg.elements.AltGlyphDef(item, id="def")
        assert len(definition) == 1

    def test_mixed_content_stays_inline(self) -> None:
        t = svg.Text("A", svg.TSpan("B", font_weight="bold"), "C")
        assert t.to_string(xml_declaration=False) == '<text>A<tspan font-weight="bold">B</tspan>C</text>\n'


class TestFonts:
    def test_font_with_glyphs_and_kerning(self) -> None:
        font = svg.elements.Font(svg.elements.FontFace(font_family="Box", units_per_em=1000, ascent=800, descent=-200, panose_1="0 0 0 0 0 0 0 0 0 0"), horiz_adv_x=500, id="box")
        font.add(svg.elements.MissingGlyph(d="M0 0 h500 v700 h-500 z"))
        glyph = font.glyph("A", svg.path().move_to(0, 0).line_to(250, 700).line_to(500, 0).close(), glyph_name="A")
        font.add(svg.elements.HKern.pair("A", "V", 80))
        assert font.glyphs() == {"A": glyph}
        text = font.to_string(xml_declaration=False, pretty=False)
        assert 'units-per-em="1000"' in text and 'panose-1="0 0 0 0 0 0 0 0 0 0"' in text
        assert '<hkern u1="A" u2="V" k="80"/>' in text
        assert 'horiz-adv-x="500"' in text

    def test_font_face_sources(self) -> None:
        src = svg.elements.FontFaceSrc(svg.elements.FontFaceUri("fonts.svg#box", svg.elements.FontFaceFormat("svg")), svg.elements.FontFaceName("Box Regular"))
        text = str(src)
        assert '<font-face-uri xlink:href="fonts.svg#box"><font-face-format string="svg"/></font-face-uri>' in text
        assert '<font-face-name name="Box Regular"/>' in text


class TestPaintServers:
    def test_gradient_transform_property_override(self) -> None:
        grad = svg.LinearGradient(transform="rotate(45)")
        assert "gradientTransform" in grad.attributes and "transform" not in grad.attributes
        assert grad.transform.isclose("rotate(45)")
        pattern = svg.Pattern(width=10, height=10, pattern_units="userSpaceOnUse")
        pattern.transform = Transform().scale(2)
        assert str(pattern.attributes["patternTransform"]) == "scale(2)"
        pattern.transform = None
        assert "patternTransform" not in pattern.attributes
        group = svg.Group(transform="scale(3)")
        assert "transform" in group.attributes

    def test_stops(self) -> None:
        grad = svg.RadialGradient.from_stops([(0, "white"), (1, svg.Color(0, 0, 0), 0.5)], cx=0.5, r=0.5, fx=0.3)
        assert [s.get("offset") for s in grad] == [0, 1]
        assert str(grad[1]) == '<stop offset="1" stop-color="#000000" stop-opacity="0.5"/>'
        horizontal = svg.LinearGradient.horizontal("red", "green", "blue", spread_method="reflect")
        assert [s.get("offset") for s in horizontal] == [0, 0.5, 1]
        assert horizontal.get("spreadMethod") == "reflect"
        assert svg.LinearGradient.vertical("red").get("y2") == 1


class TestClipping:
    def test_clip_mask_marker(self) -> None:
        clip = svg.ClipPath(svg.Circle(5, 5, 5), clip_path_units="objectBoundingBox")
        mask = svg.Mask(svg.Rect(0, 0, 1, 1, fill="white"), mask_units="userSpaceOnUse", x=0, width=10)
        marker = svg.Marker(svg.Path("M0 0 L10 5 L0 10 z"), ref_x=10, ref_y=5, orient="auto", marker_width=4, view_box=(0, 0, 10, 10))
        shape = svg.Path("M0 0 L50 50", clip_path=clip, mask=mask, marker_end=marker)
        assert shape.get("clip-path") == clip.url
        assert shape.get("mask") == mask.url
        assert shape.get("marker-end") == marker.url
        assert 'refX="10"' in str(marker) and 'orient="auto"' in str(marker) and 'viewBox="0 0 10 10"' in str(marker)
        assert 'clipPathUnits="objectBoundingBox"' in str(clip)


class TestErrorMessages:
    def test_add_string_points_to_parse(self) -> None:
        with pytest.raises(TypeError, match=r"svg\.io\.parse"):
            svg.Document(5, 5).add("<rect/>")

    def test_string_index_points_to_ids(self) -> None:
        with pytest.raises(TypeError, match="get_element_by_id"):
            svg.group(svg.rect(0, 0, 1, 1))["x"]

    def test_suggestions_include_methods(self) -> None:
        with pytest.raises(AttributeError, match="at_length"):
            svg.path().move_to(0, 0).at_lenght  # noqa: B018

    def test_plus_with_string_is_unsupported(self) -> None:
        with pytest.raises(TypeError, match="unsupported operand"):
            svg.text("a") + "more"  # type: ignore[operator]


def test_rasterize_square_size_and_wide_int_pixels() -> None:
    import numpy as np

    assert svg.Document(5, 5).rasterize(pixels=8).shape == (8, 8, 4)
    with pytest.raises(ValueError, match="astype"):
        svg.Image(np.full((2, 2), 300, dtype=np.int16))


def test_notebook_display_is_a_fitted_standalone_svg_and_png() -> None:
    grad = svg.LinearGradient.horizontal("gold", "red")
    shape = svg.circle(30, 30, 10, fill=grad)
    text = shape._repr_svg_() or ""
    assert text.startswith("<svg") and "linearGradient" in text and 'viewBox="12 12 36 36"' in text and 'width="200"' in text
    assert shape._repr_png_()[:4] == b"\x89PNG"
    assert shape.parent is None and svg.Svg()._repr_svg_().startswith("<svg")


def test_notebook_shows_text_for_elements_that_draw_nothing() -> None:
    empty = svg.circle(30, 30, 0, fill="red")
    assert empty._repr_svg_() is None and empty._repr_png_() is None
    assert "r='0'" in repr(empty)


def test_notebook_html_keeps_text_selectable() -> None:
    html = svg.text("Copy me", x=0, y=20)._repr_html_() or ""
    assert html.startswith("<div") and "<text" in html and "Copy me" in html
    assert svg.circle(1, 1, 0)._repr_html_() is None
    doc = svg.Document(40, 20)
    doc.text("hi", x=0, y=15)
    assert "<text" in doc._repr_html_()


@pytest.mark.parametrize("element", [svg.Title("t"), svg.Desc("d"), svg.elements.Metadata(), svg.Filter(), svg.Marker()])
def test_bbox_of_an_element_without_geometry_raises(element: Element) -> None:
    with pytest.raises(AttributeError, match="no geometry"):
        _ = element.bbox
    assert getattr(element, "bbox", None) is None
    assert svg.group().bbox.empty


def test_preset_accessors_answer_attribute_and_call_forms() -> None:
    import inspect

    ring = svg.circle(10, 10, 5, fill="none", stroke="black")
    assert ring.effect.neon(animate=False) is ring.effect("neon", animate=False) is ring
    assert str(ring.path_effect.roughen(seed=2)) == str(ring.path_effect("roughen", seed=2))
    assert ring.interact("highlight") is ring.interact.button() is ring
    assert ring.animate("spin", 2).element is ring
    assert list(inspect.signature(ring.path_effect.taper).parameters) == ["widths", "samples"]
    assert {"neon", "fire"} <= set(dir(ring.effect)) and "roughen" in dir(ring.path_effect)
    with pytest.raises(AttributeError, match="did you mean 'neon'"):
        _ = ring.effect.neo
    with pytest.raises(svg.errors.UnknownNameError):
        ring.path_effect("rough")


def test_setters_return_the_element() -> None:
    box = svg.rect(0, 0, 1, 1, fill="red")
    assert box.set("stroke", "blue").update(opacity=0.5).as_role("box").inline_style() is box
    assert box.expand_style().get("fill") == "red"
def test_animate_is_typed_as_motion():
    import typing

    from svgwriter.model.elements import Element, Motion
    assert typing.get_type_hints(Element.animate.fget, localns={"Motion": Motion})["return"] is Motion


def test_remove_with_no_argument_takes_the_element_out_of_its_parent():
    import svgwriter as svg

    doc = svg.Document(10, 10)
    dot = doc.group().circle(5, 5, 2)
    dot.remove()
    assert dot.parent is None
    with pytest.raises(ValueError, match="no parent"):
        dot.remove()
    other = doc.rect(0, 0, 1, 1)
    doc.remove(other)
    assert other.parent is None
    with pytest.raises(ValueError, match="not in this document"):
        doc.remove(svg.circle(1))
