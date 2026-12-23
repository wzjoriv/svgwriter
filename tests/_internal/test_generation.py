import pytest

from svgwriter._internal._generation import Attributes, attributes_stamp, generation

pytestmark = pytest.mark.pure


@pytest.mark.parametrize("change", [
    lambda a: a.pop("fill", None),
    lambda a: a.setdefault("width", 5),
])
def test_a_write_that_changes_nothing_keeps_the_stamps(change) -> None:
    attributes = Attributes(width=1)
    stamp, current = attributes_stamp(attributes), generation()
    change(attributes)
    assert attributes_stamp(attributes) is stamp and generation() is current
    assert attributes == {"width": 1}


@pytest.mark.parametrize("change", [
    lambda a: a.pop("width"),
    lambda a: a.pop("width", None),
    lambda a: a.setdefault("height", 5),
])
def test_a_real_write_moves_the_stamps(change) -> None:
    attributes = Attributes(width=1)
    stamp, current = attributes_stamp(attributes), generation()
    change(attributes)
    assert attributes_stamp(attributes) is not stamp and generation() is not current


def test_popping_a_missing_key_without_a_default_still_raises() -> None:
    with pytest.raises(KeyError):
        Attributes().pop("fill")
