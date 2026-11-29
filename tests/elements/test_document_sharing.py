import re

import pytest

import svgwriter as svg


def _text(doc: svg.Document) -> str:
    return doc.to_string(pretty=False, xml_declaration=False)


def test_a_shared_definition_shows_later_edits_in_every_document():
    first, second = svg.Document(20, 20), svg.Document(20, 20)
    fade = svg.LinearGradient.horizontal("red", "blue")
    first.rect(0, 0, 10, 10, fill=fade)
    second.rect(0, 0, 10, 10, fill=fade)
    fade[0].set("stop-color", "green")
    for doc in (first, second):
        assert 'stop-color="green"' in _text(doc)


def test_shared_definitions_take_ids_numbered_in_each_document():
    first, second = svg.Document(20, 20), svg.Document(20, 20)
    second.rect(0, 0, 5, 5, fill=svg.LinearGradient.horizontal("black", "white"))
    fade = svg.LinearGradient.horizontal("red", "blue")
    first.rect(0, 0, 10, 10, fill=fade)
    second.rect(0, 0, 10, 10, fill=fade)
    text = _text(second)
    defined = re.findall(r'<linearGradient id="([^"]+)"', text)
    assert defined == ["linearGradient1", "linearGradient2"]
    assert set(re.findall(r"url\(#([^)]+)\)", text)) == set(defined)
    assert _text(second) == text


def test_a_shared_filter_keeps_its_result_names_consistent():
    first, second = svg.Document(20, 20), svg.Document(20, 20)
    second.circle(5, 5, 2, filter=svg.filters.drop_shadow())
    shadow = svg.filters.drop_shadow()
    first.circle(5, 5, 3, filter=shadow)
    second.circle(5, 5, 3, filter=shadow)
    text = _text(second)
    results = set(re.findall(r'result="([^"]+)"', text))
    inputs = set(re.findall(r' in2?="([^"]+)"', text)) - {"SourceAlpha", "SourceGraphic"}
    assert inputs <= results


def test_a_definition_used_many_times_is_written_once_per_document():
    first, second = svg.Document(20, 20), svg.Document(20, 20)
    fade = svg.LinearGradient.horizontal("red", "blue")
    for doc in (first, second):
        for x in range(3):
            doc.rect(x, 0, 1, 1, fill=fade)
        assert _text(doc).count("<linearGradient") == 1


def test_defining_a_shared_definition_explicitly_works_in_a_second_document():
    first, second = svg.Document(20, 20), svg.Document(20, 20)
    fade = first.define(svg.LinearGradient.horizontal("red", "blue"))
    assert second.define(fade) is fade
    fade[1].set("stop-color", "gold")
    assert 'stop-color="gold"' in _text(second)
    assert fade.parent is first.defs


def test_a_shared_definition_renders_in_the_second_document():
    first, second = svg.Document(4, 4), svg.Document(4, 4)
    fill = svg.LinearGradient.horizontal("red", "red")
    first.rect(0, 0, 4, 4, fill=fill)
    second.rect(0, 0, 4, 4, fill=fill)
    fill[0].set("stop-color", "blue")
    fill[1].set("stop-color", "blue")
    pixel = second.rasterize()[2, 2]
    assert pixel[2] > 0.9 and pixel[0] < 0.1


@pytest.mark.parametrize("move", ["add", "group", "iadd", "insert", "layout"])
def test_an_element_in_another_document_raises_with_the_clone_hint(move):
    first, second = svg.Document(20, 20), svg.Document(20, 20)
    dot = first.circle(5, 5, 2)
    with pytest.raises(svg.errors.OtherDocumentError, match=r"<circle> is already in another document; "
                       r"add circle\.clone\(\) for a copy"):
        if move == "add":
            second.add(dot)
        elif move == "group":
            second.group().add(dot)
        elif move == "iadd":
            second += dot
        elif move == "insert":
            second.root.insert(0, dot)
        else:
            second.add(svg.HStack()).add(dot)
    assert dot.root() is first.root


def test_swapping_across_documents_raises():
    first, second = svg.Document(20, 20), svg.Document(20, 20)
    a, b = first.circle(5, 5, 2), second.rect(0, 0, 1, 1)
    with pytest.raises(svg.errors.OtherDocumentError):
        a.swap(b)
    assert a.root() is first.root and b.root() is second.root


def test_moves_within_one_document_and_from_detached_trees_are_fine():
    doc = svg.Document(20, 20)
    dot = doc.circle(5, 5, 2)
    box = doc.group()
    box.add(dot)
    assert dot.parent is box
    doc.add(dot)
    assert dot.parent is doc.root
    loose = svg.group(svg.rect(0, 0, 1, 1))
    doc.add(loose[0])
    other = svg.Document(20, 20)
    other.add(dot.clone())
    assert dot.parent is doc.root and len(other.root) == 1
