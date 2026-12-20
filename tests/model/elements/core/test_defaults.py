from __future__ import annotations

import pytest

import svgwriter as svg


class TestDefaults:
    def test_applies_and_restores(self) -> None:
        doc = svg.Document(100, 100)
        with doc.defaults(fill="red", stroke_width=2):
            a = doc.rect(0, 0, 10, 10)
            b = doc.text("hi", x=1, y=9)
        c = doc.rect(0, 0, 10, 10)
        assert (a.get("fill"), b.get("fill"), a.stroke_width) == ("red", "red", 2.0)
        assert c.get("fill") is None and c.get("stroke-width") is None
        assert "_defaults" not in doc.__dict__

    def test_explicit_wins_and_nesting_merges(self) -> None:
        doc = svg.Document(100, 100)
        with doc.defaults(fill="red", stroke="black"):
            with doc.defaults(fill="blue"):
                inner = doc.circle(5, 5, 2)
            outer = doc.circle(5, 5, 2)
            own = doc.circle(5, 5, 2, fill="green")
        assert (inner.get("fill"), inner.get("stroke")) == ("blue", "black")
        assert (outer.get("fill"), own.get("fill"), own.get("stroke")) == ("red", "green", "black")

    def test_restores_after_error(self) -> None:
        doc = svg.Document(100, 100)
        with pytest.raises(RuntimeError), doc.defaults(fill="red"):
            raise RuntimeError
        assert doc.rect(1, 1).get("fill") is None

    def test_group_has_its_own(self) -> None:
        doc = svg.Document(100, 100)
        with doc.group() as g:
            with g.defaults(stroke="navy"):
                inner = g.rect(0, 0, 5, 5)
            plain = g.rect(0, 0, 5, 5)
        assert inner.get("stroke") == "navy" and plain.get("stroke") is None

    def test_containers_definitions_and_connectors(self) -> None:
        doc = svg.Document(100, 100)
        with doc.defaults(opacity=0.5, fill="red"):
            group = doc.group()
            gradient = doc.linear_gradient()
            a, b = doc.rect(0, 0, 5, 5), doc.rect(50, 0, 5, 5)
            wire = doc.line(a, b)
        assert group.get("opacity") is None and gradient.get("opacity") is None
        assert wire.get("opacity") == 0.5 and a.get("opacity") == 0.5

    def test_typed_dict(self) -> None:
        look: svg.types.StyleKeywords = {"fill": "tomato", "font_size": 12}
        doc = svg.Document(100, 100)
        with doc.defaults(**look):
            assert doc.text("x").get("fill") == "tomato"
        assert doc.rect(0, 0, 4, 4, **look).get("fill") == "tomato"
        assert {"fill", "stroke_width", "opacity", "font_family", "letter_spacing"} <= set(svg.types.StyleKeywords.__annotations__)
