"""References compare by what they point at: renamed, merged and shared definitions keep their references equal."""

from __future__ import annotations

import vecscript as vs
from vecscript.model.attributes import IRI, FuncIRI


def _skirt() -> vs.LinearGradient:
    return vs.gradients.blend("white", "gray", "black", x1=0, y1=0, x2=0, y2=1)


def test_a_reference_follows_its_element_through_a_rename():
    glow = vs.LinearGradient(id="glow")
    before = glow.url
    glow.id = "shine"
    assert before == glow.url
    assert before == FuncIRI("#shine")
    assert before != FuncIRI("#glow")


def test_a_copy_refers_as_its_original_does():
    doc = vs.Document()
    dot = doc.circle(0, 0, 3, fill=doc.defs.add(vs.LinearGradient(id="glow")))
    copy = doc.clone()
    copied = next(iter(copy.find_all(vs.Circle)))
    mine, theirs = dot.fill, copied.fill
    assert isinstance(mine, FuncIRI) and isinstance(theirs, FuncIRI)
    assert theirs.element is not mine.element
    assert theirs == mine == FuncIRI("#glow")


def test_plain_and_functional_references_stay_distinct():
    assert IRI("#a") != FuncIRI("#a")
    assert hash(FuncIRI("#a")) == hash(vs.LinearGradient(id="a").url)


def test_a_merged_definition_is_taken_as_the_one_standing_in_for_it():
    doc = vs.Document()
    first, second = doc.rect(0, 0, 4, 4, fill=_skirt()), doc.rect(8, 0, 4, 4, fill=_skirt())
    assert first.fill == second.fill
    assert doc.to_string().count("<linearGradient") == 1


def test_a_shared_definition_copy_is_taken_as_its_source():
    source = vs.Document()
    glow = source.defs.add(_skirt())
    doc = vs.Document()
    dot = doc.circle(0, 0, 3, fill=glow)
    assert dot.fill == glow.url
    doc.to_string()
    assert dot.fill == glow.url


def test_keycaps_sharing_a_gradient_save_no_box_edits():
    caps = vs.Grid(*(vs.Grid(vs.rect(0, 0, 20, 10), columns=1, padding=3, fill=_skirt()) for _ in range(4)),
                   columns=4, gap=2)
    doc = vs.Document()
    doc.add(vs.VStack(caps, padding=4))
    for cap in caps.find_all(vs.Grid):
        cap.box.id = None
    text = doc.to_string()
    assert "parts" not in text
    reopened = vs.Document.from_string(text)
    assert all(not (grid.to_params() or {}).get("parts") for grid in reopened.find_all(vs.Grid))
