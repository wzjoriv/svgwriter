"""A document's theme styles everything in it, like a ``with theme:`` block around its building and drawing."""

from __future__ import annotations

import warnings
from collections.abc import Callable, Iterator

import pytest

import svgwriter as svg
from svgwriter.model.theme.sheet import reshaped_classes
from svgwriter.model.theme.theme import theme_for

NAMES = svg.themes.list()
REOPENED = [pytest.param(name, marks=pytest.mark.xfail(strict=True, reason="a theme path effect draws plain shapes "
                                                       "again when the file is written once more"))
            if reshaped_classes(svg.themes.get(name)) else name for name in NAMES]
WIDE = {"callout.padding": 30, "callout.target_gap": 9, "callout.radius": 3, "text.line_height": 2.5,
        "code.padding": 40, "code.radius": 1, "chart.bar.radius": 0}
NARROW = {"callout.padding": 2, "callout.target_gap": 1, "text.line_height": 1, "code.padding": 3}


def wide(name: str) -> svg.Theme:
    return svg.themes.get(name).replace(name=f"{name}-wide", dimensions=WIDE)


def narrow(name: str) -> svg.Theme:
    return svg.themes.get(name).replace(name=f"{name}-narrow", dimensions=NARROW)


def other(name: str) -> svg.Theme:
    """A built-in theme with other colors than *name*."""
    return svg.themes.get("paper" if name == "dracula" else "dracula")


def primary(theme: svg.Theme | str) -> str:
    return str(svg.Theme.of(theme).palette.primary)


def scene(doc: svg.Document) -> svg.Document:
    """A callout on a box, code blocks made both ways, wrapped text and a chart."""
    box = doc.rect(0, 0, 60, 30)
    doc.add(svg.Callout("note", target=box))
    doc.components.CodeBlock("x = 1")
    doc += svg.CodeBlock("y = 2")
    doc += svg.TextBlock("one two three four", width=40)
    doc += svg.charts.Bar({"a": 3, "b": 5}, width=160, height=90)
    return doc


def code_x(block: svg.Element) -> float:
    """Where a code block's first line starts: its padding."""
    return float(block.find_all("text")[0].get("x"))  # type: ignore[arg-type]


@pytest.fixture
def registered() -> Iterator[Callable[[svg.Theme], svg.Theme]]:
    added: list[str] = []

    def register(theme: svg.Theme) -> svg.Theme:
        svg.registry.theme.register(theme)
        added.append(theme.name)
        return theme

    yield register
    for name in added:
        svg.registry.theme.unregister(name)


@pytest.mark.parametrize("name", NAMES)
class TestLikeAWithBlock:
    def test_the_output_is_the_with_block_output(self, name: str) -> None:
        theme = wide(name)
        with theme:
            inside = scene(svg.Document())
        given = scene(svg.Document(theme=theme))
        assert given.to_string() == inside.to_string()
        assert given.to_string() != scene(svg.Document(theme=name)).to_string()

    def test_sizes_left_at_none_come_from_the_document_theme(self, name: str) -> None:
        doc = svg.Document(theme=wide(name))
        text = doc.add(svg.TextBlock("a\nb"))
        block = doc.components.CodeBlock("x")
        assert text.line_height == 2.5 and code_x(block) == 40
        words = svg.TextBlock("hi")
        callout = doc.add(svg.Callout(words))
        content = words.bbox
        assert callout.bbox is not None and content is not None
        assert callout.bbox.width - content.width == pytest.approx(60)

    def test_given_values_win(self, name: str) -> None:
        doc = svg.Document(theme=wide(name))
        text = doc.add(svg.TextBlock("a\nb", line_height=3))
        block = doc.components.CodeBlock("x", padding=5)
        assert text.line_height == 3 and code_x(block) == 5

    def test_an_inner_with_block_wins(self, name: str) -> None:
        doc = svg.Document(theme=wide(name))
        with narrow(name):
            text = doc.add(svg.TextBlock("a\nb"))
            block = doc.components.CodeBlock("x")
        assert text.line_height == 1 and code_x(block) == 3
        doc.to_string()
        assert text.line_height == 1 and code_x(block) == 3

    def test_a_with_block_around_the_document_loses(self, name: str) -> None:
        with narrow(name):
            doc = svg.Document(theme=wide(name))
            text = doc.add(svg.TextBlock("a\nb"))
            block = doc.components.CodeBlock("x")
        assert text.line_height == 2.5 and code_x(block) == 40

    def test_an_element_scope_wins(self, name: str) -> None:
        doc = svg.Document(theme=wide(name))
        panel = doc.group()
        block = panel.add(svg.CodeBlock("x"))
        assert code_x(block) == 40
        panel.theme = narrow(name)
        assert code_x(block) == 3 and theme_for(block) is panel.theme


