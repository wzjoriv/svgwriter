from __future__ import annotations

import doctest
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.model.elements.core._factory import DEFINED, PLACED

pytestmark = pytest.mark.pure


class TestDocument:
    def test_group_context_manager_nests(self) -> None:
        doc = svg.Document(100, 100)
        with doc.group(fill="red") as outer:
            doc.add(svg.Rect(0, 0, 1, 1))
            with doc.group(id="inner") as inner:
                doc.add(svg.Circle(0, 0, 1))
            doc.add(svg.Line())
        doc.add(svg.Ellipse(0, 0, 1, 1))
        assert [c.tag for c in outer] == ["rect", "g", "line"]
        assert [c.tag for c in inner] == ["circle"]
        assert doc.current is doc.root
        assert [c.tag for c in doc.root] == ["g", "ellipse"]

    def test_stack_unwinds_on_error(self) -> None:
        doc = svg.Document(10, 10)
        with pytest.raises(RuntimeError), doc.group():
            raise RuntimeError
        assert doc.current is doc.root

    def test_nest_any_container(self) -> None:
        doc = svg.Document(10, 10)
        with doc.nest(svg.A(href="https://example.org")) as link:
            doc.add(svg.Text("go"))
        assert len(link) == 1

    def test_define_title_description(self) -> None:
        doc = svg.Document(10, 10)
        grad = doc.define(svg.RadialGradient())
        doc.accessible_title("T")
        doc.accessible_description("D")
        assert grad.id and grad.parent is doc.defs
        assert doc.root[0].tag == "title"
        assert doc.get_element_by_id(grad.id) is grad
        assert len(list(doc.root.iter())) == 5 and len(doc) == 0

    def test_writing_context_manager(self, tmp_path: Path) -> None:
        target = tmp_path / "w.svg"
        with svg.Document.writing(target, width=20, height=20, options=svg.io.SerializeOptions(pretty=False)) as doc:
            doc.add(svg.Rect(1, 1, 2, 2))
        text = target.read_text(encoding="utf-8")
        assert text.count("\n") == 1
        assert svg.Document.open(target).root.find(svg.Rect) is not None

    def test_from_string_requires_svg_root(self) -> None:
        with pytest.raises(ValueError):
            svg.Document.from_string("<rect/>")
        doc = svg.Document.from_string(svg.Document(5, 5).to_string())
        assert doc.root.view_box == svg.ViewBox(0, 0, 5, 5)

    def test_size_without_view_box(self) -> None:
        doc = svg.Document(width=10)
        assert doc.root.get("width") == 10 and doc.root.view_box is None


class TestTextHelpers:
    def test_title_heading_body_take_roles(self) -> None:
        doc = svg.Document(200, 100)
        title = doc.title("Report", x=10, y=30, text_anchor="start")
        heading = doc.heading("Part", level=3, x=10, y=60)
        body = doc.body("Text", x=10, y=80, fill="red")
        assert (title.tag, title.classes, title.get("x")) == ("text", ["role-title"], 10)
        assert heading.classes == ["role-heading-3"] and body.classes == ["role-body"]
        assert body.style["fill"] == "red"
        out = doc.to_string()
        assert ".role-heading-3" in out and "<title" not in out
        assert list(doc) == [title, heading, body]

    def test_heading_level_defaults_to_one(self) -> None:
        assert svg.Document(10, 10).heading("H").classes == ["role-heading-1"]

    @pytest.mark.parametrize("level", [0, 7, 1.5, True])
    def test_heading_level_range(self, level: object) -> None:
        with pytest.raises(ValueError, match="heading level must be 1 to 6"):
            svg.Document(10, 10).heading("H", level=level)  # type: ignore[arg-type]

    def test_accessible_title_is_the_title_element(self) -> None:
        doc = svg.Document(10, 10)
        doc.title("Visible")
        doc.accessible_title("Name")
        assert doc.root[0].tag == "title" and doc.root[0].children == ["Name"]


@pytest.mark.parametrize("name", [*PLACED, *DEFINED])
def test_shortcut_docstring_examples_run(name):
    runner = doctest.DocTestRunner()
    docstring = getattr(svg.Document, name).__doc__ or ""
    runner.run(doctest.DocTestParser().get_doctest(docstring, {}, name, None, 0))
    assert runner.summarize(verbose=False).failed == 0
