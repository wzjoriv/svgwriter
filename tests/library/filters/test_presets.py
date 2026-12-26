from __future__ import annotations

import numpy as np
import pytest

import vecscript as vs
from vecscript._internal._presets import BROWSING
from vecscript.types import PaintLike

ADDED = {
    "grayscale": ["feColorMatrix"],
    "sepia": ["feColorMatrix"],
    "saturate": ["feColorMatrix"],
    "hue_rotate": ["feColorMatrix"],
    "brightness": ["feComponentTransfer"],
    "contrast": ["feComponentTransfer"],
    "invert": ["feComponentTransfer"],
    "opacity": ["feComponentTransfer"],
    "sharpen": ["feConvolveMatrix"],
    "posterize": ["feComponentTransfer"],
    "threshold": ["feColorMatrix"],
    "solarize": ["feComponentTransfer"],
    "mosaic": ["feFlood", "feComposite", "feTile", "feComposite", "feOffset", "feMorphology"],
    "vignette": ["feGaussianBlur", "feColorMatrix", "feComposite"],
    "noise": ["feTurbulence", "feColorMatrix", "feComposite", "feComposite"],
    "wave": ["feTurbulence", "feDisplacementMap"],
    "ripple": ["feTurbulence", "feDisplacementMap"],
    "displace": ["feTurbulence", "feDisplacementMap"],
    "dilate": ["feMorphology"],
    "erode": ["feMorphology"],
    "point_light": ["feDiffuseLighting", "feComposite", "feComposite"],
    "spot_light": ["feDiffuseLighting", "feComposite", "feComposite"],
    "faded": ["feColorMatrix", "feColorMatrix"],
    "warm": ["feColorMatrix"],
    "vintage": ["feColorMatrix", "feGaussianBlur", "feColorMatrix", "feComposite"],
    "cool": ["feColorMatrix"],
    "noir": ["feColorMatrix"],
    "chromatic_aberration": ["feColorMatrix", "feOffset", "feColorMatrix", "feColorMatrix", "feOffset", "feBlend",
                             "feBlend"],
    "sketch": ["feColorMatrix", "feConvolveMatrix", "feColorMatrix"],
    "frosted": ["feTurbulence", "feDisplacementMap", "feGaussianBlur", "feColorMatrix"],
    "neon": ["feOffset", "feGaussianBlur", "feGaussianBlur", "feColorMatrix", "feMerge"],
    "watercolor": ["feTurbulence", "feDisplacementMap", "feGaussianBlur", "feComposite", "feColorMatrix"],
    "bloom": ["feComponentTransfer", "feColorMatrix", "feGaussianBlur", "feComposite"],
    "cartoon": ["feComponentTransfer", "feColorMatrix", "feConvolveMatrix", "feColorMatrix", "feComposite"],
    "engrave": ["feOffset", "feComposite", "feFlood", "feComposite", "feOffset", "feComposite", "feFlood", "feComposite",
                "feMerge"],
    "halftone": ["feFlood", "feComposite", "feTile", "feOffset", "feGaussianBlur", "feComponentTransfer",
                 "feColorMatrix", "feComposite", "feComponentTransfer", "feFlood", "feComposite", "feComposite",
                 "feFlood", "feComposite", "feMerge"],
    "inner_glow": ["feGaussianBlur", "feComposite", "feFlood", "feComposite", "feMerge"],
    "night_vision": ["feColorMatrix", "feTurbulence", "feColorMatrix", "feComposite", "feComposite"],
    "paper": ["feTurbulence", "feDiffuseLighting", "feComposite", "feComposite"],
    "scanlines": ["feFlood", "feComposite", "feTile", "feComposite", "feMerge"],
    "soft_focus": ["feGaussianBlur", "feComposite", "feBlend"],
    "thermal": ["feColorMatrix", "feComponentTransfer"],
    "tint": ["feFlood", "feComposite", "feComposite"],
    "xray": ["feColorMatrix"],
}


def tile(look: vs.Filter | None, fill: PaintLike = "url(#ramp)") -> np.ndarray:
    """A 60x40 horizontal red-to-blue ramp (or *fill*) under *look*, rasterized on white, as RGBA floats."""
    doc = vs.Document(80, 60)
    ramp = vs.gradients.blend("#d02020", "#2040e0")
    doc.rect(10, 10, 60, 40, fill=ramp if fill == "url(#ramp)" else fill, filter=look)
    return doc.rasterize(background="white")[12:48, 12:68, :3]


@pytest.fixture(scope="module")
def plain() -> np.ndarray:
    return tile(None)


