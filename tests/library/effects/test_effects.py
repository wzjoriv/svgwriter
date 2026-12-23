from __future__ import annotations

from typing import Any, cast

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._presets import BROWSING
from svgwriter.model.attributes.reference import FuncIRI
from svgwriter.model.elements.text import CharacterRange


def _line() -> tuple[svg.Document, svg.Text]:
    doc = svg.Document(300, 60)
    return doc, doc.text("into the cold night", x=10, y=40, font_size=24)


class TestRanges:
    def test_range_moves_onto_a_layer_above(self) -> None:
        doc, line = _line()
        layer = line[9:13].effect("ice")
        assert isinstance(layer, svg.Text)
        assert doc.root.children.index(layer) == doc.root.children.index(line) + 1
        assert line.characters == layer.characters == "into the cold night"
        shown = ["".join(map(str, span.children)) for span in line.find_all(svg.TSpan)
                 if span.get("visibility") == "hidden"]
        assert shown == ["cold"]

    def test_stays_text(self) -> None:
        doc, line = _line()
        svg.effects.fire(cast("CharacterRange", line[0:4]))
        assert doc.root.find(svg.Path) is None and len(doc.root.find_all(svg.Text)) == 2

    def test_effects_on_two_ranges(self) -> None:
        doc, line = _line()
        line[0:4].effect("smoke")
        line[9:13].effect("snow")
        assert len(doc.root.find_all(svg.Text)) == 3

    def test_effect_paint_wins_over_a_role(self) -> None:
        doc, line = _line()
        line.as_role("text")
        layer = line[9:13].effect("metal")
        assert not layer.has("fill") and str(layer.style["fill"]).startswith("url(")

    def test_unplaced_range_joins_with_its_text(self) -> None:
        line = svg.text("loose", x=0, y=0)
        layer = line[0:2].effect("fire")
        assert isinstance(layer, svg.Text) and layer.parent is None
        doc = svg.Document(100, 20)
        doc.add(line)
        assert layer.parent is line.parent
        assert line.parent is not None
        siblings = line.parent.children
        assert siblings.index(layer) == siblings.index(line) + 1

    def test_same_range_reuses_its_layer(self) -> None:
        doc, line = _line()
        first = line[9:13].effect("ice", animate=False)
        assert line[9:13].effect("neon", animate=False) is first
        assert len(doc.root.find_all(svg.Text)) == 2

    @pytest.mark.parametrize("name", ["snow", "ice", "metal"])
    def test_range_renders_whole_glyphs(self, name: str) -> None:
        # The outlined runs used to repeat the layer's filter, sized to the visible run alone, which clipped it.
        def inked(doc: svg.Document) -> np.ndarray:
            return np.flatnonzero((doc.rasterize()[..., 3] > 0.15).any(axis=0))

        head = svg.Document(200, 80)
        head.text("sn", x=10, y=60, font_size=60)
        doc = svg.Document(200, 80)
        line = doc.text("snow", x=10, y=60, font_size=60)
        line[2:4].effect(name, animate=False)
        edge = inked(head)[-1]
        columns = inked(doc)
        assert columns[columns > edge + 1][0] <= edge + 6

    def test_unknown_effect_suggests(self) -> None:
        _, line = _line()
        with pytest.raises(KeyError, match="did you mean 'fire'"):
            line.effect("fir")

    def test_ids_are_not_duplicated(self) -> None:
        doc = svg.Document(300, 60)
        line = doc.text("Hello world", x=0, y=30, id="greeting")
        layer = line[6:11].effect("neon")
        assert line.id == "greeting" and layer.id != "greeting"


class TestAnimation:
    @pytest.mark.parametrize("name", [n for n in svg.effects.__all__ if n not in BROWSING])
    def test_animates_unless_asked_not_to(self, name: str) -> None:
        still_doc, still = _line()
        moving_doc, moving = _line()
        getattr(svg.effects, name)(still, animate=False)
        getattr(svg.effects, name)(moving)
        assert "<animate" not in still_doc.to_string()
        assert "<animate" in moving_doc.to_string()

    def test_frames_differ_over_time(self) -> None:
        doc, line = _line()
        svg.effects.glitch(line)
        first, later = np.asarray(doc.snapshot(0).rasterize()), np.asarray(doc.snapshot(0.5).rasterize())
        assert (first != later).any()

    def test_user_effect_works_on_ranges(self) -> None:
        @svg.registry.effect
        def ink(text: svg.Text, *, color: str = "navy") -> None:
            text.fill = color

        try:
            _, line = _line()
            assert line[0:4].effect("ink", color="red").get("fill") == "red"
        finally:
            svg.registry.effect.unregister("ink")


