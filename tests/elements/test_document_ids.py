import re

import svgwriter as svg


def _drawing() -> str:
    doc = svg.Document(width=60, height=30)
    doc.rect(5, 5, 50, 20, filter=svg.filters.drop_shadow(), fill=svg.LinearGradient.horizontal("red", "blue"))
    return doc.to_string()


def test_output_does_not_depend_on_what_was_made_before():
    first = _drawing()
    for _ in range(3):
        svg.filters.glow(2)
        svg.LinearGradient.horizontal("white", "black")
    assert _drawing() == first


def test_filter_results_number_within_the_document_and_inputs_follow():
    text = _drawing()
    results = set(re.findall(r'result="([^"]+)"', text))
    inputs = {name for name in re.findall(r'in2?="([^"]+)"', text) if name.endswith("-out")}
    assert inputs <= results and "feGaussianBlur1-out" in results


def test_a_clone_in_the_same_document_gets_fresh_ids_and_its_references_follow():
    doc = svg.Document(width=60, height=30)
    r = doc.rect(width=10, height=10, id="r1")
    r.effect.neon()
    r.interact.hover(fill="red")
    r.animate.on("click").pulse(0.3)
    g = doc.group(id="g")
    g.add(svg.circle(1, 1, 1, id="c"))
    g.add(svg.rect(width=1, height=1, id="u", begin="c.click; 2s"))
    g.add(svg.use(href="#c", fill="url(#c)"))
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
    r = svg.rect(width=1, height=1, id="r1")
    copy = r.clone()
    assert copy.id == "r1"
    assert svg.Document(10, 10).add(copy).id == "r1"
    doc = svg.Document(10, 10)
    doc.add(r)
    moved = doc.add(r.clone())
    assert moved.id == "r1-2"
    doc.add(moved)
    assert moved.id == "r1-2"
    third = doc.add(r.clone())
    assert third.id == "r1-3"