@pytest.mark.parametrize("name", NAMES)
class TestBuiltElsewhere:
    def test_an_element_built_before_follows_the_document(self, name: str) -> None:
        text, block = svg.TextBlock("a\nb"), svg.CodeBlock("x")
        assert code_x(block) == svg.themes.default.dimension("code.padding")
        doc = svg.Document(theme=wide(name))
        doc.add(text, block)
        assert text.line_height == 2.5 and code_x(block) == 40

    def test_a_with_block_closed_before_the_document_loses(self, name: str) -> None:
        with narrow(name):
            block = svg.CodeBlock("x")
        assert code_x(block) == 3
        doc = svg.Document(theme=wide(name))
        doc.add(block)
        assert code_x(block) == 40

    def test_a_component_inside_a_group_follows(self, name: str) -> None:
        group = svg.group(svg.CodeBlock("x"))
        svg.Document(theme=wide(name)).add(group)
        assert code_x(group[0]) == 40

    def test_changing_the_document_theme_restyles(self, name: str) -> None:
        with narrow(name):
            doc = svg.Document()
            text = doc.add(svg.TextBlock("a\nb"))
            block = doc.components.CodeBlock("x")
        assert text.line_height == 1 and code_x(block) == 3
        doc.theme = wide(name)
        assert text.line_height == 2.5 and code_x(block) == 40

    def test_moving_to_another_document_follows_it(self, name: str) -> None:
        first = svg.Document(theme=wide(name))
        block = first.components.CodeBlock("x")
        first.root.remove(block)
        svg.Document(theme=narrow(name)).add(block)
        assert code_x(block) == 3

    def test_a_drawing_edited_by_hand_is_kept(self, name: str) -> None:
        block = svg.CodeBlock("x")
        background = block.find_all("rect")[0]
        background.set("fill", "red")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            svg.Document(theme=wide(name)).add(block)
        assert block.find_all("rect")[0] is background and background.get("fill") == "red"

    def test_a_clone_draws_the_same(self, name: str) -> None:
        doc = svg.Document(theme=wide(name))
        with narrow(name):
            doc.components.CodeBlock("x")
        scene(doc)
        assert doc.clone().to_string() == doc.to_string()


class TestReopening:
    @pytest.mark.parametrize("name", NAMES)
    def test_a_registered_theme_reopens_to_the_same_output(self, name: str,
                                                           registered: Callable[[svg.Theme], svg.Theme]) -> None:
        theme = registered(wide(name))
        text = scene(svg.Document(theme=theme)).to_string()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            again = svg.Document.from_string(text)
        assert again.to_string() == text

    @pytest.mark.parametrize("name", REOPENED)
    def test_an_unregistered_theme_reopens_to_the_same_output(self, name: str) -> None:
        doc = scene(svg.Document(theme=wide(name)))
        with narrow(name):
            doc.components.CodeBlock("z")
        text = doc.to_string()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            again = svg.Document.from_string(text)
        assert again.to_string() == text

    @pytest.mark.parametrize("name", NAMES)
    def test_components_reopen_as_components(self, name: str) -> None:
        text = scene(svg.Document(theme=name)).to_string()
        again = svg.Document.from_string(text)
        assert any(isinstance(item, svg.CodeBlock) for item in again.root.iter())
        assert again.to_string() == text



@pytest.fixture
def framed() -> Iterator[type[svg.Group]]:
    """A component that draws a code block inside itself, registered for the test."""

    @svg.component("tests.theme.framed_code")
    class FramedCode(svg.Group):
        code: str = "x"

        def draw(self) -> svg.Element:
            return svg.CodeBlock(self.code)

    yield FramedCode
    svg.registry.component.unregister("tests.theme.framed_code")


@pytest.mark.parametrize("name", NAMES)
class TestNested:
    def test_a_component_drawn_by_another_draws_in_its_theme(self, name: str, framed: type[svg.Group]) -> None:
        doc = svg.Document(theme=wide(name))
        outer = doc.components.tests.theme.framed_code()
        with narrow(name):
            inner = doc.components.tests.theme.framed_code()
            added = doc.add(framed())
        assert code_x(outer[0]) == 40 and code_x(inner[0]) == 3 and code_x(added[0]) == 3
        inner.code = "y"
        assert code_x(inner[0]) == 3