EFFECT_NAMES = ("fire", "ice", "smoke", "metal", "wind", "snow", "neon", "glitch", "hologram", "crt", "paper_cutout",
                "rainbow")


class TestAnyElement:
    @pytest.mark.parametrize("name", EFFECT_NAMES)
    def test_shapes_groups_and_images(self, name: str) -> None:
        doc = svg.Document(200, 120)
        targets = [doc.rect(10, 10, 60, 30), doc.circle(120, 30, 20), doc.group(), doc.add(svg.Image(np.ones((4, 4, 3))))]
        targets[2].add(svg.circle(40, 90, 10))
        for target in targets:
            assert target.effect(name) is target and target.get("filter") is not None
        assert doc.rasterize(scale=0.5).shape == (60, 100, 4)

    def test_sized_to_the_bounding_box(self) -> None:
        small = svg.effects.neon(svg.circle(0, 0, 10), animate=False).get("filter").element
        large = svg.effects.neon(svg.circle(0, 0, 40), animate=False).get("filter").element
        assert large.get("width") == pytest.approx(4 * small.get("width"))
        blurs = [child.get("stdDeviation") for child in large if child.tag == "feGaussianBlur"]
        assert blurs == [4 * child.get("stdDeviation") for child in small if child.tag == "feGaussianBlur"]

    def test_text_keeps_its_glyph_sizing(self) -> None:
        tall = svg.text("Wide words here", x=0, y=40, font_size=32)
        area = svg.effects.fire(tall).get("filter").element
        box = tall._local_visible_bbox
        assert area.get("filterUnits") is None   # relative to the text's own box: follows any font
        assert box is not None and tall.local_bbox is not None
        assert area.get("height") == pytest.approx(2.8 * box.height / tall.local_bbox.height, abs=0.01)

    def test_text_region_is_relative_to_the_text(self) -> None:
        line = svg.text("Star Drift", x=0, y=40, font_size=32)
        area = svg.effects.fire(line[5:10]).get("filter").element
        assert area.get("filterUnits") is None
        assert 0.3 < area.get("x") < 0.6 and area.get("width") < 0.9

    def test_not_an_element(self) -> None:
        with pytest.raises(TypeError, match="effects apply to an element or a range of a text"):
            svg.effects.fire("hot")

    def test_unknown_name_suggests(self) -> None:
        with pytest.raises(svg.errors.UnknownNameError, match="did you mean 'neon'"):
            svg.rect(0, 0, 1, 1).effect("nein")


def _filter_tags(element: svg.Element) -> list[str]:
    return [child.tag for child in element.get("filter").element.iter()]


