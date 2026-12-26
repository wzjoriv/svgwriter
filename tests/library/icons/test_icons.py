"""The icon catalog: every built-in icon draws inside the grid in the current color, and the registry extends it."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import vecscript as vs
from vecscript.errors import UnknownNameError
from vecscript.library.icons._constants import GRID, INK

NAMES = vs.icons.list()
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
    assert all(f"``{name}.``" in (vs.icons.__doc__ or "") for name in SETS)


def test_short_names_are_unique_or_reported() -> None:
    endings = [name.rsplit(".", 1)[-1] for name in NAMES if not name.startswith("shapes.")]
    assert len(endings) == len(set(endings))
    assert vs.icon("rain").name == "weather.rain"


def test_shapes_give_way_to_the_drawn_sets_for_short_names() -> None:
    assert vs.icon("heart").name == "ui.heart" and vs.icon("star").name == "ui.star"
    assert vs.icon("spiral").name == "shapes.spiral" and vs.icon("shapes.heart").name == "shapes.heart"


def test_shapes_come_from_the_path_functions() -> None:
    heart = vs.icon("shapes.heart")["heart"]
    assert heart.get("d") == vs.paths.heart(12, 12, 18).get("d")


@pytest.mark.parametrize("filled", [False, True])
@pytest.mark.parametrize("name", NAMES)
def test_every_icon_fits_the_grid_in_the_current_color(name: str, filled: bool) -> None:
    drawn = vs.icon(name, filled=filled)
    box = drawn.visual_bbox
    assert not box.empty
    assert box.width > 0 and box.height > 0
    low, high = SAFE - 0.01, GRID - SAFE + 0.01
    assert box.x >= low and box.y >= low and box.x + box.width <= high and box.y + box.height <= high
    paints = {str(element.get(key)) for element in drawn.iter() for key in ("fill", "stroke")
              if element.get(key) not in (None, "none")}
    assert paints == {INK}
    assert list(drawn.parts) and all(drawn.parts[name] in drawn.iter() for name in drawn.parts)


def test_size_scales_but_keeps_the_stroke_in_grid_units() -> None:
    drawn = vs.icon("ui.plus", size=48, stroke_width=1.5)
    box = drawn.bbox
    assert not box.empty and box.width == pytest.approx(28)
    assert str(drawn.get("stroke-width")) == "1.5"


def test_stroke_colors_the_filled_shapes_too() -> None:
    drawn = vs.icon("heart", filled=True, stroke="tomato")
    assert str(drawn.get("color")) == "tomato" and str(drawn.get("stroke")) == INK


def test_parts_by_name_survive_a_clone() -> None:
    rain = vs.icon("rain").clone()
    assert rain["drops"].tag == "path" and rain.parts.cloud is rain[0]
    with pytest.raises(KeyError, match="'cloud', 'drops'"):
        rain["sun"]


def test_unknown_names_suggest_the_close_ones() -> None:
    with pytest.raises(UnknownNameError, match="'weather.rain'"):
        vs.icon("rian")


def test_registry_round_trip() -> None:
    @vs.registry.icon(name="zz.badge")
    def badge(*, filled: bool = False) -> dict[str, vs.Element]:
        return {"ring": vs.circle(12, 12, 8, fill="currentColor" if filled else None)}

    try:
        assert "zz.badge" in vs.icons.list() and vs.icons.get("badge") is badge
        assert str(vs.icon("badge", filled=True)["ring"].get("fill")) == INK
        with pytest.raises(ValueError, match="already registered"):
            vs.registry.icon(badge, name="zz.badge")
    finally:
        vs.registry.icon.unregister("zz.badge")
    assert "zz.badge" not in vs.icons.list()


def test_ambiguous_short_names_list_the_candidates() -> None:
    vs.registry.icon(lambda: vs.path("M4 4L20 20"), name="zz.rain")
    try:
        with pytest.raises(UnknownNameError, match="ambiguous"):
            vs.icon("rain")
        assert vs.icon("weather.rain").name == "weather.rain"
    finally:
        vs.registry.icon.unregister("zz.rain")


def test_plugins_load_from_the_entry_point_group(entry_point: Callable[..., None]) -> None:
    assert vs.registry.icon.group == "vecscript.icon"
    entry_point(vs.registry.icon, "zz.plugin", lambda: [vs.line(4, 12, 20, 12)])
    try:
        box = vs.icon("zz.plugin").bbox
        assert not box.empty and box.width == pytest.approx(16)
    finally:
        vs.registry.icon.unregister("zz.plugin")


def test_swatches_show_every_icon() -> None:
    sheet = vs.icons.swatches()
    assert sheet.height is not None and sheet.height > 800


def test_placements_share_one_symbol_per_variant() -> None:
    doc = vs.Document(120, 24)
    for index, filled in enumerate([False, False, True, True, False]):
        doc.add(vs.icon("rain", filled=filled)).translate(24 * index, 0)
    text = doc.to_string()
    assert text.count("<symbol") == 2 and text.count("<use") == 5
    assert 'id="icon-weather-rain"' in text and 'id="icon-weather-rain-filled"' in text


def test_an_icon_without_a_solid_variant_shares_the_outline_symbol() -> None:
    doc = vs.Document(48, 24)
    doc.add(vs.icon("ui.menu"))
    doc.add(vs.icon("ui.menu", filled=True))
    assert doc.to_string().count("<symbol") == 1


def test_color_reaches_the_symbol() -> None:
    doc = vs.Document(48, 24)
    doc.add(vs.icon("media.stop", filled=True, color="red"))
    doc.add(vs.icon("media.stop", filled=True, stroke="blue")).translate(24, 0)
    pixels = vs.ops.rasterize(doc)
    assert pixels[12, 12, :3] == pytest.approx([1, 0, 0]) and pixels[12, 36, :3] == pytest.approx([0, 0, 1])


def test_reading_a_part_copies_the_drawing_in_for_that_placement_only() -> None:
    doc = vs.Document(48, 24)
    first, second = doc.add(vs.icon("rain")), doc.add(vs.icon("rain")).translate(24, 0)
    before = vs.ops.rasterize(doc)
    box = first.visual_bbox
    first["drops"].stroke = "blue"
    assert not first.linked and second.linked
    assert first.visual_bbox == pytest.approx(box)
    first["drops"].stroke = None
    assert vs.ops.rasterize(doc) == pytest.approx(before, abs=1e-6)


def test_boxes_match_the_drawing_at_every_size() -> None:
    for size in (16, 24, 48):
        linked, inline = vs.icon("search", size, stroke_width=1.5), vs.icon("search", size, stroke_width=1.5)
        _ = inline.parts.lens
        assert linked.bbox == pytest.approx(inline.bbox) and linked.visual_bbox == pytest.approx(inline.visual_bbox)


def test_icons_reopen_as_icons_under_their_full_name() -> None:
    doc = vs.Document(48, 24)
    doc.add(vs.icon("rain", 20, color="teal"))
    edited = doc.add(vs.icon("sun")).translate(24, 0)
    edited["rays"].stroke = "orange"
    text = doc.to_string()
    assert "&quot;weather.rain&quot;" in text and text.count('vecscript:component="icon"') == 2
    back = vs.Document.from_string(text)
    assert isinstance(back[0], vs.icons.Icon) and back[0].name == "weather.rain" and back[0].linked
    assert isinstance(back[1], vs.icons.Icon) and not back[1].linked
    assert str(back[1].parts.rays.stroke) == "orange"
    assert back.to_string() == text


def test_a_placement_whose_parts_were_only_read_reopens_with_its_own_parts() -> None:
    doc = vs.Document(24, 24)
    _ = doc.add(vs.icon("sun")).parts.rays
    back = vs.Document.from_string(doc.to_string())[0]
    assert isinstance(back, vs.icons.Icon) and not back.linked


def test_a_reopened_file_keeps_one_symbol_per_icon() -> None:
    doc = vs.Document(48, 24)
    doc.add(vs.icon("rain"))
    back = vs.Document.from_string(doc.to_string())
    back.add(vs.icon("rain")).translate(24, 0)
    assert back.to_string().count("<symbol") == 1


def test_a_taken_id_gives_the_symbol_another() -> None:
    doc = vs.Document(48, 24)
    doc.add(vs.rect(0, 0, 1, 1, id="icon-weather-rain"))
    doc.add(vs.icon("rain"))
    text = doc.to_string()
    assert text.count('id="icon-weather-rain"') == 1 and 'xlink:href="#icon-weather-rain-2"' in text


@pytest.mark.parametrize("fmt", ["pdf", "pptx", "eps", "dxf", "tikz"])
def test_icons_export_to_every_format(fmt: str) -> None:
    doc = vs.Document(48, 24)
    doc.add(vs.icon("rain", color="steelblue"))
    doc.add(vs.icon("sun", filled=True)).translate(24, 0)
    assert doc.export(fmt)


def test_an_icon_lays_out_and_fits_like_its_drawing() -> None:
    row = vs.HStack(vs.icon("rain"), vs.icon("sun"), gap=4)
    assert not row.bbox.empty and row.bbox.width > 40
    target = vs.rect(0, 0, 96, 96)
    fitted = vs.icon("plus").fit(target)
    assert not fitted.bbox.empty and max(fitted.bbox.width, fitted.bbox.height) == pytest.approx(96)


@pytest.mark.parametrize(("name", "part", "whole"), [("ui.bell_off", "bell", "ui.bell"), ("ui.eye_off", "eye", "ui.eye"),
                                                    ("media.mic_off", "mic", "media.mic"), ("devices.wifi_off", "arcs", "devices.wifi")])
def test_struck_through_icons_break_their_lines_around_the_slash(name: str, part: str, whole: str) -> None:
    from vecscript.library.icons._draw import SLASH, SLASH_CLEARANCE

    drawn = vs.icon(name)
    assert "slash" in list(drawn.parts)
    x0, y0, x1, y1 = SLASH
    for x, y in vs.Path(str(drawn[part].get("d"))).sample(200):
        t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2)
        assert abs((x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)) / (18 * 2 ** 0.5) >= SLASH_CLEARANCE - 0.05 or not 0 <= t <= 1
    assert not vs.icon(whole).visual_bbox.empty


@pytest.mark.parametrize("name", ["ui.save", "communication.mail", "time.clock", "health.first_aid"])
def test_carved_solid_variants_show_the_mark_as_a_gap(name: str) -> None:
    solid = vs.icon(name, filled=True)
    paths = [solid[part] for part in solid.parts if str(solid[part].get("fill")) == INK]
    assert paths and all(str(path.get("fill-rule")) == "evenodd" for path in paths)
    doc = vs.Document(48, 48)
    doc.add(vs.icon(name, 48, filled=True, color="black"))
    covered = vs.ops.rasterize(doc)[..., 3].mean()
    doc = vs.Document(48, 48)
    doc.add(vs.icon(name, 48, color="black"))
    assert covered > vs.ops.rasterize(doc)[..., 3].mean()


MOVED = sorted(vs.registry.icon.renamed.items())


def test_every_moved_icon_is_listed_under_its_old_name() -> None:
    assert len(MOVED) == 17 and all(new in NAMES and old not in NAMES for old, new in MOVED)


@pytest.mark.parametrize(("old", "new"), MOVED)
def test_an_old_full_name_names_the_new_one(old: str, new: str) -> None:
    with pytest.raises(UnknownNameError, match=f"'{old}'; it is now '{new}'"):
        vs.icon(old)
    assert vs.icon(new.rsplit(".", 1)[1]).name == new


@pytest.mark.parametrize(("old", "new"), MOVED)
def test_a_file_saved_with_an_old_name_reopens_with_the_hint(old: str, new: str) -> None:
    from vecscript.errors import ComponentWarning

    doc = vs.Document(24, 24)
    doc.add(vs.icon(new))
    text = doc.to_string().replace(new, old).replace(new.replace(".", "-"), old.replace(".", "-"))
    with pytest.warns(ComponentWarning, match=f"it is now '{new}'"):
        vs.Document.from_string(text)


@pytest.mark.parametrize("size", [-3, 0, "big"])
def test_an_icon_size_is_a_positive_length(size: object) -> None:
    with pytest.raises(ValueError, match=r"an icon's size is a positive length, got"):
        vs.icon("heart", size=size)  # type: ignore[arg-type]


def test_an_icon_size_may_be_a_length() -> None:
    assert vs.icon("heart", size=vs.mm(5))[0].get("width") == vs.mm(5)


def test_layouts_measure_an_icon_by_its_square() -> None:
    walk, water = vs.icon("travel.walk", size=22), vs.icon("nature.water", size=22)
    assert walk.layout_bbox == water.layout_bbox == vs.BBox(0, 0, 22, 22)
    assert walk.bbox.width < 22
    row = vs.HStack(vs.Overlay(walk, padding=4), vs.Overlay(water, padding=4), gap=2)
    assert [child.bbox.width for child in row] == [30, 30]
    assert vs.icon("rain", size=vs.mm(6)).layout_bbox.width == pytest.approx(vs.mm(6).to_user_units())