@pytest.mark.parametrize("name", NAMES)
class TestInnerBlockColors:
    def test_an_inner_with_block_is_a_theme_scope(self, name: str) -> None:
        doc = svg.Document(theme=name)
        with other(name):
            doc.add(svg.rect(0, 0, 10, 10).as_role("surface"))
            doc.components.CodeBlock("x")
        given = svg.Document(theme=name)
        box = given.add(svg.rect(0, 0, 10, 10).as_role("surface"))
        block = given.components.CodeBlock("x")
        box.theme = block.theme = other(name)
        assert doc.to_string() == given.to_string()
        assert str(other(name).palette.surface) in doc.to_string()

    def test_the_scope_lasts_only_while_writing(self, name: str) -> None:
        doc = svg.Document(theme=name)
        with other(name):
            dot = doc.add(svg.circle(5, 5, 2).as_role("surface"))
        doc.to_string()
        assert dot.theme is None and theme_for(dot) is other(name)
        assert dot.shown_theme.name == other(name).name

    def test_a_block_of_the_document_theme_adds_no_scope(self, name: str) -> None:
        doc = svg.Document(theme=name)
        with svg.themes.get(name):
            doc.add(svg.rect(0, 0, 10, 10).as_role("surface"))
        assert "theme-" not in doc.to_string()

    def test_a_component_in_a_scope_is_not_taken_for_edited(self, name: str) -> None:
        doc = svg.Document(theme=name)
        with narrow(name):
            doc.components.CodeBlock("x")
        doc.components.CodeBlock("y").theme = narrow(name)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            doc.to_string()

    def test_roles_of_the_block_theme_are_known(self, name: str) -> None:
        only = svg.themes.get(name).replace(name=f"{name}-extra", roles={"tests.only": {"fill": "red"}})
        doc = svg.Document(theme=name)
        with only:
            mark = doc.add(svg.rect(0, 0, 10, 10).as_role("tests.only"))
        assert mark.classes == ["role-tests-only"]
        assert f".theme-{name}-extra.role-tests-only {{ fill:red }}" in doc.to_string()


@pytest.mark.parametrize("name", REOPENED)
def test_an_inner_scope_reopens_to_the_same_output(name: str) -> None:
    doc = scene(svg.Document(theme=name))
    with other(name):
        doc.add(svg.rect(0, 0, 10, 10).as_role("surface"))
        doc.components.CodeBlock("z")
    text = doc.to_string()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        again = svg.Document.from_string(text)
    assert again.to_string() == text
    assert sum(isinstance(item, svg.CodeBlock) for item in again.root.iter()) == 3


@pytest.mark.parametrize("name", NAMES)
class TestSheetName:
    def test_a_registered_variant_reopens_as_itself(self, name: str,
                                                   registered: Callable[[svg.Theme], svg.Theme]) -> None:
        theme = registered(wide(name))
        again = svg.Document.from_string(scene(svg.Document(theme=theme)).to_string())
        assert again.theme is theme
        assert code_x(again.root.find(svg.CodeBlock)) == 40  # type: ignore[arg-type]

    def test_the_named_theme_wins_over_a_look_alike_in_effect(self, name: str,
                                                             registered: Callable[[svg.Theme], svg.Theme]) -> None:
        theme = registered(wide(name))
        text = scene(svg.Document(theme=theme)).to_string()
        with narrow(name):
            again = svg.Document.from_string(text)
        assert again.theme is theme

    def test_a_file_without_components_carries_no_name(self, name: str) -> None:
        doc = svg.Document(theme=name)
        doc.add(svg.rect(0, 0, 10, 10).as_role("surface"))
        assert "sheet-theme" not in doc.to_string() and "svgwriter:" not in doc.to_string()


@pytest.mark.parametrize("name", NAMES)
class TestBoxPaints:
    def test_a_box_stroke_name_comes_from_the_document_theme(self, name: str) -> None:
        card = svg.VStack(svg.rect(0, 0, 10, 10), stroke="primary", padding=4)
        tab = svg.VStack(svg.rect(0, 0, 10, 10), stroke="primary", stroke_width=(0, 0, 2, 0))
        bubble = svg.Callout(svg.text("hi"), stroke="primary")
        svg.Document(theme=other(name)).add(card, tab, bubble)
        assert card.box is not None and bubble.box is not None
        assert str(card.box.stroke) == str(bubble.box.stroke) == primary(other(name))
        assert str(tab.parts.border.fill) == primary(other(name))

    def test_an_inner_with_block_paints_its_boxes(self, name: str) -> None:
        doc = svg.Document(theme=name)
        with other(name):
            card = doc.add(svg.VStack(svg.rect(0, 0, 10, 10), stroke="primary"))
        assert card.box is not None and str(card.box.stroke) == primary(other(name))

    def test_changing_the_document_theme_repaints_unless_edited(self, name: str) -> None:
        doc = svg.Document(theme=name)
        card = doc.add(svg.VStack(svg.rect(0, 0, 10, 10), stroke="primary"))
        edited = doc.add(svg.VStack(svg.rect(0, 0, 10, 10), stroke="primary"))
        assert edited.box is not None
        edited.box.stroke = "red"
        doc.theme = other(name)
        assert card.box is not None and str(card.box.stroke) == primary(other(name))
        assert str(edited.box.stroke) == str(svg.Color("red"))

    def test_an_effect_takes_the_element_theme(self, name: str) -> None:
        doc = svg.Document(theme=name)
        with other(name):
            badge = doc.add(svg.rect(0, 0, 10, 10))
        plain = doc.add(svg.rect(0, 0, 10, 10))
        badge.effect.sticker(animate=False)
        plain.effect.sticker(animate=False)
        assert str(badge.fill) == primary(other(name)) and str(plain.fill) == primary(name)