@pytest.mark.parametrize("name", sorted(ADDED))
class TestStructure:
    def test_listed_and_callable_without_arguments(self, name: str) -> None:
        made = getattr(vs.filters, name)()
        assert name in vs.filters.__all__ and isinstance(made, vs.Filter)
        assert [child.tag for child in made.primitives] == ADDED[name]

    def test_keywords_reach_the_filter(self, name: str) -> None:
        assert getattr(vs.filters, name)(id="look").get("id") == "look"

    def test_renders_differently_from_the_plain_element(self, name: str) -> None:
        def page(look: vs.Filter | None) -> np.ndarray:
            doc = vs.Document(80, 60)
            doc.rect(10, 10, 60, 40, fill=vs.gradients.blend("#d02020", "#2040e0"), filter=look)
            return doc.rasterize(background="white")

        assert np.abs(page(getattr(vs.filters, name)()) - page(None)).max() > 0.05


def test_grayscale_makes_channels_equal(plain: np.ndarray) -> None:
    gray = tile(vs.filters.grayscale())
    assert np.allclose(gray[..., 0], gray[..., 1], atol=0.02) and np.allclose(gray[..., 1], gray[..., 2], atol=0.02)
    assert np.abs(tile(vs.filters.grayscale(0)) - plain).max() < 0.02


def test_sepia_is_warm() -> None:
    toned = tile(vs.filters.sepia())
    assert (toned[..., 0] >= toned[..., 1] - 0.01).all() and (toned[..., 1] >= toned[..., 2] - 0.01).all()


def test_saturate_zero_is_gray_and_two_spreads_channels(plain: np.ndarray) -> None:
    gray = tile(vs.filters.saturate(0))
    assert np.allclose(gray[..., 0], gray[..., 2], atol=0.02)
    spread = tile(vs.filters.saturate(2))
    assert np.ptp(spread, axis=2).mean() > np.ptp(plain, axis=2).mean()


def test_hue_rotate_half_turn_moves_red_toward_cyan(plain: np.ndarray) -> None:
    turned = tile(vs.filters.hue_rotate("0.5turn"))
    assert turned[:, :5, 0].mean() < plain[:, :5, 0].mean() - 0.2
    assert np.allclose(tile(vs.filters.hue_rotate(vs.Angle(180))), turned, atol=0.01)


def test_brightness_raises_and_lowers_the_mean(plain: np.ndarray) -> None:
    assert tile(vs.filters.brightness(1.5)).mean() > plain.mean() + 0.05
    assert tile(vs.filters.brightness(0.5)).mean() < plain.mean() - 0.05


def test_contrast_spreads_away_from_gray(plain: np.ndarray) -> None:
    assert np.abs(tile(vs.filters.contrast(2)) - 0.5).mean() > np.abs(plain - 0.5).mean()
    assert np.allclose(tile(vs.filters.contrast(0)), 0.5, atol=0.02)


def test_invert_flips_channels(plain: np.ndarray) -> None:
    assert np.allclose(tile(vs.filters.invert()), 1 - plain, atol=0.02)
    assert np.allclose(tile(vs.filters.invert(0.5)), 0.5, atol=0.02)


def test_opacity_lets_the_white_page_through(plain: np.ndarray) -> None:
    assert np.allclose(tile(vs.filters.opacity(0.5)), (plain + 1) / 2, atol=0.02)


def test_posterize_leaves_few_levels() -> None:
    banded = tile(vs.filters.posterize(2))
    assert np.isin(np.round(banded, 1), (0.0, 1.0)).mean() > 0.95


def test_threshold_is_black_and_white() -> None:
    grays = vs.gradients.blend("black", "white")
    cut = tile(vs.filters.threshold(0.3), fill=grays)
    assert np.isin(np.round(cut, 1), (0.0, 1.0)).mean() > 0.97
    assert cut.mean() > tile(vs.filters.threshold(0.7), fill=grays).mean() + 0.2


def test_solarize_darkens_highlights() -> None:
    assert tile(vs.filters.solarize(), fill="white").max() < 0.02


def test_mosaic_makes_flat_cells(plain: np.ndarray) -> None:
    cells = tile(vs.filters.mosaic(8))
    row = cells[16, :, 0]
    assert len(np.unique(np.round(row, 2))) < len(np.unique(np.round(plain[16, :, 0], 2))) / 2


@pytest.mark.parametrize("shift", [0.0, 0.25, 0.5, 0.9])
def test_mosaic_shows_off_the_pixel_grid(shift: float) -> None:
    doc = vs.Document(100, 100)
    doc.add(vs.rect(0, 0, 80, 80, fill="red", filter=vs.filters.mosaic())).translate(shift, shift)
    assert doc.rasterize()[..., 3].mean() > 0.5


