"""Plain content draws in the nearest theme: text nothing fills in its text color, in its ``fonts.family``."""

from __future__ import annotations

from typing import TypeVar

import pytest

import svgwriter as svg
from svgwriter.model.theme.plain import plain_family, theme_family

NAMES = svg.themes.list()
DARK = svg.themes.get("dracula")
PAPER = svg.themes.get("paper")
E = TypeVar("E", bound=svg.Element)


def lettering(theme: svg.Theme) -> str:
    return f".role-lettering {{ fill:{theme.palette.foreground.hex} }}"


def page(theme: svg.Theme | str | None = None) -> svg.Document:
    return svg.Document(200, 120, theme=theme)


def width(element: svg.Element) -> float:
    box = element.bbox
    assert box is not None
    return box.width


def found(doc: svg.Document, kind: type[E]) -> E:
    element = doc.root.find(kind)
    assert element is not None
    return element


@pytest.mark.parametrize("name", NAMES)
class TestDocumentText:
    def test_plain_text_takes_the_text_color_and_family(self, name: str) -> None:
        theme = svg.themes.get(name)
        doc = page(name)
        doc.text("Hello", x=10, y=20)
        out = doc.to_string()
        assert lettering(theme) in out and 'class="role-lettering">Hello</text>' in out
        assert f'font-family="{theme_family(theme)}"' in out.split(">")[1]

    def test_own_values_win(self, name: str) -> None:
        doc = page(name)
        doc.text("Red", x=10, y=20, fill="red", font_family="serif")
        out = doc.to_string()
        assert '<text x="10" y="20" fill="red" font-family="serif">Red</text>' in out
        assert "font-family" not in out.split(">")[1] and "role-lettering" not in out

    def test_a_fill_and_a_family_count_on_their_own(self, name: str) -> None:
        doc = page(name)
        doc.text("Red", x=10, y=20, fill="red")
        doc.text("Mono", x=10, y=40, font_family="monospace")
        out = doc.to_string()
        assert '<text x="10" y="20" fill="red">Red</text>' in out
        assert '<text x="10" y="40" font-family="monospace" class="role-lettering">Mono</text>' in out
        assert f'font-family="{theme_family(doc.theme)}"' in out.split(">")[1]

    def test_a_group_fill_or_role_reaches_the_text(self, name: str) -> None:
        doc = page(name)
        doc.group(svg.text("A", x=10, y=20), fill="tomato")
        doc.text("B", x=10, y=40).as_role("caption")
        assert "role-lettering" not in doc.to_string()

    def test_measuring_uses_the_family_it_is_drawn_in(self, name: str) -> None:
        doc = page(name)
        plain = doc.text("Wide words", x=10, y=20, font_size=20)
        given = doc.text("Wide words", x=10, y=50, font_size=20, font_family=theme_family(doc.theme))
        assert width(plain) == pytest.approx(width(given))

    def test_writing_leaves_the_tree_as_it_was(self, name: str) -> None:
        doc = page(name)
        doc.text("Hi", x=10, y=20)
        doc.group(svg.text("Inner", x=10, y=40), theme="paper" if name != "paper" else "dracula")
        before = [dict(node.attributes) for node in doc.root.iter()]
        doc.to_string()
        assert [dict(node.attributes) for node in doc.root.iter()] == before

    def test_the_file_reopens_to_the_same_output(self, name: str) -> None:
        doc = page(name)
        doc.text("Hi", x=10, y=20)
        doc.line(0, 0, 20, 20)
        doc.add(svg.TextBlock("Wrapped words here", width=60))
        doc.group(svg.text("Inner", x=10, y=40), color_scheme="dark")
        text = doc.to_string()
        assert svg.Document.from_string(text).to_string() == text


class TestDefaultTheme:
    def test_a_plain_file_carries_no_svgwriter_attributes(self) -> None:
        doc = page()
        doc.text("Plain", x=10, y=20)
        doc.line(0, 0, 20, 20)
        out = doc.to_string()
        assert "svgwriter:" not in out and "role-lettering" in out

    def test_a_document_without_text_gains_no_family(self) -> None:
        doc = page()
        doc.rect(0, 0, 10, 10)
        assert "font-family" not in doc.to_string()

    def test_text_outside_a_document_takes_the_theme_in_effect(self) -> None:
        label = svg.text("Loose", x=0, y=20)
        assert plain_family(label) == theme_family(svg.themes.default)
        with PAPER:
            assert plain_family(label) == theme_family(PAPER)


