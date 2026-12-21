"""svg.colors.Ramp: reading colors at values, stops, spaces, gradients, the registry and saving in components."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.color.ramp import as_ramp

pytestmark = pytest.mark.pure

Ramp = svg.colors.Ramp


def test_the_ends_and_stops_give_their_own_colors() -> None:
    ramp = Ramp(["navy", "gold", "red"], stops=[-10, 20, 35])
    assert [color.hex for color in ramp.at([-10, 20, 35])] == ["#000080", "#ffd700", "#ff0000"]
    assert ramp.at(-50).hex == "#000080" and ramp.at(99).hex == "#ff0000"


def test_a_number_gives_a_color_and_an_array_a_color_array_of_its_shape() -> None:
    ramp = Ramp(["black", "white"])
    assert isinstance(ramp.at(0.5), svg.Color) and ramp.at(0.5).shape == ()
    assert ramp.at(np.zeros((3, 4))).shape == (3, 4)
    assert ramp.at(np.zeros((3, 4))).rgb.shape == (3, 4, 3)


def test_the_space_sets_how_colors_blend() -> None:
    srgb = Ramp(["red", "blue"], space="srgb").at(0.5)
    oklch = Ramp(["red", "blue"]).at(0.5)
    assert srgb.hex == svg.colors.red.mix("blue", 0.5).hex
    assert oklch.hex == svg.colors.red.mix("blue", 0.5, space="oklch").hex
    assert srgb.hex != oklch.hex


def test_equal_stops_make_a_hard_edge() -> None:
    ramp = Ramp(["white", "white", "black", "black"], stops=[0, 1, 1, 2], space="srgb")
    assert [color.hex for color in ramp.at([0.999, 1.0, 1.5])] == ["#ffffff", "#000000", "#000000"]


@pytest.mark.parametrize(("colors", "stops", "message"), [
    (["red"], None, "at least two"),
    (["red", "blue"], [0, 1, 2], "one stop per color"),
    (["red", "blue"], [1, 0], "increase"),
    (["red", "blue"], [1, 1], "increase"),
])
def test_bad_ramps_say_what_is_wrong(colors: list[str], stops: list[float] | None, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Ramp(colors, stops)


def test_rescale_between_and_reverse_return_new_ramps() -> None:
    ramp = Ramp(["blue", "white", "red"], space="srgb")
    wide = ramp.rescale(-20, 20)
    assert wide.stops == (-20.0, 0.0, 20.0) and wide.at(0).hex == "#ffffff"
    part = wide.between(-10, 20)
    assert part.stops == (-10.0, 0.0, 20.0) and part.at(-10).hex == wide.at(-10).hex
    assert ramp.reverse().at(0).hex == "#ff0000" and ramp.stops == (0.0, 0.5, 1.0)


def test_the_gradient_follows_the_stops_and_samples_its_space() -> None:
    uneven = Ramp(["black", "gray", "white"], stops=[0, 1, 4], space="srgb").gradient()
    assert [stop.get("offset") for stop in uneven.find_all("stop")] == [0.0, 0.25, 1.0]
    vivid = Ramp(["red", "blue"]).gradient(angle=90, samples=2)
    assert len(vivid.children) == 4 and (vivid.get("y1"), vivid.get("y2")) == (0.0, 1.0)


def test_the_blend_gradient_is_a_ramp_gradient() -> None:
    assert str(svg.gradients.blend("red", "blue")) == str(Ramp(["red", "blue"]).gradient())
    viridis = svg.colors.ramps.viridis
    assert str(svg.gradients.blend(viridis, angle=90)) == str(viridis.gradient(angle=90))


def test_the_built_in_colormaps_are_registered_ramps() -> None:
    assert svg.colors.ramps.viridis.name == "viridis" and svg.colors.ramps.viridis.space == "srgb"
    assert as_ramp("viridis") is svg.colors.ramps.viridis
    with pytest.raises(ValueError, match="viridis"):
        as_ramp("viridiss")


def test_registered_ramps_join_the_catalog_and_need_a_name() -> None:
    svg.registry.ramp(Ramp(["#08306b", "#f7fbff"]), name="zz-ice")
    try:
        assert "zz-ice" in svg.colors.ramps.list()
        assert svg.batch.colormap("zz-ice", [0]).tolist() == [list(svg.Color.from_string("#08306b").rgb)]
    finally:
        svg.registry.ramp.unregister("zz-ice")
    with pytest.raises(TypeError, match="name"):
        svg.registry.ramp(Ramp(["red", "blue"]))
    with pytest.raises(TypeError, match="Ramp"):
        svg.registry.ramp(["red", "blue"], name="zz-list")  # type: ignore[arg-type]


def test_a_ramp_compares_by_its_colors_stops_and_space() -> None:
    assert Ramp(["red", "blue"]) == Ramp(["#ff0000", "#0000ff"])
    assert Ramp(["red", "blue"]) != Ramp(["red", "blue"], space="srgb")
    assert len({Ramp(["red", "blue"]), Ramp(["red", "blue"])}) == 1


def test_a_ramp_draws_as_its_gradient_bar() -> None:
    picture = svg.Document()
    picture.add(Ramp(["red", "blue"]))
    assert "<linearGradient" in picture.to_string()