def test_vignette_darkens_the_edges_more_than_the_middle() -> None:
    shaded = tile(vs.filters.vignette(), fill="#cccccc")
    assert shaded[18, 28].mean() > shaded[0, 0].mean() + 0.1


def test_sharpen_keeps_flat_color() -> None:
    assert np.allclose(tile(vs.filters.sharpen(), fill="#336699")[10:-10, 10:-10], (0.2, 0.4, 0.6), atol=0.02)


def test_noise_seed_is_repeatable() -> None:
    assert np.allclose(tile(vs.filters.noise(seed=3)), tile(vs.filters.noise(seed=3)))
    assert not np.allclose(tile(vs.filters.noise(seed=3)), tile(vs.filters.noise(seed=4)))


def test_dilate_grows_and_erode_shrinks() -> None:
    def coverage(look: vs.Filter | None) -> float:
        doc = vs.Document(80, 60)
        doc.rect(20, 20, 40, 20, fill="black", filter=look)
        return float((doc.rasterize(background="white")[..., 0] < 0.5).sum())

    assert coverage(vs.filters.dilate(3)) > coverage(None) > coverage(vs.filters.erode(3))


def test_point_light_is_brightest_under_the_lamp() -> None:
    lit = tile(vs.filters.point_light(), fill="#cccccc")
    assert lit[6:12, 10:16].mean() > lit[-8:-2, -8:-2].mean() + 0.1


def test_spot_light_lights_its_target_and_not_outside_its_cone() -> None:
    lit = tile(vs.filters.spot_light(), fill="#cccccc")
    middle, outside = lit[15:21, 25:31].mean(), lit[-6:, :6].mean()
    assert middle > outside + 0.3 and outside == pytest.approx(0.8 * 0.25, abs=0.02)


def test_light_position_is_an_attribute_not_a_depth() -> None:
    light = vs.filters.point_light(0.5, 0.5, height=0.3).children[0].children[0]
    assert (light.get("x"), light.get("y"), light.get("z")) == (0.5, 0.5, 0.3)


def test_warm_and_cool_tint_in_opposite_directions() -> None:
    warm, cool = tile(vs.filters.warm(1), fill="#808080"), tile(vs.filters.cool(1), fill="#808080")
    assert warm[..., 0].mean() > warm[..., 2].mean() and cool[..., 2].mean() > cool[..., 0].mean()


def test_noir_is_gray() -> None:
    noir = tile(vs.filters.noir())
    assert np.allclose(noir[..., 0], noir[..., 2], atol=0.02)


def test_vintage_is_warm_and_darker_at_the_edges() -> None:
    doc = vs.Document(80, 60)
    doc.rect(10, 10, 60, 40, fill="#808080", filter=vs.filters.vintage(1))
    pixels = doc.rasterize(background="white")
    middle, edge = pixels[30, 40, :3], pixels[30, 11, :3]
    assert middle[0] > middle[1] > middle[2] and edge.mean() < middle.mean() - 0.05


def test_vintage_zero_leaves_the_element(plain: np.ndarray) -> None:
    assert np.abs(tile(vs.filters.vintage(0)) - plain).max() < 0.02


def test_faded_lifts_blacks() -> None:
    assert tile(vs.filters.faded(), fill="black").min() > 0.08


def test_chromatic_aberration_splits_red_and_blue_at_the_edges() -> None:
    doc = vs.Document(80, 60)
    doc.rect(20, 10, 40, 40, fill="white", filter=vs.filters.chromatic_aberration(3))
    doc.rect(0, 0, 80, 60, fill="black").to_back()
    pixels = doc.rasterize()
    left, right = pixels[30, 18], pixels[30, 61]
    assert left[0] > 0.5 > left[2] and right[2] > 0.5 > right[0]


def test_sketch_is_white_paper_with_dark_edges() -> None:
    drawn = tile(vs.filters.sketch(), fill="#2244aa")
    assert drawn[10:-10, 10:-10].min() > 0.95


def test_halftone_dots_grow_with_darkness() -> None:
    def ink(fill: str) -> float:
        return float((tile(vs.filters.halftone(6, color="black"), fill=fill).mean(axis=2) < 0.5).mean())

    assert ink("white") < 0.05 < ink("#808080") < ink("#303030") < ink("black")
    assert 0.2 < ink("#808080") < 0.8


