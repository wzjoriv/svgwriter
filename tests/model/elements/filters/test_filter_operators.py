from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg

SOLID = {"x": 0, "y": 0, "width": 1, "height": 1, "color_interpolation_filters": "sRGB"}


def flood(color: str, opacity: float = 1.0) -> svg.Filter:
    return svg.Filter(svg.elements.FeFlood(color, opacity), **SOLID)


def pixel(filter: svg.Filter) -> np.ndarray:
    doc = svg.Document(20, 20)
    doc.rect(0, 0, 20, 20, fill="white", filter=filter)
    return np.asarray(doc.rasterize())[10, 10, :3]


def merge_inputs(filter: svg.Filter) -> list[str]:
    return [str(node.get("in")) for node in filter.primitives[-1]]


def test_add_layers_two_filters_on_the_element_in_a_new_filter() -> None:
    shadow, glow = svg.filters.drop_shadow(), svg.filters.glow(3)
    before = str(shadow), str(glow)
    both = shadow + glow
    assert isinstance(both, svg.Filter)
    assert both.primitives[-1].tag == "feMerge"
    assert (str(shadow), str(glow)) == before
    assert (both.get("x"), both.get("width")) == ("-50%", "200%")


def test_add_is_associative_and_flat() -> None:
    a, b, c = svg.elements.FeGaussianBlur(1), svg.elements.FeOffset(2, 2), svg.elements.FeFlood("red")
    left, right = (a + b) + c, a + (b + c)
    assert len(merge_inputs(left)) == len(merge_inputs(right)) == 3
    assert [p.tag for p in left.primitives] == ["feGaussianBlur", "feOffset", "feFlood", "feMerge"]


def test_layered_operands_read_the_element() -> None:
    both = svg.elements.FeGaussianBlur(2) + svg.elements.FeOffset(2, 2)
    assert [p.get("in") for p in both.primitives[:2]] == ["SourceGraphic", "SourceGraphic"]


def test_an_input_stacked_twice_is_kept_at_its_upper_place() -> None:
    both = svg.filters.drop_shadow() + svg.filters.glow(3)
    inputs = merge_inputs(both)
    assert inputs.count("SourceGraphic") == 1
    assert inputs[-1] == "SourceGraphic"


def test_layering_a_filter_with_itself_renames_ids_and_results() -> None:
    shadow = svg.filters.drop_shadow()
    twice = shadow + shadow
    ids = [p.get("id") for p in twice.primitives if p.get("id") is not None]
    results = [p.get("result") for p in twice.primitives if p.get("result") is not None]
    assert len(ids) == len(set(ids))
    assert len(results) == len(set(results))
    defined = set(results) | {"SourceGraphic", "SourceAlpha"}
    for node in twice.iter():
        for name in ("in", "in2"):
            if node.get(name) is not None:
                assert str(node.get(name)) in defined


def test_chain_renames_clashing_names() -> None:
    soft = svg.Filter(svg.elements.FeGaussianBlur(1, id="soft"))
    assert [p.get("id") for p in (soft >> soft).primitives] == ["soft", "soft-2"]


def test_layer_order_puts_the_right_operand_on_top() -> None:
    assert np.allclose(pixel(flood("red") + flood("blue")), (0, 0, 1))
    assert np.allclose(pixel(flood("blue") + flood("red")), (1, 0, 0))


def test_region_covers_every_operand() -> None:
    wide = svg.Filter(svg.elements.FeOffset(), x="-50%", y="-10%", width="200%", height="120%")
    assert (svg.filters.blur() + wide).get("x") == "-50%"
    assert (svg.filters.blur() + wide).get("height") == "140%"


def test_or_blends_with_screen_and_differs_from_layering() -> None:
    blended = flood("#808080") | flood("#808080")
    assert blended.primitives[-1].get("mode") == "screen"
    layered, screened = pixel(flood("#808080") + flood("#808080")), pixel(blended)
    assert np.allclose(layered, 128 / 255, atol=0.01)
    assert np.allclose(screened, 1 - (1 - 128 / 255) ** 2, atol=0.01)


def test_blend_puts_the_operand_in_and_self_in2() -> None:
    mixed = svg.elements.FeGaussianBlur(1).blend(svg.elements.FeOffset(1, 1), mode="multiply")
    blend = mixed.primitives[-1]
    assert blend.get("in") == mixed.primitives[1].result
    assert blend.get("in2") == mixed.primitives[0].result


@pytest.mark.parametrize("mode", ["color_dodge", "color-dodge", svg.types.BlendMode.COLOR_DODGE])
def test_blend_mode_accepts_dash_underscore_and_enum(mode: object) -> None:
    assert flood("red").blend(flood("blue"), mode=mode).primitives[-1].get("mode") == "color-dodge"


