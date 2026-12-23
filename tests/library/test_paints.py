from __future__ import annotations

from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._presets import BROWSING


def _got(element: svg.Element, name: str) -> Any:
    value = element.get(name)
    assert value is not None, name
    return value


class TestPatterns:
    def test_theme_role_by_default_and_color_on_request(self) -> None:
        themed = svg.patterns.stripes()[0]
        assert themed.classes == ["role-pattern"] and themed.get("fill") == "black"
        assert svg.patterns.stripes(color="red")[0].get("fill") == "red"
        assert svg.patterns.stripes(role=None)[0].classes == []

    def test_follows_the_document_theme(self) -> None:
        doc = svg.Document(20, 20, color_scheme="dark")
        doc.rect(0, 0, 20, 20, fill=svg.patterns.dots())
        assert ".role-pattern {" in doc.to_string()

    def test_lands_in_defs(self) -> None:
        doc = svg.Document(20, 20)
        doc.rect(0, 0, 20, 20, fill=svg.patterns.checker())
        assert doc.root.defs[0].tag == "pattern"

    def test_background_and_angle(self) -> None:
        tile = svg.patterns.hatch(angle=30, background="white")
        assert tile[0].get("fill") == "white" and tile.get("patternTransform") == "rotate(30)"

    def test_noise_is_deterministic(self) -> None:
        assert str(svg.patterns.noise(seed=5)) == str(svg.patterns.noise(seed=5))
        assert str(svg.patterns.noise(seed=5)) != str(svg.patterns.noise(seed=6))