def test_halftone_paper_none_leaves_the_gaps_clear() -> None:
    doc = vs.Document(80, 60)
    doc.rect(10, 10, 60, 40, fill="#808080", filter=vs.filters.halftone(paper=None))
    alpha = doc.rasterize()[12:48, 12:68, 3]
    assert (alpha < 0.1).mean() > 0.2 and (alpha > 0.9).mean() > 0.2


def test_scanlines_alternate_dark_and_light_rows() -> None:
    rows = tile(vs.filters.scanlines(4, opacity=0.5), fill="white").mean(axis=(1, 2))
    assert rows.max() > 0.95 and rows.min() < 0.6
    assert np.allclose(rows[:8], rows[4:12], atol=0.02)


def test_thermal_maps_dark_to_its_first_color_and_bright_to_its_last() -> None:
    grays = vs.gradients.blend("black", "white")
    heat = tile(vs.filters.thermal(), fill=grays)
    assert heat[:, :3].max() < 0.1 and heat[:, -3:, 0].min() > 0.9 and heat[:, -3:, 2].max() < 0.95
    mapped = tile(vs.filters.thermal(["#0000ff", "#ff0000"]), fill=grays)
    assert mapped[:, 2, 2] .mean() > 0.9 and mapped[:, -3, 0].mean() > 0.9
    with pytest.raises(ValueError, match="two or more colors"):
        vs.filters.thermal(["red"])


def test_xray_inverts_brightness_in_cold_blue() -> None:
    assert tile(vs.filters.xray(), fill="white").max() < 0.02
    dark = tile(vs.filters.xray(), fill="black")
    assert dark[..., 2].min() > 0.95 and (dark[..., 0] < dark[..., 2]).all()


def test_tint_paints_the_shape_by_amount(plain: np.ndarray) -> None:
    assert np.allclose(tile(vs.filters.tint("#336699")), (0.2, 0.4, 0.6), atol=0.02)
    assert np.abs(tile(vs.filters.tint("#336699", 0)) - plain).max() < 0.02


def test_night_vision_is_green() -> None:
    seen = tile(vs.filters.night_vision(), fill="#999999")
    assert seen[..., 1].mean() > seen[..., 0].mean() + 0.3 and seen[..., 1].mean() > seen[..., 2].mean() + 0.3


def test_inner_glow_lightens_the_inside_of_the_edge() -> None:
    lit = tile(vs.filters.inner_glow(4), fill="#203040")
    assert lit[0, 28].mean() > lit[18, 28].mean() + 0.2


def test_engrave_shades_the_edge_toward_the_light_and_lights_the_other() -> None:
    doc = vs.Document(80, 60)
    doc.rect(10, 10, 60, 40, fill="#808080", filter=vs.filters.engrave(2))
    pixels = doc.rasterize(background="white")[..., :3].mean(axis=2)
    assert pixels[10, 40] < pixels[30, 40] - 0.1 < pixels[49, 40] - 0.2
    assert pixels[30, 10] < pixels[30, 40] - 0.1 < pixels[30, 69] - 0.2


def test_bloom_spreads_light_from_bright_parts_only() -> None:
    def around(fill: str) -> float:
        doc = vs.Document(80, 60)
        doc.rect(0, 0, 80, 60, fill="black")
        doc.rect(25, 20, 30, 20, fill=fill, filter=vs.filters.bloom(4))
        return float(doc.rasterize()[30, 22, :3].mean())

    assert around("white") > 0.2 and around("#202020") < 0.02


def test_soft_focus_zero_keeps_the_inside(plain: np.ndarray) -> None:
    assert np.abs(tile(vs.filters.soft_focus(amount=0)) - plain).max() < 0.02


def test_cartoon_flattens_colors_and_inks_the_edges() -> None:
    drawn = tile(vs.filters.cartoon(2), fill=vs.gradients.blend("black", "white"))
    assert np.isin(np.round(drawn[8:-8, 8:-8], 1), (0.0, 1.0)).mean() > 0.95
    doc = vs.Document(80, 60)
    doc.rect(10, 10, 60, 40, fill="#ffcc00", filter=vs.filters.cartoon())
    pixels = doc.rasterize(background="white")
    assert pixels[10, 40, :3].mean() < pixels[30, 40, :3].mean() - 0.3


def test_paper_is_repeatable_and_smooth_without_roughness(plain: np.ndarray) -> None:
    assert np.allclose(tile(vs.filters.paper(seed=2)), tile(vs.filters.paper(seed=2)))
    flat = tile(vs.filters.paper(0), fill="#808080")
    assert np.allclose(flat, flat.mean(), atol=0.03)


def test_css_amounts_are_clamped_like_css() -> None:
    assert vs.filters.grayscale(5).children[0].get("values") == vs.filters.grayscale(1).children[0].get("values")
    assert vs.filters.invert(-1).children[0].children[0].get("slope") == 1


