"""``svg.Cascade``: children piled with a step, reversed paint order and turned by fixed or seeded angles."""

import warnings

import pytest

import svgwriter as svg

pytestmark = pytest.mark.pure


def card() -> svg.Rect:
    return svg.rect(0, 0, 40, 60)


def test_children_step_by_the_offset():
    a, b, c = card(), card(), card()
    deck = svg.Cascade(a, b, c, offset=(12, 4))
    assert deck.bbox == svg.BBox(0, 0, 64, 68)
    assert [child.bbox.x for child in (a, b, c)] == [0, 12, 24]


def test_negative_offsets_pile_up_and_left():
    a, b = card(), card()
    svg.Cascade(a, b, offset=(-10, -5))
    assert (a.bbox.x, a.bbox.y, b.bbox.x, b.bbox.y) == (10, 5, 0, 0)


def test_box_model_and_padding():
    deck = svg.Cascade(card(), card(), offset=(10, 0), padding=4, fill="#eee", corner_radius=6)
    assert deck.bbox == svg.BBox(0, 0, 58, 68) and deck.box.rx == 6


def test_reverse_paints_the_first_child_on_top():
    a, b, c = card(), card(), card()
    deck = svg.Cascade(a, b, c, reverse=True)
    deck.settle()
    assert list(deck) == [c, b, a]
    assert deck.slots == [a, b, c]
    deck.reverse = False
    deck.settle()
    assert list(deck) == [a, b, c]


def test_fixed_rotation_turns_each_child_once():
    a = card()
    deck = svg.Cascade(a, rotate=90)
    first = deck.bbox
    assert (first.width, first.height) == pytest.approx((60, 40))
    deck.offset = (5, 5)
    assert (deck.bbox.width, deck.bbox.height) == pytest.approx((first.width, first.height))
    deck.rotate_children = 0
    assert (deck.bbox.width, deck.bbox.height) == pytest.approx((40, 60))


def test_random_rotation_is_seeded_and_in_range():
    one = svg.Cascade(*[card() for _ in range(5)], rotate=(-15, 15), seed=4)
    two = svg.Cascade(*[card() for _ in range(5)], rotate=(-15, 15), seed=4)
    assert one.angles(5) == two.angles(5)
    assert all(-15 <= angle <= 15 for angle in one.angles(5))
    assert one.bbox == two.bbox
    assert svg.Cascade(rotate=(-15, 15)).seed >= 0


def test_bad_arguments():
    with pytest.raises(ValueError, match="minimum"):
        svg.Cascade(rotate=(10, -10))
    with pytest.raises(ValueError, match="pair"):
        svg.Cascade(offset=(1, 2, 3))


def test_saves_and_reopens_with_its_angles():
    deck = svg.Cascade(*[card() for _ in range(3)], offset=(8, -6), rotate=(-20, 20), reverse=True)
    doc = svg.Document(200, 200)
    doc.add(deck)
    text = doc.to_string()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        back = svg.Document.from_string(text)
    assert not [w for w in caught if w.category is svg.errors.ComponentWarning]
    assert type(back[0]) is svg.Cascade and back[0].seed == deck.seed
    assert back.to_string() == text


@pytest.mark.parametrize("first", range(0, 2000, 250))
def test_reopens_to_the_same_digits_whatever_its_seed(first):
    for seed in range(first, first + 250):
        sizes = [(20 + seed % 7, 30 + seed % 11), (40, 60), (25.5, 12.25)][: 1 + seed % 3]
        doc = svg.Document(200, 200)
        doc.add(svg.Cascade(*[svg.rect(0, 0, w, h) for w, h in sizes], offset=(8 - seed % 5 * 3.7, -6 + seed % 4 * 1.3),
                            rotate=(-20 - seed % 9, 20 + seed % 13 / 3), reverse=seed % 2 == 0, seed=seed,
                            padding=seed % 3 * 1.5))
        text = doc.to_string()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            back = svg.Document.from_string(text)
        assert not [w for w in caught if w.category is svg.errors.ComponentWarning], seed
        assert type(back[0]) is svg.Cascade, seed
        assert back.to_string() == text, seed


def test_listed_with_the_layouts():
    assert "cascade" in svg.components.list("layout")
