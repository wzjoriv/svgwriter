"""The line-style path effects: wiggle, zigzag, scallop, sketch and dotted."""

import numpy as np
import pytest

import vecscript as vs

NEW = ("wiggle", "zigzag", "scallop", "sketch", "dotted")
SHAPES = {
    "line": lambda: vs.line(0, 20, 90, 20, stroke="black", fill="none"),
    "curve": lambda: vs.path("M0 30 C30 0 60 40 90 10", stroke="black", fill="none"),
    "rect": lambda: vs.rect(10, 10, 70, 40, stroke="black", fill="none"),
    "circle": lambda: vs.circle(45, 30, 22, stroke="black", fill="none"),
}


@pytest.mark.parametrize("name", NEW)
def test_each_is_listed_and_an_op(name: str) -> None:
    assert name in vs.registry.path_effect.list() and name in vs.path_effects.list()
    assert name in vs.ops.__all__
    assert getattr(vs.path_effects, name) is getattr(vs.ops, name) is vs.registry.path_effect.get(name)


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("name", NEW)
def test_each_draws_every_outline_and_reopens(name: str, shape: str) -> None:
    doc = vs.Document(100, 60)
    drawn = doc.add(SHAPES[shape]().path_effect(name))
    assert drawn.tag == "path" and len(drawn.d) > 2
    pixels = doc.rasterize(background="white")
    assert (pixels[..., 0] < 0.5).sum() > 20
    reopened = vs.Document.from_string(doc.to_string())
    assert np.abs(reopened.rasterize(background="white") - pixels).max() < 0.02


@pytest.mark.parametrize("name", NEW)
def test_the_preset_and_the_op_draw_the_same(name: str) -> None:
    curve = SHAPES["curve"]()
    assert str(curve.path_effect(name).d) == str(getattr(vs.ops, name)(curve))
    assert str(getattr(curve.path_effect, name)().d) == str(getattr(vs.ops, name)(curve))


def test_wiggle_and_zigzag_swing_by_their_amplitude() -> None:
    line = vs.line(0, 0, 80, 0)
    for name in ("wiggle", "zigzag"):
        box = getattr(vs.ops, name)(line, 10, 4).bbox
        assert box.height == pytest.approx(8, abs=0.05) and box.width == pytest.approx(80, abs=0.05)


def test_closed_outlines_close_after_a_whole_number_of_waves() -> None:
    ring = vs.circle(0, 0, 20)
    for name in ("wiggle", "zigzag", "scallop"):
        data = getattr(vs.ops, name)(ring)
        assert type(data[-1]).__name__ == "ClosePath"


def test_scallops_bulge_out_or_bite_in() -> None:
    square = vs.rect(0, 0, 40, 40)
    out, bitten = vs.ops.scallop(square, 10).bbox, vs.ops.scallop(square, 10, inward=True).bbox
    assert not out.empty and not bitten.empty
    assert out.width == pytest.approx(50, abs=0.1)
    assert bitten.width == pytest.approx(40, abs=0.1)


def test_sketch_draws_each_pass_and_repeats_per_seed() -> None:
    card = vs.rect(0, 0, 40, 20)
    strokes = vs.ops.sketch(card, 3, seed=2)
    assert sum(type(command).__name__ == "MoveTo" for command in strokes) == 3
    assert str(strokes) == str(vs.ops.sketch(card, 3, seed=2)) != str(vs.ops.sketch(card, 3, seed=3))
    with pytest.raises(ValueError, match="passes"):
        vs.ops.sketch(card, 0)


def test_dotted_fills_with_the_stroke() -> None:
    dots = vs.line(0, 0, 30, 0, stroke="crimson").path_effect("dotted", 10, 1)
    assert dots.get("fill") == "crimson"
    assert sum(type(command).__name__ == "MoveTo" for command in dots.d) == 4


@pytest.mark.parametrize("name", ["wiggle", "zigzag", "scallop", "dotted"])
def test_lengths_must_be_positive(name: str) -> None:
    with pytest.raises(ValueError, match="positive"):
        getattr(vs.ops, name)(vs.line(0, 0, 10, 0), 0)


def test_lengths_resolve_in_page_units() -> None:
    doc = vs.Document(size="a4")
    in_mm = doc.add(vs.line(0, 0, 50, 0, stroke="black").path_effect("zigzag", vs.mm(5), vs.mm(1)))
    plain = doc.add(vs.line(0, 0, 50, 0, stroke="black").path_effect("zigzag", 5, 1))
    assert str(in_mm.d) == str(plain.d)


@pytest.mark.parametrize(("name", "args", "kwargs"), [
    ("wiggle", (12, 3), {}), ("zigzag", (10, 4), {}), ("scallop", (10,), {"inward": True}),
    ("sketch", (3, 2), {"seed": 4}), ("dotted", (8, 2), {}),
])
def test_element_methods_match_the_preset_and_the_function(name: str, args: tuple, kwargs: dict) -> None:
    card = vs.rect(0, 0, 64, 40, fill="#e0f2fe", stroke="#0369a1")
    method = (card.path_effect.wiggle if name == "wiggle" else getattr(card, name))(*args, **kwargs)
    assert str(method.d) == str(card.path_effect(name, *args, **kwargs).d)
    assert str(method.d) == str(getattr(vs.ops, name)(card, *args, **kwargs))
    assert str(method.d) == str(getattr(card.path_effect, name)(*args, **kwargs).d)


def test_wiggle_on_an_element_is_still_the_animation() -> None:
    with pytest.raises(AttributeError, match="animate.wiggle"):
        _ = vs.rect(0, 0, 1, 1).wiggle