class TestScopes:
    def test_a_scope_sets_its_text_in_its_family_and_color(self) -> None:
        doc = page(DARK)
        group = doc.group(svg.text("Paper", x=10, y=20), theme="paper")
        out = doc.to_string()
        assert f".theme-paper.theme-paper.role-lettering {{ fill:{PAPER.palette.foreground.hex} }}" in out
        assert f'class="role-scope theme-paper" font-family="{theme_family(PAPER)}"' in out
        assert plain_family(group[0]) == theme_family(PAPER)

    def test_a_scope_of_the_same_family_adds_none(self) -> None:
        doc = page("default")
        doc.group(svg.text("Dark", x=10, y=20), color_scheme="dark")
        assert doc.to_string().count("font-family=") == 1

    def test_a_side_with_its_own_fonts_measures_in_them(self) -> None:
        doc = page(PAPER)
        label = doc.text("Noir", x=10, y=20, font_size=20)
        light = width(label)
        doc.color_scheme = "dark"
        assert plain_family(label) == theme_family(PAPER.dark) != theme_family(PAPER)
        assert width(label) != pytest.approx(light)

    def test_a_with_block_scope_takes_its_family(self) -> None:
        doc = page(DARK)
        with PAPER:
            label = doc.text("Block", x=10, y=20)
        assert plain_family(label) == theme_family(PAPER)
        assert f'class="role-lettering theme-paper" font-family="{theme_family(PAPER)}">Block' in doc.to_string()

    def test_a_family_around_the_scope_wins(self) -> None:
        doc = page(DARK)
        outer = doc.group(font_family="monospace")
        outer.add(svg.group(svg.text("Mono", x=10, y=20), theme="paper"))
        out = doc.to_string()
        assert out.count("font-family=") == 1 and 'font-family="monospace"' in out


class TestReopened:
    def test_a_value_set_after_opening_wins(self) -> None:
        doc = page(DARK)
        doc.text("Hi", x=10, y=20)
        doc.line(0, 0, 20, 20)
        again = svg.Document.from_string(doc.to_string())
        found(again, svg.Text).fill = "red"
        found(again, svg.Line).stroke = "blue"
        out = again.to_string()
        assert '<text x="10" y="20" fill="red">Hi</text>' in out
        assert '<line x1="0" y1="0" x2="20" y2="20" stroke="blue"/>' in out

    def test_a_theme_set_after_opening_restyles_the_family(self) -> None:
        doc = page(DARK)
        doc.text("Hi", x=10, y=20)
        again = svg.Document.from_string(doc.to_string())
        assert again.root.get("font-family") is None
        again.theme = PAPER
        assert f'font-family="{theme_family(PAPER)}"' in again.to_string()

    def test_an_own_role_stays(self) -> None:
        doc = page(DARK)
        doc.text("Hi", x=10, y=20, fill="red").as_role("lettering")
        again = svg.Document.from_string(doc.to_string())
        assert found(again, svg.Text).classes == ["role-lettering"]

    def test_a_file_written_before_keeps_its_family(self) -> None:
        old = ('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20" font-family="sans-serif">'
               '<style id="svgwriter-theme" type="text/css">.role-ink { stroke:#1f2933 }</style>'
               '<text x="0" y="10">Old</text></svg>')
        again = svg.Document.from_string(old)
        assert again.root.get("font-family") == "sans-serif"


class TestBatches:
    def test_a_compact_text_batch_draws_like_its_items(self) -> None:
        doc = page(DARK)
        doc += svg.batch.texts(["a", "b"], x=[10, 30], y=20)
        out = doc.to_string()
        assert lettering(DARK) in out and '<g class="role-lettering">' in out
        assert f'font-family="{theme_family(DARK)}"' in out

    def test_a_compact_line_batch_takes_ink(self) -> None:
        doc = page(DARK)
        doc += svg.batch.lines(0, 0, [5, 10], 5)
        assert '<g class="role-ink">' in doc.to_string()

    def test_item_values_win(self) -> None:
        doc = page(DARK)
        doc += svg.batch.texts(["a", "b"], x=[10, 30], y=20, fill=["red", "blue"],
                               font_family=["serif", "monospace"])
        out = doc.to_string()
        assert "role-lettering" not in out and "font-family" not in out.split("<g")[0]

    def test_the_file_reopens_to_the_same_output(self) -> None:
        doc = page(DARK)
        doc += svg.batch.texts(["a", "b"], x=[10, 30], y=20)
        text = doc.to_string()
        assert svg.Document.from_string(text).to_string() == text
