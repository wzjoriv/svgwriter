"""``Document.add_all`` adds every item like ``Group.add_all``."""

import vecscript as vs


def test_adds_in_order_and_returns_them() -> None:
    doc = vs.Document(20, 20)
    first, second = vs.circle(2, 2, 1), vs.circle(6, 6, 1)
    added = doc.add_all([first, second])
    assert added == [first, second]
    assert list(doc.root.children) == [first, second]


def test_adds_inside_an_open_group() -> None:
    doc = vs.Document(20, 20)
    with doc.group() as box:
        doc.add_all(vs.circle(i, i, 1) for i in range(3))
    assert len(box) == 3
