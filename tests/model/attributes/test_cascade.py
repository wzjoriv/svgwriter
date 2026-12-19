from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.model.attributes.cascade import computed, matches, resolve_styles
from svgwriter.model.attributes.rules import parse_css


def tree() -> tuple[svg.Svg, svg.Group, svg.Rect]:
    root = svg.Svg()
    g = root.append(svg.Group(id="outer", class_="box", fill="blue", font_size=20))
    r = g.append(svg.Rect(0, 0, 1, 1, id="r", class_="a b", data_kind="x"))
    return root, g, r


class TestParse:
    def test_rules_comments_groups_important_and_at_rules(self) -> None:
        rules = parse_css("@import url(x.css); /* c */ rect, .a { fill: red; stroke: blue !important } @media print { g{} }")
        assert [r.selector for r in rules] == ["rect", ".a"]
        assert rules[0].declarations == (("fill", "red", False), ("stroke", "blue", True))

    def test_specificity(self) -> None:
        (rule,) = parse_css("g#x.a > rect[fill] { fill: red }")
        assert rule.specificity == (1, 2, 2)


class TestMatching:
    @pytest.mark.parametrize(
        ("selector", "expected"),
        [("rect", True), ("*", True), (".a", True), (".a.b", True), (".c", False), ("#r", True),
         ("rect#r.a", True), ("g rect", True), ("g > rect", True), ("svg > rect", False), ("svg rect", True),
         ("#outer .b", True), ("[data-kind]", True), ('[data-kind="x"]', True), ("[data-kind=y]", False),
         ("[class~=b]", True), ("rect:first-child", True), ("rect:hover", False), ("circle", False)],
    )
    def test_selectors(self, selector: str, expected: bool) -> None:
        _, _, r = tree()
        assert matches(r, selector) is expected


class TestComputed:
    def test_inheritance_and_non_inherited(self) -> None:
        _, g, r = tree()
        g.set("opacity", 0.5)
        assert r.computed("fill") == "blue" and r.computed("font_size") == 20 and r.computed("opacity") is None

    def test_precedence_inline_over_css_over_attribute(self) -> None:
        root, _, r = tree()
        root.append(svg.StyleTag("rect { fill: green } #r { stroke: red } .a { stroke: lime }"))
        assert r.computed("fill") == "green" and r.computed("stroke") == "red"
        r.set("fill", "orange")
        assert r.computed("fill") == "green"
        r.style = {"fill": "purple"}
        assert r.computed("fill") == "purple"

    def test_important_wins_over_specificity(self) -> None:
        root, _, r = tree()
        root.append(svg.StyleTag(".a { fill: red !important } #r { fill: green }"))
        assert r.computed("fill") == "red"

    def test_inherit_keyword_for_non_inherited_property(self) -> None:
        _, g, r = tree()
        g.set("opacity", 0.3)
        r.set("opacity", "inherit")
        assert r.computed("opacity") == 0.3

    def test_default(self) -> None:
        assert svg.Rect(0, 0, 1, 1).computed("stroke", "none") == "none"


def test_resolve_styles_bakes_css_into_attributes() -> None:
    root, _, r = tree()
    root.append(svg.StyleTag("rect { fill: green; stroke-width: 3 }"))
    r.style = {"stroke": "red"}
    resolve_styles(root)
    assert r.get("fill") == "green" and r.get("stroke") == "red" and not r.has("style")


@pytest.mark.parametrize(("selector", "expected"), [
    ("ellipse + circle", ["c1", "c2"]), ("circle + ellipse.b", []), ("g rect + circle", []),
    ("g > ellipse ~ circle", ["c1", "c2"]), ("svg g circle", ["c0", "c1", "c2"]), ('[class~="b"] + circle', ["c2"]),
])
def test_sibling_combinators_and_backtracking(selector, expected):
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg"><g><circle id="c0"/><ellipse class="a"/><circle id="c1"/>'
        '<ellipse class="a b"/><circle id="c2"/></g></svg>')
    assert [e.id for e in doc.root.iter("circle") if matches(e, selector)] == expected


def test_resolved_sheets_are_removed_so_inline_values_keep_winning():
    root = svg.Svg(svg.StyleTag(".a { fill: blue }"), svg.Rect(0, 0, 1, 1, class_="a", style="fill:red"))
    resolve_styles(root)
    rect = root.find(svg.Rect)
    assert rect.get("fill") == "red" and root.find(svg.StyleTag) is None
    assert computed(rect, "fill") == "red"


def test_inline_values_keep_winning_when_resolved_inside_frozen_rules():
    from svgwriter.model.attributes.rules import frozen_rules, rules_of

    rect = svg.Rect(0, 0, 1, 1, class_="a", style="fill:red")
    root = svg.Svg(svg.StyleTag(".a { fill: blue }"), rect)
    with frozen_rules():
        assert len(rules_of(root)) == 1
        resolve_styles(root)
        assert computed(rect, "fill") == "red"


@pytest.mark.parametrize("role", ["box", "raised"])
def test_own_text_weight_beats_its_role_in_raster_output(role: str) -> None:
    def ink(weight: int) -> float:
        doc = svg.Document(200, 60, theme="light")
        doc += svg.text("Forest", x=5, y=30, font_weight=weight).as_role("caption")
        doc += svg.rect(0, 40, 10, 10).as_role(role)    # "raised" has a theme effect
        return float(doc.rasterize(scale=2)[..., 3].sum())

    assert ink(900) > ink(400) * 1.1


def test_resolve_styles_can_keep_the_css_next_to_the_attributes():
    root = svg.Svg(svg.StyleTag(".a { fill: blue; stroke: green }"),
                   svg.Rect(0, 0, 1, 1, class_="a", style="fill:red", stroke="black"))
    resolve_styles(root, keep_css=True)
    rect = root.find(svg.Rect)
    assert rect.get("fill") == "red" and rect.get("stroke") == "green" and rect.has("style")
    assert root.find(svg.StyleTag) is not None and computed(rect, "fill") == "red"


def test_style_import_reads_a_local_sheet_next_to_the_file(tmp_path):
    (tmp_path / "sheets").mkdir()
    (tmp_path / "sheets" / "main.css").write_text('@import "more.css"; #a { fill: green }', encoding="utf-8")
    (tmp_path / "sheets" / "more.css").write_text("#b { FiLl: oRaNgE }", encoding="utf-8")
    page = tmp_path / "page.svg"
    page.write_text('<svg xmlns="http://www.w3.org/2000/svg"><style>@import url("sheets/main.css");'
                    '@import "missing.css";</style><rect id="a" fill="red"/><rect id="b"/></svg>', encoding="utf-8")
    doc = svg.Document.open(page)
    assert [str(computed(doc.get_element_by_id(name), "fill")).lower() for name in "ab"] == ["green", "orange"]


def test_xml_stylesheet_links_a_sheet_like_an_import(tmp_path):
    (tmp_path / "look.css").write_text("rect { fill: fuchsia }", encoding="utf-8")
    page = tmp_path / "page.svg"
    page.write_text('<?xml version="1.0"?>\n<?xml-stylesheet type="text/css" href="look.css"?>\n'
                    "<?xml-stylesheet href='other.css' alternate='yes'?>\n"
                    '<svg xmlns="http://www.w3.org/2000/svg"><rect id="a"/></svg>', encoding="utf-8")
    doc = svg.Document.open(page)
    assert str(computed(doc.get_element_by_id("a"), "fill")) == "fuchsia"
    assert '@import url("look.css");' in doc.to_string() and "other.css" not in doc.to_string()