class TestFiltersAsEffects:
    @pytest.mark.parametrize("name", [name for name in svg.filters.__all__ if name not in svg.effects.__all__ and name not in BROWSING])
    def test_every_filter_is_an_effect_setting_it(self, name: str) -> None:
        by_effect = svg.Document(60, 40)
        dot = by_effect.circle(20, 20, 10, fill="teal")
        assert dot.effect(name) is dot and getattr(svg.circle(0, 0, 1).effect, name)().tag == "circle"
        direct = svg.Document(60, 40)
        direct.circle(20, 20, 10, fill="teal", filter=getattr(svg.filters, name)())
        assert by_effect.to_string() == direct.to_string()

    def test_numbering_ignores_the_ids_other_documents_drew(self) -> None:
        from svgwriter._internal._ids import next_id

        def render() -> str:
            doc = svg.Document(60, 40)
            doc.circle(20, 20, 10).effect.chromatic_aberration()
            return doc.to_string()

        next_id.reset()
        cold = render()
        for _ in range(7):
            next_id("feColorMatrix")
        assert render() == cold
        assert 'in2="feColorMatrix2-out"' in cold

    def test_options_reach_the_filter(self) -> None:
        dot = svg.circle(20, 20, 10).effect.glow(5, color="gold")
        tags = [(child.tag, child.get("stdDeviation"), child.get("flood-color")) for child in dot.get("filter").element]
        assert tags == [(child.tag, child.get("stdDeviation"), child.get("flood-color"))
                        for child in svg.filters.glow(5, color="gold")]

    def test_listed_with_signatures(self) -> None:
        import inspect

        accessor = svg.circle(0, 0, 1).effect
        assert {"glow", "glitch", "blur"} <= set(dir(accessor)) & set(svg.registry.effect.list()) & set(dir(svg.effects))
        assert list(inspect.signature(accessor.glow).parameters)[:2] == ["radius", "color"]
        assert "glow" in repr(accessor)

    def test_on_a_range_of_text(self) -> None:
        _, line = _line()
        layer = line[9:13].effect.blur(1)
        assert layer is not line and _filter_tags(layer)[1] == "feGaussianBlur"

    def test_filters_registered_later_answer(self) -> None:
        @svg.registry.filter
        def haze(amount: float = 2.0) -> svg.Filter:
            return svg.Filter(svg.elements.FeGaussianBlur(amount))

        try:
            dot = svg.circle(5, 5, 4).effect("haze", 3)
            assert dot.get("filter").element.children[0].get("stdDeviation") == 3
            assert "haze" in dir(dot.effect) and svg.effects.haze(svg.rect(0, 0, 2, 2)).tag == "rect"

            @svg.registry.filter(name="haze", replace=True)
            def thicker(amount: float = 2.0) -> svg.Filter:
                return svg.Filter(svg.elements.FeMorphology("dilate", amount))

            assert svg.circle(5, 5, 4).effect.haze().get("filter").element.children[0].tag == "feMorphology"
        finally:
            svg.registry.filter.unregister("haze")
        with pytest.raises(AttributeError):
            svg.circle(5, 5, 4).effect.haze  # noqa: B018

    def test_an_effect_wins_over_a_filter_of_its_name(self) -> None:
        @svg.registry.effect(name="blur")
        def tinted_blur(element: svg.Element) -> None:
            element.fill = "red"
            element.filter = svg.filters.blur(1)

        try:
            dot = svg.circle(5, 5, 4).effect.blur()
            assert dot.get("fill") == "red"
        finally:
            svg.registry.effect.unregister("blur")
        assert svg.circle(5, 5, 4).effect.blur().get("fill") is None


class TestNeonBuildsOnTheFilter:
    def test_effect_includes_the_filter_and_adds_paint_and_flicker(self) -> None:
        dot = svg.circle(0, 0, 16).effect.neon(color="deeppink")
        effect_tags = [child.tag for child in dot.get("filter").element]
        filter_tags = [child.tag for child in svg.filters.neon("deeppink")]
        assert effect_tags == filter_tags
        assert cast(svg.Color, dot.stroke).hex == "#ff1493" and dot.find(svg.Animate).get("attributeName") == "opacity"

    def test_follows_a_replaced_neon_filter(self) -> None:
        @svg.registry.filter(name="neon", replace=True)
        def plain(color: object = None, *, blur: float = 1, **kwargs: Any) -> svg.Filter:
            return svg.Filter(svg.elements.FeGaussianBlur(blur), **kwargs)

        try:
            dot = svg.circle(0, 0, 16).effect.neon(animate=False)
            assert [child.tag for child in dot.get("filter").element] == ["feGaussianBlur"]
        finally:
            svg.registry.filter.unregister("neon")


LOOKS = ("glass", "embossed_metal", "sticker", "retro_print", "spotlight_sweep")


