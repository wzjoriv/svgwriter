"""svg.colors.Colormap: reading colors at values, stops, spaces, gradients, the registry and saving in components."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.color.colormap import as_colormap

pytestmark = pytest.mark.pure

Colormap = svg.colors.Colormap


def test_the_ends_and_stops_give_their_own_colors() -> None:
    colormap = Colormap(["navy", "gold", "red"], stops=[-10, 20, 35])
    assert [color.hex for color in colormap.at([-10, 20, 35])] == ["#000080", "#ffd700", "#ff0000"]
    assert colormap.at(-50).hex == "#000080" and colormap.at(99).hex == "#ff0000"


def test_a_number_gives_a_color_and_an_array_a_color_array_of_its_shape() -> None:
    colormap = Colormap(["black", "white"])
    assert isinstance(colormap.at(0.5), svg.Color) and colormap.at(0.5).shape == ()
    assert colormap.at(np.zeros((3, 4))).shape == (3, 4)
    assert colormap.at(np.zeros((3, 4))).rgb.shape == (3, 4, 3)


def test_the_space_sets_how_colors_blend() -> None:
    srgb = Colormap(["red", "blue"], space="srgb").at(0.5)
    oklch = Colormap(["red", "blue"]).at(0.5)
    assert srgb.hex == svg.colors.red.mix("blue", 0.5).hex
    assert oklch.hex == svg.colors.red.mix("blue", 0.5, space="oklch").hex
    assert srgb.hex != oklch.hex


def test_equal_stops_make_a_hard_edge() -> None:
    colormap = Colormap(["white", "white", "black", "black"], stops=[0, 1, 1, 2], space="srgb")
    assert [color.hex for color in colormap.at([0.999, 1.0, 1.5])] == ["#ffffff", "#000000", "#000000"]


@pytest.mark.parametrize(("colors", "stops", "message"), [
    (["red"], None, "at least two"),
    (["red", "blue"], [0, 1, 2], "one stop per color"),
    (["red", "blue"], [1, 0], "increase"),
    (["red", "blue"], [1, 1], "increase"),
])
def test_bad_colormaps_say_what_is_wrong(colors: list[str], stops: list[float] | None, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Colormap(colors, stops)


def test_rescale_between_and_reverse_return_new_colormaps() -> None:
    colormap = Colormap(["blue", "white", "red"], space="srgb")
    wide = colormap.rescale(-20, 20)
    assert wide.stops == (-20.0, 0.0, 20.0) and wide.at(0).hex == "#ffffff"
    part = wide.between(-10, 20)
    assert part.stops == (-10.0, 0.0, 20.0) and part.at(-10).hex == wide.at(-10).hex
    assert colormap.reverse().at(0).hex == "#ff0000" and colormap.stops == (0.0, 0.5, 1.0)


def test_the_gradient_follows_the_stops_and_samples_its_space() -> None:
    uneven = Colormap(["black", "gray", "white"], stops=[0, 1, 4], space="srgb").gradient()
    assert [stop.get("offset") for stop in uneven.find_all("stop")] == [0.0, 0.25, 1.0]
    vivid = Colormap(["red", "blue"]).gradient(angle=90, samples=2)
    assert len(vivid.children) == 4 and (vivid.get("y1"), vivid.get("y2")) == (0.0, 1.0)


def test_the_blend_gradient_is_a_colormap_gradient() -> None:
    assert str(svg.gradients.blend("red", "blue")) == str(Colormap(["red", "blue"]).gradient())
    viridis = svg.colors.colormaps.viridis
    assert str(svg.gradients.blend(viridis, angle=90)) == str(viridis.gradient(angle=90))


def test_the_built_in_colormaps_are_registered_colormaps() -> None:
    assert svg.colors.colormaps.viridis.name == "viridis" and svg.colors.colormaps.viridis.space == "srgb"
    assert as_colormap("viridis") is svg.colors.colormaps.viridis
    with pytest.raises(ValueError, match="viridis"):
        as_colormap("viridiss")


def test_registered_colormaps_join_the_catalog_and_need_a_name() -> None:
    svg.registry.colormap(Colormap(["#08306b", "#f7fbff"]), name="zz-ice")
    try:
        assert "zz-ice" in svg.colors.colormaps.list()
        assert svg.batch.colormap("zz-ice", [0]).rgb.tolist() == [list(svg.Color.from_string("#08306b").rgb)]
    finally:
        svg.registry.colormap.unregister("zz-ice")
    with pytest.raises(TypeError, match="name"):
        svg.registry.colormap(Colormap(["red", "blue"]))
    with pytest.raises(TypeError, match="Colormap"):
        svg.registry.colormap(["red", "blue"], name="zz-list")  # type: ignore[arg-type]


def test_a_colormap_compares_by_its_colors_stops_and_space() -> None:
    assert Colormap(["red", "blue"]) == Colormap(["#ff0000", "#0000ff"])
    assert Colormap(["red", "blue"]) != Colormap(["red", "blue"], space="srgb")
    assert len({Colormap(["red", "blue"]), Colormap(["red", "blue"])}) == 1


def test_a_colormap_draws_as_its_gradient_bar() -> None:
    picture = svg.Document()
    picture.add(Colormap(["red", "blue"]))
    assert "<linearGradient" in picture.to_string()


FAMILIES = {
    "sequential": ("viridis", "plasma", "inferno", "magma", "cividis", "turbo", "grays", "blues", "greens", "reds",
                   "oranges", "purples"),
    "diverging": ("red_blue", "cool_warm", "brown_teal", "purple_green"),
    "cyclic": ("phase", "day_night"),
    "categorical": ("categories", "colorblind", "pastel"),
}
BUILT_IN = [name for names in FAMILIES.values() for name in names]


def test_every_built_in_colormap_is_listed() -> None:
    assert set(BUILT_IN) <= set(svg.colors.colormaps.list())
    assert set(BUILT_IN) <= set(svg.registry.colormap.builtins)


@pytest.mark.parametrize("name", BUILT_IN)
def test_every_built_in_colormap_reads_draws_and_renders(name: str) -> None:
    colormap = svg.colors.colormaps.get(name)
    assert colormap.name == name and colormap.domain == (0.0, 1.0)
    assert colormap.at(np.linspace(0, 1, 7)).shape == (7,)
    doc = svg.Document(120, 20)
    doc.rect(0, 0, 120, 20, fill=colormap.gradient())
    reopened = svg.Document.from_string(doc.to_string())
    assert reopened.root.defs[0].tag == "linearGradient"
    assert len(reopened.root.defs[0].children) == len(colormap.gradient().children)
    assert svg.batch.colormap(name, [0, 1, 2]).rgb.shape == (3, 3)


@pytest.mark.parametrize("name", FAMILIES["diverging"])
def test_diverging_colormaps_are_palest_in_the_middle(name: str) -> None:
    lightness = svg.colors.colormaps.get(name).at(np.linspace(0, 1, 11)).to("oklab").channels[..., 0]
    assert int(np.argmax(lightness)) == 5
    assert lightness[0] < lightness[5] - 0.3 and lightness[-1] < lightness[5] - 0.3


@pytest.mark.parametrize("name", FAMILIES["cyclic"])
def test_cyclic_colormaps_end_on_their_first_color(name: str) -> None:
    colormap = svg.colors.colormaps.get(name)
    assert colormap.at(0).hex == colormap.at(1).hex


@pytest.mark.parametrize("name", FAMILIES["categorical"])
def test_categorical_colormaps_give_each_category_its_own_color(name: str) -> None:
    colormap = svg.colors.colormaps.get(name)
    count = len(colormap.colors) // 2
    codes = np.arange(count)
    colors = svg.batch.colormap(name, codes)
    assert len({tuple(row) for row in colors.rgb.round(4).tolist()}) == count
    assert [color.hex for color in colormap.at(codes / (count - 1))] == [color.hex for color in colormap.colors[::2]]


def test_sequential_single_hue_colormaps_darken_steadily() -> None:
    for name in ("blues", "greens", "reds", "oranges", "purples"):
        lightness = svg.colors.colormaps.get(name).at(np.linspace(0, 1, 9)).to("oklab").channels[..., 0]
        assert (np.diff(lightness) < 0).all(), name
