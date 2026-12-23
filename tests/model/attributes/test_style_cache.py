from __future__ import annotations

import svgwriter as svg
from svgwriter.model.attributes.cascade import computed
from svgwriter.model.attributes.rules import parse_css, rule_set, set_class_rules


def styled(css: str) -> tuple[svg.Svg, svg.Group, svg.Rect]:
    root = svg.Svg()
    root.add(svg.StyleTag(css))
    group = root.add(svg.Group(class_="box"))
    rect = group.add(svg.Rect(0, 0, 1, 1, class_="a"))
    return root, group, rect


class TestInvalidation:
    def test_class_change(self) -> None:
        _, _, rect = styled(".a { fill: red } .b { fill: blue }")
        assert rect.computed("fill") == "red"
        rect.set("class", "b")
        assert rect.computed("fill") == "blue"
        rect.set("class", None)
        assert rect.computed("fill") is None

    def test_id_and_attribute_change(self) -> None:
        _, _, rect = styled("#r { fill: red } [data-k=x] { stroke: blue }")
        assert rect.computed("fill") is None and rect.computed("stroke") is None
        rect.set("id", "r")
        rect.set("data-k", "x")
        assert rect.computed("fill") == "red" and rect.computed("stroke") == "blue"
        rect.set("data-k", "y")
        assert rect.computed("stroke") is None

    def test_style_rule_change(self) -> None:
        root, _, rect = styled(".a { fill: red }")
        assert rect.computed("fill") == "red"
        sheet = next(root.iter("style"))
        sheet.children[:] = [".a { fill: green }"]
        assert rect.computed("fill") == "green"
        root.add(svg.StyleTag(".a { fill: navy }"))
        assert rect.computed("fill") == "navy"

    def test_inline_style_change(self) -> None:
        _, _, rect = styled(".a { fill: red }")
        rect.style = "fill: lime"
        assert rect.computed("fill") == "lime"
        rect.style = {"fill": "teal"}
        assert rect.computed("fill") == "teal"

    def test_ancestor_class_change(self) -> None:
        _, group, rect = styled(".box .a { fill: red } .other .a { fill: blue }")
        assert rect.computed("fill") == "red"
        group.set("class", "other")
        assert rect.computed("fill") == "blue"

    def test_inserted_element(self) -> None:
        _, group, rect = styled(".a:first-child { fill: red } circle + .a { stroke: blue }")
        assert rect.computed("fill") == "red" and rect.computed("stroke") is None
        group.insert(0, svg.Circle(r=1))
        assert rect.computed("fill") is None and rect.computed("stroke") == "blue"

    def test_moved_under_new_ancestor(self) -> None:
        root, group, rect = styled(".wrap .a { fill: red }")
        assert rect.computed("fill") is None
        wrap = root.add(svg.Group(class_="wrap"))
        group.remove(rect)
        wrap.add(rect)
        assert rect.computed("fill") == "red"

    def test_class_rules_change(self) -> None:
        root = svg.Svg()
        rect = root.add(svg.Rect(0, 0, 1, 1, class_="a"))
        set_class_rules(root, {"a": parse_css(".a { fill: red }")})
        assert computed(rect, "fill") == "red"
        set_class_rules(root, {"a": parse_css(".a { fill: blue }")})
        assert computed(rect, "fill") == "blue"

    def test_theme_change(self) -> None:
        doc = svg.Document(10, 10)
        rect = doc.rect(0, 0, 1, 1).as_role("surface")
        light = rect.computed("fill")
        doc.theme = svg.themes.get("default").dark
        assert rect.computed("fill") != light
        doc.theme = "default"
        assert rect.computed("fill") == light


class TestSharing:
    def test_equal_rules_share_one_index(self) -> None:
        assert rule_set(parse_css(".a { fill: red }")) is rule_set(parse_css(".a { fill: red }"))

    def test_index_keeps_cascade_order(self) -> None:
        _, _, rect = styled("rect { fill: red } .a { fill: blue } * { fill: green !important }")
        assert rect.computed("fill") == "green"

    def test_text_measure_follows_edits(self) -> None:
        label = svg.text("8", font_size=10)
        stack = svg.VStack(label)
        small = stack.bbox.height
        label.set("font-size", 40)
        assert stack.bbox.height > small


def test_frozen_rules_ignore_an_entry_left_by_a_tree_whose_id_was_reused():
    from svgwriter.model.attributes.rules import _FROZEN, frozen_rules, rules_of

    gone = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><style>.old{fill:red}</style></svg>').root
    live = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><style>.new{fill:blue}</style></svg>').root
    with frozen_rules():
        cache = _FROZEN.get()
        cache[id(live)] = (gone, rules_of(gone))
        assert [rule.selector for rule in rules_of(live)] == [".new"]


def test_collected_rules_are_kept_until_the_tree_changes():
    from svgwriter.model.attributes.rules import rules_of

    doc = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><style>.a{fill:red}</style>'
                    '<rect class="a" width="1" height="1"/></svg>')
    assert rules_of(doc) is rules_of(doc)
    assert computed(next(doc.iter("rect")), "fill") == "red"
    sheet = next(doc.iter("style"))
    sheet.children[0] = ".a{fill:blue}"
    assert computed(next(doc.iter("rect")), "fill") == "blue"
