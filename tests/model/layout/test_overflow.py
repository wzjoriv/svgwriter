"""Layouts with a fixed size in a document warn once when their children need more room."""

import warnings
from collections.abc import Callable

import pytest

import svgwriter as svg

Build = Callable[[], svg.Element]


def _caught(build: Build) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        svg.ops.settle(svg.Document(10, 10).add(build()))
    return [str(w.message) for w in caught if w.category is svg.errors.LayoutOverflowWarning]


def test_hstack_names_needed_and_given_width() -> None:
    messages = _caught(lambda: svg.HStack(svg.rect(0, 0, 40, 10), svg.rect(0, 0, 40, 10), gap=10,
                                          padding=5, width=60, id="forecast"))
    assert messages == ["HStack 'forecast' overflows its width: the children need 100 but it is 60"]


def test_vstack_and_cross_axis() -> None:
    assert _caught(lambda: svg.VStack(svg.rect(0, 0, 10, 30), height=20)) == [
        "VStack overflows its height: the children need 30 but it is 20"]
    assert _caught(lambda: svg.HStack(svg.rect(0, 0, 10, 30), height=20)) == [
        "HStack overflows its height: the children need 30 but it is 20"]


def test_grid_overflows_its_width() -> None:
    messages = _caught(lambda: svg.Grid(svg.rect(0, 0, 40, 10), svg.rect(0, 0, 40, 10), columns=2, width=50))
    assert messages == ["Grid overflows its width: the children need 80 but it is 50"]


def test_warns_once_per_layout() -> None:
    def build() -> svg.Element:
        doc = svg.Document(10, 10)
        row = doc.add(svg.HStack(svg.rect(0, 0, 40, 10), width=20))
        _ = row.bbox
        row.gap = 2
        row.add(svg.rect(0, 0, 5, 5))
        _ = row.bbox
        return svg.group()
    assert len(_caught(build)) == 1


@pytest.mark.parametrize("write", [lambda doc: doc.to_string(), lambda doc: (doc.to_string(), doc.to_string())],
                         ids=["once", "twice"])
def test_writing_a_document_warns_once_per_overflow(write) -> None:
    doc = svg.Document(200, 50)
    doc.add(svg.HStack(svg.rect(0, 0, 100, 10), svg.rect(0, 0, 100, 10), width=50))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        write(doc)
    assert [str(w.message) for w in caught if w.category is svg.errors.LayoutOverflowWarning] == [
        "HStack overflows its width: the children need 200 but it is 50"]


def test_a_layout_in_no_document_waits() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        row = svg.HStack(svg.rect(0, 0, 40, 10), width=20)
        _ = row.bbox
    assert caught == []
    assert len(_caught(lambda: row)) == 1


@pytest.mark.parametrize("width", [None, 80, 81])
def test_fitting_content_is_quiet(width: float | None) -> None:
    assert _caught(lambda: svg.HStack(svg.rect(0, 0, 40, 10), svg.rect(0, 0, 40, 10), width=width)) == []


def test_reaching_into_the_padding_is_quiet() -> None:
    assert _caught(lambda: svg.HStack(svg.rect(0, 0, 56, 10), padding=5, width=60)) == []


def test_spacers_fit() -> None:
    assert _caught(lambda: svg.HStack(svg.rect(0, 0, 10, 10), svg.Spacer(), svg.rect(0, 0, 10, 10), width=50)) == []


def test_a_clipped_layout_is_quiet() -> None:
    assert _caught(lambda: svg.VStack(svg.rect(0, 0, 50, 50), width=20, height=30, clip=True)) == []


def test_max_width_lets_wrapped_text_grow_the_free_height() -> None:
    block = svg.TextBlock("The quick brown fox jumps over the lazy dog again and again", font_size=12)
    card = svg.VStack(block, max_width=90, padding=5)
    assert _caught(lambda: card) == []
    box, inner = card.bbox, block.bbox
    assert box is not None and inner is not None
    assert box.height == pytest.approx(inner.height + 10)


def test_children_taking_turns_share_their_place() -> None:
    def frames() -> svg.Element:
        names = [svg.text(name, font_size=20) for name in ("Fox", "Penguin", "Whale")]
        for index, name in enumerate(names):
            name.add(svg.elements.Set(attribute_name="visibility", to="visible", begin=f"{index}s", end=f"{index + 1}s"))
        return svg.HStack(*names, width=40)
    assert _caught(frames) == []


def test_the_warning_points_at_the_line_that_arranged_the_layout() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        svg.ops.settle(svg.Document(10, 10).add(svg.HStack(svg.rect(0, 0, 40, 10), width=20)))
    assert [w.filename for w in caught if w.category is svg.errors.LayoutOverflowWarning] == [__file__]
