"""The icon catalog: every built-in icon draws inside the grid in the current color, and the registry extends it."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import svgwriter as svg
from svgwriter.errors import UnknownNameError
from svgwriter.library.icons._constants import GRID, INK

NAMES = svg.icons.list()


def test_the_catalog_has_the_three_sets() -> None:
    assert len(NAMES) >= 60
    assert {name.split(".")[0] for name in NAMES} == {"arrows", "ui", "weather"}
    assert NAMES == sorted(NAMES)


def test_short_names_are_unique_or_reported() -> None:
    endings = [name.rsplit(".", 1)[-1] for name in NAMES]
    assert len(endings) == len(set(endings))
    assert svg.icon("rain").name == "weather.rain"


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
    assert drawn.parts and all(part in drawn.iter() for part in drawn.parts.values())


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
    assert rain["drops"].tag == "path" and rain[0].tag == "g"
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