def test_component_tables_render_through_the_engine() -> None:
    # A convolution sends the whole filter to vecscript's own engine; the table transfer must still apply.
    look = vs.filters.solarize() >> vs.filters.sharpen(0)
    assert tile(look, fill="white").max() < 0.02


class TestGlitch:
    def test_is_a_filter_of_two_shifted_copies(self) -> None:
        glitch = vs.filters.glitch(6, colors=("red", "blue"))
        offsets = [child for child in glitch if child.tag == "feOffset"]
        assert [offset.get("dx") for offset in offsets] == [4, -4]
        assert [child.get("flood-color") for child in glitch if child.tag == "feFlood"] == ["red", "blue"]

    def test_animates_unless_asked_not_to(self) -> None:
        assert len(vs.filters.glitch().find_all(vs.Animate)) == 2
        assert vs.filters.glitch(animate=False).find(vs.Animate) is None

    def test_no_longer_a_separate_effect(self) -> None:
        assert "glitch" not in vs.effects.__all__ and "glitch" in vs.filters.__all__
        assert vs.rect(0, 0, 9, 9).effect.glitch().get("filter").element.find(vs.elements.FeOffset) is not None


def _landscape(look: vs.Filter) -> vs.Document:
    """A small picture with a gradient, a shape and an outline under *look*, like the filter gallery's tile."""
    doc = vs.Document(48, 48)
    ramp = vs.gradients.blend("#3b0764", "#fde68a")
    with doc.group() as tile:
        doc.rect(4, 4, 40, 40, fill=ramp)
        doc.rect(10, 10, 12, 12, rx=2, fill="#2563eb", stroke="white")
        doc.circle(32, 18, 6, fill="#fde68a")
        doc.rect(4, 32, 40, 12, fill="#166534")
    tile.filter = look
    return doc


@pytest.mark.parametrize("name", [n for n in vs.filters.__all__ if n not in BROWSING])
def test_preset_renders_the_same_after_a_write_and_read(name: str) -> None:
    doc = _landscape(getattr(vs.filters, name)())
    memory = doc.rasterize()
    again = vs.Document.from_string(doc.to_string()).rasterize()
    assert memory[..., 3].max() > 0.5
    assert np.ptp(memory[..., :3].reshape(-1, 3), axis=0).max() > 0.05
    assert np.abs(memory - again).max() < 2 / 255


def test_drop_shadow_under_a_wide_short_shape_is_not_cut_off() -> None:
    doc = vs.Document(240, 120)
    doc.rect(0, 0, 240, 120, fill="white")
    doc.rect(30, 30, 180, 40, fill="white").filter = vs.filters.drop_shadow(0, 6, blur=6, color="black")
    column = doc.rasterize()[:, 120, :3].mean(axis=1)
    assert column[84] < 0.99


@pytest.mark.parametrize("name", ["glow", "sepia"])
def test_a_preset_name_as_filter_draws_the_preset(name: str) -> None:
    doc = vs.Document(20, 20)
    shapes = [doc.add(vs.rect(0, 0, 10, 10, filter=name)) for _ in range(2)]
    shapes[1].filter = name
    text = doc.to_string()
    assert text.count("<filter") == 1 and all(str(shape.get("filter")).startswith("url(#") for shape in shapes)


def test_filter_references_keywords_and_functions_stay_as_written() -> None:
    for value in ("none", "url(#mine)", "blur(2px) grayscale(1)"):
        assert vs.rect(0, 0, 1, 1, filter=value).get("filter") == value


def test_an_unknown_filter_name_suggests_the_preset() -> None:
    with pytest.raises(vs.errors.UnknownNameError, match=r"unknown filter 'glw'; did you mean 'glow'\?"):
        vs.rect(0, 0, 1, 1, filter="glw")


@pytest.mark.parametrize("space,green", [("sRGB", 0.443), ("linearRGB", 0.698)])
def test_hue_rotate_applies_the_svg_matrix_in_the_filters_space(space: str, green: float) -> None:
    doc = vs.Document(width=20, height=20)
    turn = vs.Filter(vs.elements.FeColorMatrix.hue_rotate(120), color_interpolation_filters=space)
    doc.add(vs.rect(0, 0, 20, 20, fill="red", filter=turn))
    assert np.allclose(np.asarray(doc.rasterize())[10, 10], (0, green, 0, 1), atol=0.005)


def test_hue_rotate_preset_works_in_srgb_like_css() -> None:
    assert vs.filters.hue_rotate(120).get("color-interpolation-filters") == "sRGB"
