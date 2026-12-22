"""The icon catalog: every built-in icon draws inside the grid in the current color, and the registry extends it."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import svgwriter as svg
from svgwriter.errors import UnknownNameError
from svgwriter.library.icons._constants import GRID, INK

NAMES = svg.icons.list()


def test_the_catalog_has_the_four_sets() -> None:
    assert len(NAMES) >= 70
    assert {name.split(".")[0] for name in NAMES} == {"arrows", "shapes", "ui", "weather"}
    assert NAMES == sorted(NAMES)


def test_short_names_are_unique_or_reported() -> None:
    endings = [name.rsplit(".", 1)[-1] for name in NAMES if not name.startswith("shapes.")]
    assert len(endings) == len(set(endings))
    assert svg.icon("rain").name == "weather.rain"


def test_shapes_give_way_to_the_drawn_sets_for_short_names() -> None:
    assert svg.icon("heart").name == "ui.heart" and svg.icon("star").name == "ui.star"
    assert svg.icon("spiral").name == "shapes.spiral" and svg.icon("shapes.heart").name == "shapes.heart"


def test_shapes_come_from_the_path_functions() -> None:
    heart = svg.icon("shapes.heart")["heart"]
    assert heart.get("d") == svg.paths.heart(12, 12, 18).get("d")


@pytest.mark.parametrize("filled", [False, True])
@pytest.mark.parametrize("name", NAMES)
def test_every_icon_fits_the_grid_in_the_current_color(name: str, filled: bool) -> None:
    drawn = svg.icon(name, filled=filled)
    box = drawn.visual_bbox
    assert box is not None
    assert box.width > 0 and box.height > 0
    assert box.x >= 0 and box.y >= 0 and box.x + box.width <= GRID and box.y + box.height <= GRID
    paints = {str(element.get(key)) for element in drawn.iter() for key in ("fill", "stroke")
              if element.get(key) not in (None, "none")}
    assert paints == {INK}
    assert list(drawn.parts) and all(drawn.parts[name] in drawn.iter() for name in drawn.parts)


def test_size_scales_but_keeps_the_stroke_in_grid_units() -> None:
    drawn = svg.icon("ui.plus", size=48, stroke_width=1.5)
    box = drawn.bbox
    assert box is not None and box.width == pytest.approx(28)
    assert str(drawn.get("stroke-width")) == "1.5"


def test_stroke_colors_the_filled_shapes_too() -> None:
    drawn = svg.icon("heart", filled=True, stroke="tomato")
    assert str(drawn.get("color")) == "tomato" and str(drawn.get("stroke")) == INK


def test_parts_by_name_survive_a_clone() -> None:
    rain = svg.icon("rain").clone()
    assert rain["drops"].tag == "path" and rain.parts.cloud is rain[0]
    with pytest.raises(KeyError, match="'cloud', 'drops'"):
        rain["sun"]


def test_unknown_names_suggest_the_close_ones() -> None:
    with pytest.raises(UnknownNameError, match="'weather.rain'"):
        svg.icon("rian")


def test_registry_round_trip() -> None:
    @svg.registry.icon(name="zz.badge")
    def badge(*, filled: bool = False) -> dict[str, svg.Element]:
        return {"ring": svg.circle(12, 12, 8, fill="currentColor" if filled else None)}

    try:
        assert "zz.badge" in svg.icons.list() and svg.icons.get("badge") is badge
        assert str(svg.icon("badge", filled=True)["ring"].get("fill")) == INK
        with pytest.raises(ValueError, match="already registered"):
            svg.registry.icon(badge, name="zz.badge")
    finally:
        svg.registry.icon.unregister("zz.badge")
    assert "zz.badge" not in svg.icons.list()


def test_ambiguous_short_names_list_the_candidates() -> None:
    svg.registry.icon(lambda: svg.path("M4 4L20 20"), name="zz.rain")
    try:
        with pytest.raises(UnknownNameError, match="ambiguous"):
            svg.icon("rain")
        assert svg.icon("weather.rain").name == "weather.rain"
    finally:
        svg.registry.icon.unregister("zz.rain")


def test_plugins_load_from_the_entry_point_group(entry_point: Callable[..., None]) -> None:
    assert svg.registry.icon.group == "svgwriter.icon"
    entry_point(svg.registry.icon, "zz.plugin", lambda: [svg.line(4, 12, 20, 12)])
    try:
        box = svg.icon("zz.plugin").bbox
        assert box is not None and box.width == pytest.approx(16)
    finally:
        svg.registry.icon.unregister("zz.plugin")


def test_swatches_show_every_icon() -> None:
    sheet = svg.icons.swatches()
    assert sheet.height is not None and sheet.height > 800


def test_placements_share_one_symbol_per_variant() -> None:
    doc = svg.Document(120, 24)
    for index, filled in enumerate([False, False, True, True, False]):
        doc.add(svg.icon("rain", filled=filled)).translate(24 * index, 0)
    text = doc.to_string()
    assert text.count("<symbol") == 2 and text.count("<use") == 5
    assert 'id="icon-weather-rain"' in text and 'id="icon-weather-rain-filled"' in text


def test_an_icon_without_a_solid_variant_shares_the_outline_symbol() -> None:
    doc = svg.Document(48, 24)
    doc.add(svg.icon("ui.menu"))
    doc.add(svg.icon("ui.menu", filled=True))
    assert doc.to_string().count("<symbol") == 1


def test_color_reaches_the_symbol() -> None:
    doc = svg.Document(48, 24)
    doc.add(svg.icon("ui.stop", filled=True, color="red"))
    doc.add(svg.icon("ui.stop", filled=True, stroke="blue")).translate(24, 0)
    pixels = svg.ops.rasterize(doc)
    assert pixels[12, 12, :3] == pytest.approx([1, 0, 0]) and pixels[12, 36, :3] == pytest.approx([0, 0, 1])


def test_reading_a_part_copies_the_drawing_in_for_that_placement_only() -> None:
    doc = svg.Document(48, 24)
    first, second = doc.add(svg.icon("rain")), doc.add(svg.icon("rain")).translate(24, 0)
    before = svg.ops.rasterize(doc)
    box = first.visual_bbox
    first["drops"].stroke = "blue"
    assert not first.linked and second.linked
    assert first.visual_bbox == pytest.approx(box)
    first["drops"].stroke = None
    assert svg.ops.rasterize(doc) == pytest.approx(before, abs=1e-6)


def test_boxes_match_the_drawing_at_every_size() -> None:
    for size in (16, 24, 48):
        linked, inline = svg.icon("search", size, stroke_width=1.5), svg.icon("search", size, stroke_width=1.5)
        _ = inline.parts.lens
        assert linked.bbox == pytest.approx(inline.bbox) and linked.visual_bbox == pytest.approx(inline.visual_bbox)


def test_icons_reopen_as_icons_under_their_full_name() -> None:
    doc = svg.Document(48, 24)
    doc.add(svg.icon("rain", 20, color="teal"))
    edited = doc.add(svg.icon("sun")).translate(24, 0)
    edited["rays"].stroke = "orange"
    text = doc.to_string()
    assert "&quot;weather.rain&quot;" in text and text.count('svgwriter:component="icon"') == 2
    back = svg.Document.from_string(text)
    assert isinstance(back[0], svg.icons.Icon) and back[0].name == "weather.rain" and back[0].linked
    assert isinstance(back[1], svg.icons.Icon) and not back[1].linked
    assert str(back[1].parts.rays.stroke) == "orange"
    assert back.to_string() == text


def test_a_placement_whose_parts_were_only_read_reopens_with_its_own_parts() -> None:
    doc = svg.Document(24, 24)
    _ = doc.add(svg.icon("sun")).parts.rays
    back = svg.Document.from_string(doc.to_string())[0]
    assert isinstance(back, svg.icons.Icon) and not back.linked


def test_a_reopened_file_keeps_one_symbol_per_icon() -> None:
    doc = svg.Document(48, 24)
    doc.add(svg.icon("rain"))
    back = svg.Document.from_string(doc.to_string())
    back.add(svg.icon("rain")).translate(24, 0)
    assert back.to_string().count("<symbol") == 1


def test_a_taken_id_gives_the_symbol_another() -> None:
    doc = svg.Document(48, 24)
    doc.add(svg.rect(0, 0, 1, 1, id="icon-weather-rain"))
    doc.add(svg.icon("rain"))
    text = doc.to_string()
    assert text.count('id="icon-weather-rain"') == 1 and 'xlink:href="#icon-weather-rain-2"' in text


@pytest.mark.parametrize("fmt", ["pdf", "pptx", "eps", "dxf", "tikz"])
def test_icons_export_to_every_format(fmt: str) -> None:
    doc = svg.Document(48, 24)
    doc.add(svg.icon("rain", color="steelblue"))
    doc.add(svg.icon("sun", filled=True)).translate(24, 0)
    assert doc.export(fmt)


def test_an_icon_lays_out_and_fits_like_its_drawing() -> None:
    row = svg.HStack(svg.icon("rain"), svg.icon("sun"), gap=4)
    assert row.bbox is not None and row.bbox.width > 40
    target = svg.rect(0, 0, 96, 96)
    fitted = svg.icon("plus").fit(target)
    assert fitted.bbox is not None and max(fitted.bbox.width, fitted.bbox.height) == pytest.approx(96)
