"""``add(*children)`` adds several children at once on every container, returning them as a list."""

import pytest

import svgwriter as svg
from svgwriter import scene3d

pytestmark = pytest.mark.pure


def test_group_adds_several_in_order() -> None:
    group = svg.group()
    first, second = svg.circle(0, 0, 1), svg.rect(0, 0, 1, 1)
    assert group.add(first, second) == [first, second]
    assert list(group) == [first, second]


def test_one_child_comes_back_alone() -> None:
    group = svg.group()
    child = svg.circle(0, 0, 1)
    assert group.add(child) is child


def test_document_adds_several() -> None:
    doc = svg.Document(20, 20)
    added = doc.add(svg.circle(2, 2, 1), svg.circle(6, 6, 1))
    assert added == list(doc.root.children)


def test_layout_slots_every_child() -> None:
    row = svg.HStack()
    _, second = row.add(svg.rect(0, 0, 4, 4), svg.rect(0, 0, 4, 4))
    bbox = second.bbox
    assert bbox is not None and bbox.x == 4.0


def test_batch_expands_for_several() -> None:
    dots = svg.batch.circles([0, 10], 0, 2)
    dots.add(svg.rect(0, 0, 1, 1), svg.rect(2, 2, 1, 1))
    assert len(dots) == 4


def test_world_adds_several_nodes() -> None:
    world = scene3d.World()
    box, ball = world.add(scene3d.box(), scene3d.sphere())
    assert list(world) == [box, ball]


@pytest.mark.parametrize("owner", [svg.group(), svg.Document(4, 4), scene3d.World()])
def test_nothing_to_add_raises(owner: object) -> None:
    with pytest.raises(TypeError, match="at least one"):
        owner.add()  # type: ignore[attr-defined]


class _Plain:
    pass


@pytest.mark.parametrize("item", [object(), 3.5, _Plain()], ids=["object", "float", "plain-class"])
@pytest.mark.parametrize("target", ["document", "group"])
def test_an_undrawable_object_names_what_add_takes(item: object, target: str) -> None:
    host = svg.Document(10, 10) if target == "document" else svg.group()
    name = type(item).__name__
    with pytest.raises(TypeError, match=rf"cannot draw {name} objects: add\(\) takes elements.*__svgwriter__"):
        host.add(item)  # type: ignore[arg-type]


def test_document_iadd_converts_each_item_of_a_list() -> None:
    class Dot:
        def __svgwriter__(self) -> svg.Element:
            return svg.circle(0, 0, 1)

    doc = svg.Document(10, 10)
    doc += [Dot(), svg.rect(0, 0, 1, 1)]
    assert [child.tag for child in doc] == ["circle", "rect"]
    with pytest.raises(TypeError, match="cannot draw float objects"):
        doc += 3.5  # type: ignore[operator]
