import re
import warnings

import pytest

import vecscript as vs


def _drawing() -> str:
    doc = vs.Document(width=60, height=30)
    doc.rect(5, 5, 50, 20, filter=vs.filters.drop_shadow(), fill=vs.LinearGradient.horizontal("red", "blue"))
    return doc.to_string()


def test_output_does_not_depend_on_what_was_made_before():
    first = _drawing()
    for _ in range(3):
        vs.filters.glow(2)
        vs.LinearGradient.horizontal("white", "black")
    assert _drawing() == first


def test_filter_results_number_within_the_document_and_inputs_follow():
    text = _drawing()
    results = set(re.findall(r'result="([^"]+)"', text))
    inputs = {name for name in re.findall(r'in2?="([^"]+)"', text) if name.endswith("-out")}
    assert inputs <= results and "feGaussianBlur1-out" in results


def test_a_clone_in_the_same_document_gets_fresh_ids_and_its_references_follow():
    doc = vs.Document(width=60, height=30)
    r = doc.rect(width=10, height=10, id="r1")
    r.effect.neon()
    r.interact.hover(fill="red")
    r.animate.on("click").pulse(0.3)
    g = doc.group(id="g")
    g.add(vs.circle(1, 1, 1, id="c"))
    g.add(vs.rect(width=1, height=1, id="u", begin="c.click; 2s"))
    g.add(vs.use(href="#c", fill="url(#c)"))
    copy, group_copy = doc.add(r.clone()), doc.add(g.clone())
    out = doc.to_string()
    ids = re.findall(r'id="([^"]+)"', out)
    assert len(ids) == len(set(ids))
    assert copy.id == "r1-2" and group_copy.id == "g-2"
    assert out.count("#r1:hover") == 1 and out.count("#r1-2:hover") == 1
    assert out.count('begin="r1-2.click"') == 3 and out.count('begin="r1.click"') == 3
    assert 'begin="c-2.click; 2s"' in out and 'xlink:href="#c-2"' in out and 'fill="url(#c-2)"' in out
    assert out.count("<filter") == 1


def test_a_clone_keeps_its_ids_until_they_clash():
    r = vs.rect(width=1, height=1, id="r1")
    copy = r.clone()
    assert copy.id == "r1"
    assert vs.Document(10, 10).add(copy).id == "r1"
    doc = vs.Document(10, 10)
    doc.add(r)
    moved = doc.add(r.clone())
    assert moved.id == "r1-2"
    doc.add(moved)
    assert moved.id == "r1-2"
    third = doc.add(r.clone())
    assert third.id == "r1-3"


def _walks_of(doc: vs.Document, monkeypatch) -> list[None]:
    walks: list[None] = []
    real = vs.Element.iter

    def spy(self, *args, **kwargs):
        if self is doc.root:
            walks.append(None)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(vs.Element, "iter", spy)
    return walks


def test_adding_copies_does_not_walk_the_document(monkeypatch):
    star = vs.circle(0, 0, 1)
    vs.Document(10, 10).define(star)  # gives the source a generated id
    named = vs.group(vs.rect(0, 0, 1, 1, id="r"), id="m")
    doc = vs.Document(10, 10)
    doc.add(star.clone())
    doc.add(named.copy())
    walks = _walks_of(doc, monkeypatch)
    for n in range(20):
        doc.add(star.clone().translate(n, 0))
        doc.add(named.copy().translate(n, 0))
    assert len(walks) <= 1
    ids = [e.id for e in doc.root.iter() if e.tag in ("g", "rect")]
    assert ids[:4] == ["m", "r", "m-2", "r-2"] and len(set(ids)) == len(ids)
    assert all(doc.root.get_element_by_id(str(i)) is not None for i in ids)


def test_generated_ids_skip_ids_set_by_hand_between_adds():
    doc = vs.Document(10, 10)
    star = vs.circle(0, 0, 1)
    vs.Document(10, 10).define(star)
    doc.add(star.clone())
    doc.add(vs.rect(0, 0, 1, 1)).id = "circle2"
    later = doc.add(star.clone())
    assert later.id == "circle3"
    loose = doc.add(vs.rect(0, 0, 1, 1, id="x"))
    loose.remove()
    assert doc.root.get_element_by_id("x") is None
    assert doc.add(vs.rect(0, 0, 1, 1, id="x")).id == "x"


def test_a_copied_document_keeps_its_ids_when_its_elements_take_new_references():
    doc = vs.Document(60, 60)
    doc.rect(10, 10, 40, 40, id="card")
    copy = vs.Document(root=doc.root.clone())
    card = copy["card"]
    card.filter = vs.filters.glow(3)
    assert card.id == "card" and copy["card"] is card


def test_a_renamed_id_renames_its_selectors_and_urls_in_style_sheets():
    from vecscript.model.elements.core import rename_ids

    icon = vs.io.parse('<g><style>#dot { fill: #fff; stroke: url(#grad) } #dotted, .a #dot:hover{opacity:.5}'
                        ' @media print { #dot { fill: red } }</style><circle id="dot" r="2"/>'
                        '<linearGradient id="grad"/></g>')
    assert rename_ids(icon, icon.iter(), {"dot", "grad", "fff"}) == {"dot": "dot-2", "grad": "grad-2"}
    sheet = icon.find("style")
    assert isinstance(sheet, vs.StyleTag) and sheet.css == ("#dot-2 { fill: #fff; stroke: url(#grad-2) } #dotted, .a #dot-2:hover"
                                      "{opacity:.5} @media print { #dot-2 { fill: red } }")


def test_a_copy_with_its_own_style_sheet_keeps_its_look():
    doc = vs.Document(20, 20)
    doc.add(vs.io.parse('<g><style>#a{fill:red}</style><rect id="a" width="5" height="5"/></g>'))
    second = doc.add(vs.io.parse('<g><style>#a{fill:blue}</style><rect id="a" width="5" height="5"/></g>').copy())
    sheet, rect = second.find("style"), second.find("rect")
    assert isinstance(sheet, vs.StyleTag) and sheet.css == "#a-2{fill:blue}"
    assert rect is not None and rect.id == "a-2"


def test_an_added_id_another_element_holds_warns():
    doc = vs.Document(20, 20)
    doc.rect(0, 0, 5, 5, id="tile")
    with pytest.warns(vs.errors.DuplicateIdWarning, match=r"id 'tile' is already held by a <rect>.*<circle>"):
        doc.circle(10, 10, 4, id="tile")
    with pytest.warns(vs.errors.DuplicateIdWarning):
        doc.group().add(vs.io.parse('<g><rect id="tile" width="1" height="1"/></g>'))


def test_moves_copies_and_fresh_ids_do_not_warn():
    doc = vs.Document(20, 20)
    with warnings.catch_warnings():
        warnings.simplefilter("error", vs.errors.DuplicateIdWarning)
        tile = doc.rect(0, 0, 5, 5, id="tile")
        doc.group().add(tile)
        doc.add(tile.copy())
        doc.circle(1, 1, 1, id="other")
        doc.add(vs.io.parse('<g id="pair"><rect id="inner" width="1" height="1"/></g>'))
    assert sorted(node.id for node in doc.root.iter() if node.id) == ["inner", "other", "pair", "tile", "tile-2"]