@pytest.mark.parametrize(("mode", "expected"), [
    ("multiply", (0.25, 0.25, 0.25)),
    ("darken", (0.5, 0.5, 0.5)),
    ("difference", (0.0, 0.0, 0.0)),
    ("exclusion", (0.5, 0.5, 0.5)),
])
def test_blend_modes_render(mode: str, expected: tuple[float, float, float]) -> None:
    assert np.allclose(pixel(flood("#808080").blend(flood("#808080"), mode=mode)), expected, atol=0.01)


def test_unknown_blend_mode_names_the_choices() -> None:
    with pytest.raises(ValueError, match="multiply"):
        flood("red").blend(flood("blue"), mode="sparkle")


def test_in_place_operators_change_a_filter_and_rebind_a_primitive() -> None:
    base = svg.filters.blur()
    same = base
    base += svg.filters.glow()
    assert base is same and base.primitives[-1].tag == "feMerge"
    base |= flood("red")
    assert base is same and base.primitives[-1].tag == "feBlend"
    primitive = svg.elements.FeGaussianBlur(2)
    original = primitive
    primitive += svg.elements.FeOffset(1, 1)
    assert isinstance(primitive, svg.Filter) and original.parent is None


def test_strength_mixes_the_effect_with_the_element() -> None:
    half = flood("blue").strength(0.5)
    assert half.primitives[-1].get("operator") == "arithmetic"
    assert np.allclose(pixel(flood("blue").strength(0)), (1, 1, 1))
    assert np.allclose(pixel(flood("blue").strength(1)), (0, 0, 1))
    assert np.allclose(pixel(half), (0.5, 0.5, 1), atol=0.01)
    with pytest.raises(ValueError, match="between 0 and 1"):
        flood("blue").strength(1.5)


@pytest.mark.parametrize("expression", ["f - g", "f & g", "f ^ g", "f * g", "f @ g", "f / g", "f << g", "2 * f"])
def test_other_operators_raise_with_a_hint(expression: str) -> None:
    namespace = {"f": svg.filters.blur(), "g": svg.elements.FeOffset()}
    with pytest.raises(TypeError, match="layer"):
        eval(expression, namespace)


@pytest.mark.parametrize("expression", ["r + f", "f + r", "[r] + f", "r + p"])
def test_adding_an_element_and_a_filter_points_at_filtered(expression: str) -> None:
    namespace = {"f": svg.filters.blur(), "p": svg.elements.FeOffset(), "r": svg.rect(0, 0, 1, 1)}
    with pytest.raises(TypeError, match="filtered"):
        eval(expression, namespace)


def test_filtered_returns_a_copy_and_leaves_the_element() -> None:
    card = svg.rect(0, 0, 10, 10, fill="gold")
    soft = card.filtered(svg.filters.blur(2))
    assert card.get("filter") is None
    assert soft is not card and soft.get("filter").element.tag == "filter"


def test_chain_rewires_source_alpha_to_the_first_output() -> None:
    soft = svg.Filter(svg.elements.FeGaussianBlur(1))
    shadow = svg.Filter(svg.elements.FeOffset(2, 2, in_="SourceAlpha"))
    first, alpha, offset = (soft >> shadow).primitives
    assert alpha.tag == "feColorMatrix" and alpha.get("in") == first.result
    assert offset.get("in") == alpha.result
    assert [p.tag for p in (svg.Filter() >> shadow).primitives] == ["feOffset"]


def test_chain_keeps_filter_attributes_and_covers_both_regions() -> None:
    wide = svg.Filter(svg.elements.FeGaussianBlur(1), x="-20%", y="-20%", width="140%", height="140%",
                      color_interpolation_filters="sRGB")
    plain = svg.Filter(svg.elements.FeOffset(2, 2))
    chained = wide >> plain
    assert chained.get("width") == "140%" and chained.get("color-interpolation-filters") == "sRGB"
    assert (plain >> plain).get("width") is None


def test_primitive_chains_into_a_filter() -> None:
    blur = svg.elements.FeGaussianBlur(2)
    chained = blur >> svg.filters.blur(1)
    assert isinstance(chained, svg.Filter)
    assert [p.tag for p in chained.primitives] == ["feGaussianBlur", "feGaussianBlur"]
    assert chained.primitives[1].get("in") == chained.primitives[0].result
    assert isinstance(svg.Filter(svg.elements.FeOffset()) >> svg.elements.FeTile(), svg.Filter)