class TestGradients:
    def test_oklch_samples_keep_ends_and_stay_vivid(self) -> None:
        paint = svg.gradients.blend("red", "blue")
        assert _got(paint[0], "stop-color").hex == "#ff0000" and _got(paint[-1], "stop-color").hex == "#0000ff"
        middle = _got(paint[len(paint.children) // 2], "stop-color")
        assert max(middle.r, middle.g, middle.b) > 0.5

    def test_theme_gradient_follows_the_current_theme(self) -> None:
        with svg.themes.get("default").dark:
            dark = svg.gradients.theme()
        assert _got(dark[0], "stop-color") == svg.themes.get("default").dark.palette.primary

    def test_angle_sets_the_direction(self) -> None:
        down = svg.gradients.blend("red", "blue", angle=90)
        assert (down.get("x1"), down.get("y1"), down.get("x2"), down.get("y2")) == (0.5, 0.0, 0.5, 1.0)

    def test_mesh_rejects_extra_corners(self) -> None:
        with pytest.raises(ValueError, match="up to 4"):
            svg.gradients.mesh(*["red"] * 5)


class TestMarkers:
    @pytest.mark.parametrize("name", [n for n in svg.markers.__all__ if n not in BROWSING])
    def test_sized_by_stroke_and_oriented(self, name: str) -> None:
        marker = getattr(svg.markers, name)(3)
        heads = ("arrow", "open_arrow", "swept_arrow", "harpoon", "hollow_arrow", "hollow_diamond", "crow_foot")
        assert marker.get("orient") == ("auto-start-reverse" if name in heads else "auto")
        assert marker.get("markerHeight") == 3 and marker.get("markerWidth") == (4.8 if name == "crow_foot" else 3)
        assert marker.get("markerUnits") is None

    def test_head_follows_the_theme(self) -> None:
        head = svg.markers.arrow()[0]
        assert head.classes == ["role-arrow-head"] and head.get("fill") == "black"
        doc = svg.Document(20, 20, color_scheme="dark")
        doc.path("M0 0 L10 10", stroke="white", marker_end=svg.markers.arrow())
        assert ".role-arrow-head { fill:#e5e7eb" in doc.to_string()

    @pytest.mark.parametrize("name", ["arrow", "open_arrow"])
    @pytest.mark.parametrize("cap", ["butt", "round"])
    @pytest.mark.parametrize("start", [False, True])
    def test_head_hides_the_end_of_a_thick_line(self, name: str, cap: str, start: bool) -> None:
        doc = svg.Document(140, 40)
        head = getattr(svg.markers, name)(color="red")
        ends = {"marker_start": head} if start else {"marker_end": head}
        doc.line(*((120, 20, 20, 20) if start else (20, 20, 120, 20)), stroke="blue", stroke_width=8,
                 stroke_linecap=cap, **ends)
        pixels = np.asarray(doc.rasterize(scale=4))
        blue = (pixels[..., 2] > 0.5) & (pixels[..., 0] < 0.25) & (pixels[..., 3] > 0.5)
        assert np.nonzero(blue.any(axis=0))[0].max() < 4 * (120 - 8)  # the line stops well inside the head
        red = (pixels[..., 0] > 0.5) & (pixels[..., 2] < 0.25) & (pixels[..., 3] > 0.5)
        tip = np.nonzero(red.any(axis=0))[0].max()
        assert 4 * 120 < tip <= 4 * (120 + 8 * 1.2)  # the tip reaches about one stroke width past the end

    def test_a_marker_fits_its_children_to_an_anchor_and_a_size(self) -> None:
        head = svg.Marker(svg.polygon([(0, 0), (6, 3), (0, 6)]), anchor="end", size=4)
        assert (head.get("refX"), head.get("refY")) == (6, 3)
        assert (head.get("markerWidth"), head.get("markerHeight")) == (4, 4)
        assert head.get("viewBox") == svg.ViewBox(0, 0, 6, 6)
        wide = svg.Marker(svg.rect(0, 0, 4, 2), anchor="start")
        assert (wide.get("refX"), wide.get("refY"), wide.get("markerWidth"), wide.get("markerHeight")) == (0, 1, 4, 2)
        assert svg.Marker(svg.rect(0, 0, 4, 2), anchor=(1, 2)).get("refX") == 1
        assert svg.Marker(svg.rect(0, 0, 4, 2), size=8).get("refX") == 2  # centered when only the size is given

    def test_a_marker_without_anchor_or_size_is_as_given(self) -> None:
        plain = svg.Marker(svg.circle(0, 0, 2), ref_x=1, marker_width=4)
        assert plain.get("viewBox") is None and plain.get("refX") == 1 and plain.get("markerWidth") == 4

    @pytest.mark.parametrize(("children", "size", "match"), [((), None, "paint nothing"),
                                                             ((svg.circle(0, 0, 1),), 0, "positive")])
    def test_fitting_needs_something_to_fit(self, children: tuple[svg.Element, ...], size: float | None,
                                            match: str) -> None:
        with pytest.raises(ValueError, match=match):
            svg.Marker(*children, anchor="center", size=size)

    def test_any_element_becomes_a_centered_marker_five_stroke_widths_across(self) -> None:
        doc = svg.Document(120, 40)
        line = doc.line(10, 20, 90, 20, stroke="black", stroke_width=2,
                        marker_end=svg.icon("media.stop", filled=True, color="red"))
        marker = _got(line, "marker-end").element
        assert marker.tag == "marker" and marker.parent is doc.root.defs and marker.get("orient") == "auto"
        assert max(marker.get("markerWidth"), marker.get("markerHeight")) == pytest.approx(5)
        pixels = np.asarray(doc.rasterize())
        assert pixels[20, 94, :3] == pytest.approx([1, 0, 0])  # five stroke widths across the end: 85..95
        assert pixels[20, 97, 3] == 0

    def test_an_element_marker_follows_the_line_color(self) -> None:
        doc = svg.Document(120, 40)
        heart = svg.icon("media.stop", filled=True)
        doc.line(10, 10, 90, 10, stroke="red", stroke_width=2, marker_end=heart)
        doc.line(10, 30, 90, 30, stroke="blue", stroke_width=2, marker_end=heart)
        doc.line(10, 20, 90, 20, stroke="green", stroke_width=2, marker_end=svg.rect(0, 0, 4, 4))
        doc.line(10, 36, 90, 36, stroke="green", stroke_width=2, marker_end=svg.rect(0, 0, 4, 4, fill="orange"))
        pixels = np.asarray(doc.rasterize())
        assert pixels[10, 93, :3] == pytest.approx([1, 0, 0]) and pixels[30, 93, :3] == pytest.approx([0, 0, 1])
        assert pixels[20, 93, :3] == pytest.approx(svg.Color.from_string("green").rgb, abs=0.01)
        assert pixels[36, 93, :3] == pytest.approx(svg.Color.from_string("orange").rgb, abs=0.01)

    def test_a_placed_element_is_copied_into_the_marker(self) -> None:
        doc = svg.Document(40, 40)
        dot = doc.add(svg.circle(5, 5, 2))
        line = doc.line(0, 0, 30, 30, stroke="black", marker_start=dot)
        assert dot.parent is doc.root and _got(line, "marker-start").element[0] is not dot

    def test_one_marker_per_document_for_the_same_or_equal_elements(self) -> None:
        doc = svg.Document(100, 100)
        dot = svg.circle(0, 0, 2)
        for y in (10, 20, 30):
            doc.line(0, y, 90, y, stroke="black", marker_end=dot)
        doc.line(0, 40, 90, 40, stroke="black", marker_end=svg.circle(0, 0, 2))
        doc.line(0, 50, 90, 50, stroke="black", marker_end=svg.circle(0, 0, 3))
        assert doc.to_string().count("<marker") == 2

    def test_icon_markers_share_the_icons_symbol(self) -> None:
        doc = svg.Document(100, 100)
        doc.add(svg.icon("heart"))
        doc.line(0, 50, 90, 50, stroke="red", marker_end=svg.icon("heart", filled=True))
        doc.line(0, 70, 90, 70, stroke="blue", marker_end=svg.icon("heart", filled=True))
        doc.line(0, 90, 90, 90, stroke="blue", marker_start=svg.icon("heart"))
        text = doc.to_string()
        assert text.count('<symbol id="icon-ui-heart"') == 1 and text.count('<symbol id="icon-ui-heart-filled"') == 1
        assert text.count("<marker") == 3  # the filled heart in red and in blue, the outline in blue

    @pytest.mark.parametrize(("value", "error", "match"), [
        (svg.LinearGradient(), TypeError, "draws nothing"),
        (svg.Symbol(svg.circle(0, 0, 1)), TypeError, "svg.Use"),
        (svg.Group(), ValueError, "no area"),
    ])
    def test_what_cannot_be_a_marker_says_so(self, value: svg.Element, error: type, match: str) -> None:
        with pytest.raises(error, match=match):
            svg.line(0, 0, 10, 10, marker_mid=value)


class TestFilters:
    def test_drop_shadow_is_a_valid_graph(self) -> None:
        shadow = svg.filters.drop_shadow(3, 3, blur=2, color="navy", opacity=0.4, id="shadow")
        results = {p.get("result") for p in shadow.primitives if p.has("result")}
        inputs = ({p.get("in") for p in shadow.iter() if p.has("in")}
                  | {p.get("in2") for p in shadow.iter() if p.has("in2")})
        assert inputs <= results | {svg.types.StandardInput.SOURCE_ALPHA, svg.types.StandardInput.SOURCE_GRAPHIC}

    def test_shadow_color_follows_the_theme(self) -> None:
        doc = svg.Document(20, 20, color_scheme="dark")
        doc.rect(0, 0, 10, 10, filter=svg.filters.drop_shadow())
        assert ".role-filter-shadow { flood-color:" in doc.to_string()

    def test_long_shadow_covers_its_length(self) -> None:
        offsets = [p for p in svg.filters.long_shadow(angle=0, length=10) if p.tag == "feOffset"]
        assert sum(float(str(p.get("dx"))) for p in offsets) == pytest.approx(10)

    def test_goo_bridges_nearby_shapes(self) -> None:
        doc = svg.Document(80, 40)
        with doc.group() as blobs:
            doc.circle(28, 20, 9, fill="teal")
            doc.circle(52, 20, 9, fill="teal")
        plain = np.asarray(doc.rasterize())
        blobs.filter = svg.filters.goo(8)
        gooey = np.asarray(doc.rasterize())
        assert plain[20, 40, 3] == 0 and gooey[20, 40, 3] > 0


def test_assigning_a_shortcut_name_sets_the_attribute() -> None:
    group = svg.group(svg.circle(0, 0, 1))
    group.filter = svg.filters.blur()
    group.clip_path = svg.ClipPath(svg.rect(0, 0, 1, 1))
    assert _got(group, "filter").element.tag == "filter" and _got(group, "clip-path").element.tag == "clipPath"
    assert callable(group.filter)