class TestCombinedLooks:
    def test_glass(self) -> None:
        card = svg.rect(0, 0, 120, 80, rx=10).effect.glass(tint="white")
        assert card.fill.element.tag == "linearGradient" and card.stroke is not None
        assert "feOffset" in _filter_tags(card) and card.fill.element.find(svg.Animate) is not None

    def test_embossed(self) -> None:
        badge = svg.circle(40, 40, 30).effect.embossed_metal(base="gold")
        tags = _filter_tags(badge)
        assert badge.fill.element.tag == "linearGradient"
        assert {"feSpecularLighting", "feTurbulence", "feDistantLight", "animate"} <= set(tags)

    def test_sticker(self) -> None:
        label = svg.text("NEW", x=0, y=30, font_size=30).effect.sticker(color="tomato")
        assert label.get("paint-order") == "stroke" and cast(svg.Color, label.fill).hex == "#ff6347"
        assert label.stroke.hex == "#ffffff" and "feOffset" in _filter_tags(label)

    def test_sticker_keeps_its_fill(self) -> None:
        assert svg.rect(0, 0, 10, 10, fill="navy").effect.sticker().fill.hex == "#000080"

    def test_retro_print(self) -> None:
        poster = svg.rect(0, 0, 80, 40).effect.retro_print(ink="crimson", seed=2)
        assert poster.fill.element.tag == "pattern"
        turbulence = poster.get("filter").element.find(svg.elements.FeTurbulence)
        assert turbulence.get("seed") == 2 and turbulence.find(svg.Animate).get("values") == "2;3;4;5"

    def test_spotlight_sweeps(self) -> None:
        stage = svg.rect(0, 0, 80, 40).effect.spotlight_sweep()
        lamp = stage.get("filter").element.find(svg.elements.FeSpotLight)
        assert {child.get("attributeName") for child in lamp.children} == {"x", "pointsAtX"}

    def test_colors_follow_the_theme(self) -> None:
        with svg.themes.get("default").dark:
            accent = svg.Theme.current().palette.primary
            poster = svg.rect(0, 0, 80, 40).effect.retro_print()
        assert poster.stroke.hex == accent.hex != svg.Theme.current().palette.primary.hex

    @pytest.mark.parametrize("name", LOOKS)
    def test_renders_and_moves(self, name: str) -> None:
        doc = svg.Document(160, 100)
        doc.rect(0, 0, 160, 100, fill="#7c3aed")
        doc.rect(20, 15, 120, 70, rx=10, fill="#0ea5e9").effect(name)
        doc.text("Hi", x=60, y=60, font_size=24).effect(name)
        first, later = (svg.Document.from_string(doc.snapshot(time).to_string()).rasterize() for time in (0, 1.0))
        assert first.shape == (100, 160, 4) and (first != later).any()


def _referenced(value: object) -> svg.Element:
    """The element a ``url(#...)`` value such as a fill or filter points at."""
    assert isinstance(value, FuncIRI) and value.element is not None
    return value.element


def _color(element: svg.Element) -> str:
    """The hex color *element* is filled with."""
    paint = element.fill
    assert isinstance(paint, svg.Color)
    return paint.hex


class TestFinishes:
    @pytest.mark.parametrize("name", ["hologram", "rainbow"])
    def test_colors_drift_across_the_element(self, name: str) -> None:
        doc = svg.Document(120, 60)
        card = doc.rect(10, 10, 100, 40, id="card")
        getattr(svg.effects, name)(card, colors=["red", "blue", "red"])
        sheet = _referenced(card.fill)
        assert sheet.find_all(svg.AnimateTransform)[0].get("attributeName") == "gradientTransform"
        assert np.abs(doc.snapshot(0).rasterize() - doc.snapshot(1).rasterize()).max() > 0.1

    def test_hologram_and_crt_draw_scan_lines(self) -> None:
        for name in ("hologram", "crt"):
            shown = getattr(svg.effects, name)(svg.rect(0, 0, 60, 40), animate=False)
            assert "feTile" in [child.tag for child in _referenced(shown.get("filter")).iter()]

    def test_crt_keeps_the_element_colors(self) -> None:
        assert _color(svg.effects.crt(svg.rect(0, 0, 60, 40, fill="lime"), animate=False)) == "#00ff00"

    def test_paper_cutout_takes_a_color_or_keeps_the_fill(self) -> None:
        assert _color(svg.effects.paper_cutout(svg.rect(0, 0, 60, 40, fill="gold"), animate=False)) == "#ffd700"
        assert _color(svg.effects.paper_cutout(svg.rect(0, 0, 60, 40, fill="gold"), color="navy", animate=False)) == "#000080"
        lifted = svg.effects.paper_cutout(svg.rect(0, 0, 60, 40))
        offset = _referenced(lifted.get("filter")).find_all(svg.elements.FeOffset)[0]
        assert offset.find_all(svg.Animate)[0].get("attributeName") == "dy"
