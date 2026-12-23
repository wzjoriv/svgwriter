"""Code blocks: highlighted runs in the code roles, line numbers, highlighted lines, sessions and the plain fallback."""

from __future__ import annotations

import builtins
import warnings
from typing import Any

import pytest

import svgwriter as svg
from svgwriter.library import code
from svgwriter.library.code import _highlight


def roles(element: svg.Element) -> set[str]:
    """The code roles *element* uses, by name (``code.keyword``)."""
    return {name.removeprefix("role-").replace("-", ".") for node in element.iter() for name in node.classes
            if name.startswith("role-code")}


def texts(block: svg.Element) -> list[str]:
    return [line.text_content for line in block.find_all("text")]


def test_python_is_split_into_runs_in_the_token_roles() -> None:
    block = svg.CodeBlock('@cached\ndef area(r: int) -> float:\n    """Doc."""\n    return 3.14 * r  # pi r')
    assert {"code", "code.keyword", "code.function", "code.number", "code.comment", "code.string",
            "code.decorator"} <= roles(block)
    assert texts(block)[1] == "def area(r: int) -> float:"
    keyword = next(span for span in block.find_all("tspan") if span.text_content == "def")
    assert keyword.classes == ["role-code-keyword"]


def test_each_line_keeps_its_spaces_and_tabs_become_spaces() -> None:
    block = svg.CodeBlock("if x:\n\tpass", tab_size=2, language=None)
    lines = block.find_all("text")
    assert [line.text_content for line in lines] == ["if x:", "  pass"]
    assert all(str(line.get("xml:space")) == "preserve" for line in lines)


def test_line_numbers_count_from_start_and_widen_the_block() -> None:
    plain = svg.CodeBlock("a\nb\nc", language=None)
    numbered = svg.CodeBlock("a\nb\nc", language=None, line_numbers=True, start=9)
    assert texts(numbered) == ["9", "a", "10", "b", "11", "c"]
    assert numbered.bbox is not None and plain.bbox is not None
    assert numbered.bbox.width > plain.bbox.width
    assert "code.gutter" in roles(numbered)


def test_highlighted_lines_get_a_band_across_the_block() -> None:
    block = svg.CodeBlock("a\nb\nc", language=None, highlight=[2, 3], min_width=300)
    bands = [rect for rect in block.find_all("rect") if "role-code-highlight" in rect.classes]
    assert len(bands) == 2 and all(band.width == 300 for band in bands)
    assert block.bbox is not None and block.bbox.width == pytest.approx(300)


def test_setting_a_parameter_draws_the_block_again() -> None:
    block = svg.CodeBlock("x = 1")
    block.code = "y = 2\nz = 3"
    block.highlight = 2
    assert texts(block) == ["y = 2", "z = 3"]
    assert "code.highlight" in roles(block)


def test_the_font_size_on_the_block_sets_the_lines() -> None:
    small, large = svg.CodeBlock("x = 1", language=None), svg.CodeBlock("x = 1", language=None, font_size=28)  # pyright: ignore[reportCallIssue]  # element attributes on class components are not typed yet (TODO)
    assert small.bbox is not None and large.bbox is not None
    assert large.bbox.height > small.bbox.height and large.bbox.width > small.bbox.width
    assert "font-size:28" in large.to_string()


def test_a_session_splits_prompts_commands_and_output() -> None:
    block = svg.CodeBlock("$ ls\nnotes.txt\n$ ", language=None, prompt="$ ")
    assert block.lines == [[("prompt", "$ "), (None, "ls")], [("output", "notes.txt")], [("prompt", "$ ")]]
    assert {"code.prompt", "code.output"} <= roles(block)


def test_an_unknown_language_names_the_way_out() -> None:
    with pytest.raises(svg.errors.UnknownNameError, match="no highlighter for the language 'klingon'"):
        svg.CodeBlock("x", language="klingon")


def test_without_pygments_code_is_plain_and_warns_once(monkeypatch: pytest.MonkeyPatch) -> None:
    real = builtins.__import__

    def without_pygments(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "pygments" or name.startswith("pygments."):
            raise ImportError(name)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_pygments)
    monkeypatch.setattr(_highlight, "_warned", [])
    with pytest.warns(UserWarning, match=r"pysvgwriter\[code\]"):
        block = svg.CodeBlock("def f(): pass")
    assert block.lines == [[(None, "def f(): pass")]]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        svg.CodeBlock("x = 1")
    assert code.language_for("main.rs") is None
    assert code.display_name("python") == "Python"


def test_languages_by_file_name_and_their_display_names() -> None:
    assert code.language_for("main.rs") == "rust"
    assert code.display_name("py") == "Python"
    assert code.display_name("text") == "Plain Text"


def test_every_code_role_is_in_every_theme() -> None:
    used = roles(svg.CodeBlock("@d\ndef f(x=1, *a):\n    return 'a' + x  # c", line_numbers=True, highlight=1))
    used |= roles(svg.CodeBlock("+ new\n- old", language="diff"))
    for name in svg.themes.list():
        assert used <= set(svg.themes.get(name).roles), name


def test_a_dark_code_block_takes_its_roles_from_the_dark_theme() -> None:
    doc = svg.Document(400, 200)
    block = doc.add(svg.CodeBlock("x = 'a'", color_scheme="dark"))  # pyright: ignore[reportCallIssue]  # element attributes on class components are not typed yet (TODO)
    assert block.color_scheme == "dark"
    out = doc.to_string()
    dark = svg.themes.get("default").dark
    assert f".theme-default-dark.theme-default-dark.role-code-background {{ fill:{dark.palette.surface.hex}" in out
    assert ".theme-default-dark.theme-default-dark.role-code-string {" in out
    opened = [node for node in svg.Document.from_string(out).root.iter() if isinstance(node, svg.CodeBlock)]
    assert len(opened) == 1 and opened[0].color_scheme == "dark"


def test_dark_is_the_color_scheme_of_a_code_block() -> None:
    with pytest.raises(TypeError, match="dark"):
        svg.CodeBlock("x", dark=True)  # pyright: ignore[reportCallIssue]  # the wrong keyword is the point


def test_a_code_block_reopens_from_a_file() -> None:
    doc = svg.Document(400, 200)
    doc.add(svg.CodeBlock("print('hi')", line_numbers=True, highlight=1))
    opened = svg.Document.from_string(doc.to_string())
    blocks = [node for node in opened.root.iter() if isinstance(node, svg.CodeBlock)]
    assert len(blocks) == 1 and blocks[0].code == "print('hi')" and blocks[0].line_numbers
    assert "code_block" in svg.components.list(category="text")
