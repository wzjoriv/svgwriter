"""``vs.Layout``: subclasses define ``arrange()``, get the box model and pins, and save as themselves."""

import warnings

import pytest

import vecscript as vs

pytestmark = pytest.mark.pure


class Diagonal(vs.Layout):
    def arrange(self, children, width, height):
        x = y = 0.0
        for child in children:
            box = self.box_of(child)
            self.put(child, x=x, y=y)
            x, y = x + box.width, y + box.height
        return x, y


def square(size: float = 10) -> vs.Rect:
    return vs.rect(0, 0, size, size)


def reopen(element: vs.Element) -> tuple[vs.Element, list[str]]:
    doc = vs.Document(200, 200)
    doc.add(element)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        opened = vs.Document.from_string(doc.to_string())
    return opened[0], [str(w.message) for w in caught if w.category is vs.errors.ComponentWarning]


def test_a_layout_without_arrange_names_the_class_and_the_method():
    class Empty(vs.Layout):
        pass

    with pytest.raises(TypeError, match=r"Empty can't be made: it doesn't define arrange\(\)"):
        Empty()


def test_layout_is_a_plain_group_class():
    assert type(vs.Layout) is type(vs.Group)
    assert all(issubclass(cls, vs.Layout) for cls in (vs.VStack, vs.HStack, vs.Grid, vs.Overlay, vs.TextBlock,
                                                       vs.Cascade))
    assert not issubclass(vs.Spacer, vs.Layout)


def test_arrange_places_children_inside_the_padding_and_box():
    a, b = square(), square()
    diagonal = Diagonal(a, b, padding=2, fill="white", corner_radius=3)
    assert diagonal.bbox == vs.BBox(0, 0, 24, 24)
    assert (b.bbox.x, b.bbox.y) == (12, 12)
    assert diagonal.box.bbox == vs.BBox(0, 0, 24, 24) and diagonal.box.rx == 3


def test_fixed_size_is_passed_to_arrange():
    seen = []

    class Probe(vs.Layout):
        def arrange(self, children, width, height):
            seen.append((width, height))
            return width or 0.0, height or 0.0

    assert Probe(width=50, padding=5).bbox.width == 50
    assert seen[-1] == (40, None)


def test_a_subclass_saves_and_reopens_as_itself():
    diagonal = Diagonal(square(), square(), padding=2)
    back, notes = reopen(diagonal)
    assert type(back) is Diagonal and not notes
    assert back.bbox == diagonal.bbox
    assert "Diagonal" not in " ".join(vs.components.list())


def test_pinned_children_are_left_out_of_arrange():
    counted = []

    class Count(Diagonal):
        def arrange(self, children, width, height):
            counted.append(len(children))
            return super().arrange(children, width, height)

    dot = vs.circle(0, 0, 3)
    layout = Count(square(), dot)
    layout.pin(dot, "top-right")
    assert layout.bbox.width == 10 and counted[-1] == 1


def test_clear_keeps_the_box():
    card = vs.VStack(square(), fill="surface")
    card.clear()
    assert len(card) == 0 and card.has_box
    card.add(square(20))
    assert card.box.bbox.width == 20


def test_settle_arranges_now():
    a, b = square(), square()
    row = vs.HStack(a, b, gap=2)
    assert row.settle() is row
    assert b.matrix.map(0, 0) == vs.Point(12, 0)


@pytest.mark.parametrize("arrange", [lambda self: (0, 0), lambda self, children: (0, 0),
                                     lambda self, children, width, height, extra: (0, 0)])
def test_arrange_with_the_wrong_signature_fails_at_class_creation(arrange) -> None:
    with pytest.raises(TypeError, match=r"write def arrange\(self, children, width, height\)"):
        type("Bad", (vs.Layout,), {"arrange": arrange})


def test_arrange_may_take_extra_optional_parameters() -> None:
    class Loose(vs.Layout):
        def arrange(self, children, width, height, *rest, scale=1.0):
            return 0.0, 0.0

    assert Loose().bbox.width == 0
