from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._presets import BROWSING


class TestPatterns:
    def test_theme_role_by_default_and_color_on_request(self) -> None:
        themed = svg.patterns.stripes()[0]
        assert themed.classes == ["role-pattern"] and themed.get("fill") == "black"
        assert svg.patterns.stripes(color="red")[0].get("fill") == "red"
        assert svg.patterns.stripes(role=None)[0].classes == []

    def test_follows_the_document_theme(self) -> None:
        doc = svg.Document(20, 20, theme="dark")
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
        assert paint[0].get("stop-color").hex == "#ff0000" and paint[-1].get("stop-color").hex == "#0000ff"
        middle = paint[len(paint.children) // 2].get("stop-color")
        assert max(middle.r, middle.g, middle.b) > 0.5

    def test_theme_gradient_follows_the_current_theme(self) -> None:
        with svg.themes.get("dark"):
            dark = svg.gradients.theme()
        assert dark[0].get("stop-color") == svg.themes.get("dark").palette.primary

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
        heads = ("arrow", "open_arrow")
        assert marker.get("orient") == ("auto-start-reverse" if name in heads else "auto")
        assert marker.get("markerWidth") == 3
        assert marker.get("markerUnits") is None

    def test_head_follows_the_theme(self) -> None:
        head = svg.markers.arrow()[0]
        assert head.classes == ["role-arrow-head"] and head.get("fill") == "black"
        doc = svg.Document(20, 20, theme="dark")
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

    def test_any_element_becomes_a_marker_sized_in_stroke_widths(self) -> None:
        doc = svg.Document(120, 40)
        line = doc.line(10, 20, 90, 20, stroke="black", stroke_width=2,
                        marker_end=svg.icon("ui.stop", size=8, filled=True, color="red"))
        marker = line.get("marker-end").element
        assert marker.tag == "marker" and marker.parent is doc.root.defs and marker.get("orient") == "auto"
        assert marker.get("markerWidth") == pytest.approx(5)  # the drawn square, one unit per stroke width
        pixels = np.asarray(doc.rasterize())
        assert pixels[20, 93, :3] == pytest.approx([1, 0, 0])  # five stroke widths wide: 85..95

    def test_a_placed_element_is_copied_into_the_marker(self) -> None:
        doc = svg.Document(40, 40)
        dot = doc.add(svg.circle(5, 5, 2))
        line = doc.line(0, 0, 30, 30, stroke="black", marker_start=dot)
        assert dot.parent is doc.root and line.get("marker-start").element[0] is not dot

    def test_size_sets_the_longer_side(self) -> None:
        marker = svg.Marker.from_element(svg.rect(0, 0, 4, 2), size=8, orient="auto-start-reverse")
        assert (marker.get("markerWidth"), marker.get("markerHeight")) == (8, 4)
        assert (marker.get("refX"), marker.get("refY"), marker.get("orient")) == (2, 1, "auto-start-reverse")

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
        doc = svg.Document(20, 20, theme="dark")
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
    assert group.get("filter").element.tag == "filter" and group.get("clip-path").element.tag == "clipPath"
    assert callable(group.filter)
