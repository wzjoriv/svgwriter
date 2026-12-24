"""The icon catalog: every built-in icon draws inside the grid in the current color, and the registry extends it."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import svgwriter as svg
from svgwriter.errors import UnknownNameError
from svgwriter.library.icons._constants import GRID, INK

NAMES = svg.icons.list()
SETS = {"arrows", "commerce", "communication", "data", "devices", "education", "files", "health", "layout", "media", "nature",
        "people", "shapes", "social", "text", "time", "travel", "ui", "weather"}
SAFE = 1.0
"""How far every painted edge stays inside the grid."""


def test_the_catalog_has_every_set() -> None:
    assert len(NAMES) >= 250
    assert {name.split(".")[0] for name in NAMES} == SETS
    assert NAMES == sorted(NAMES) and len(NAMES) == len(set(NAMES))
    assert all(name.count(".") == 1 and name.split(".")[1].isidentifier() and name == name.lower() for name in NAMES)


def test_every_set_is_named_in_the_catalog_docs() -> None:
    assert all(f"``{name}.``" in (svg.icons.__doc__ or "") for name in SETS)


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
    low, high = SAFE - 0.01, GRID - SAFE + 0.01
    assert box.x >= low and box.y >= low and box.x + box.width <= high and box.y + box.height <= high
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
    doc.add(svg.icon("media.stop", filled=True, color="red"))
    doc.add(svg.icon("media.stop", filled=True, stroke="blue")).translate(24, 0)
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


@pytest.mark.parametrize(("name", "part", "whole"), [("ui.bell_off", "bell", "ui.bell"), ("ui.eye_off", "eye", "ui.eye"),
                                                    ("media.mic_off", "mic", "media.mic"), ("devices.wifi_off", "arcs", "devices.wifi")])
def test_struck_through_icons_break_their_lines_around_the_slash(name: str, part: str, whole: str) -> None:
    from svgwriter.library.icons._draw import SLASH, SLASH_CLEARANCE

    drawn = svg.icon(name)
    assert "slash" in list(drawn.parts)
    x0, y0, x1, y1 = SLASH
    for x, y in svg.Path(str(drawn[part].get("d"))).sample(200):
        t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2)
        assert abs((x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)) / (18 * 2 ** 0.5) >= SLASH_CLEARANCE - 0.05 or not 0 <= t <= 1
    assert svg.icon(whole).visual_bbox is not None


@pytest.mark.parametrize("name", ["ui.save", "communication.mail", "time.clock", "health.first_aid"])
def test_carved_solid_variants_show_the_mark_as_a_gap(name: str) -> None:
    solid = svg.icon(name, filled=True)
    paths = [solid[part] for part in solid.parts if str(solid[part].get("fill")) == INK]
    assert paths and all(str(path.get("fill-rule")) == "evenodd" for path in paths)
    doc = svg.Document(48, 48)
    doc.add(svg.icon(name, 48, filled=True, color="black"))
    covered = svg.ops.rasterize(doc)[..., 3].mean()
    doc = svg.Document(48, 48)
    doc.add(svg.icon(name, 48, color="black"))
    assert covered > svg.ops.rasterize(doc)[..., 3].mean()


MOVED = sorted(svg.registry.icon.renamed.items())


def test_every_moved_icon_is_listed_under_its_old_name() -> None:
    assert len(MOVED) == 17 and all(new in NAMES and old not in NAMES for old, new in MOVED)


@pytest.mark.parametrize(("old", "new"), MOVED)
def test_an_old_full_name_names_the_new_one(old: str, new: str) -> None:
    with pytest.raises(UnknownNameError, match=f"'{old}'; it is now '{new}'"):
        svg.icon(old)
    assert svg.icon(new.rsplit(".", 1)[1]).name == new


@pytest.mark.parametrize(("old", "new"), MOVED)
def test_a_file_saved_with_an_old_name_reopens_with_the_hint(old: str, new: str) -> None:
    from svgwriter.errors import ComponentWarning

    doc = svg.Document(24, 24)
    doc.add(svg.icon(new))
    text = doc.to_string().replace(new, old).replace(new.replace(".", "-"), old.replace(".", "-"))
    with pytest.warns(ComponentWarning, match=f"it is now '{new}'"):
        svg.Document.from_string(text)


@pytest.mark.parametrize("size", [-3, 0, "big"])
def test_an_icon_size_is_a_positive_length(size: object) -> None:
    with pytest.raises(ValueError, match=r"an icon's size is a positive length, got"):
        svg.icon("heart", size=size)  # type: ignore[arg-type]


def test_an_icon_size_may_be_a_length() -> None:
    assert svg.icon("heart", size=svg.mm(5))[0].get("width") == svg.mm(5)
