"""Window frames: the window, the editor and the terminal size to their content, draw their parts and reopen."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.library.frames._constants import (
    EDITOR_ACTIVITY,
    EDITOR_BAR,
    EDITOR_FILES,
    EDITOR_MINIMUM,
    EDITOR_STATUS,
    TERMINAL_MINIMUM,
    WINDOW_MINIMUM,
    WINDOW_TITLE,
)


def roles(element: svg.Element) -> set[str]:
    return {name.removeprefix("role-").replace("-", ".") for node in element.iter() for name in node.classes
            if name.startswith("role-")}


def icons(element: svg.Element) -> set[str]:
    return {node.name for node in element.iter() if isinstance(node, svg.icons.Icon)}


def words(element: svg.Element) -> list[str]:
    return [text.text_content for text in element.find_all("text")]


def test_a_window_is_its_content_under_a_title_bar() -> None:
    frame = svg.frames.window(svg.rect(0, 0, 300, 200), title="App")
    assert frame.screen.bbox == svg.BBox(0, WINDOW_TITLE, 300, 200)
    assert frame.bbox == svg.BBox(0, 0, 300, 200 + WINDOW_TITLE)
    assert "App" in words(frame)
    assert svg.frames.window(None).screen.bbox == svg.BBox(0, WINDOW_TITLE, *WINDOW_MINIMUM)


def test_a_sized_window_fits_its_content() -> None:
    frame = svg.frames.window(svg.rect(0, 0, 100, 100), (400, 200))
    content = frame.display
    assert content is not None and content.parent is not None
    assert content.parent.bbox == pytest.approx(svg.BBox(100, WINDOW_TITLE, 200, 200))
    kept = svg.frames.window(svg.rect(0, 0, 100, 100), (400, 200), fit=None).display
    assert kept is not None and kept.parent is not None
    assert kept.parent.bbox == pytest.approx(svg.BBox(0, WINDOW_TITLE, 100, 100))


def test_the_chrome_styles_draw_their_buttons() -> None:
    mac, windows, plain = (svg.frames.window(None, chrome=style, title="T") for style in ("mac", "windows", "plain"))
    assert len(mac.find_all("circle")) == 3 and not icons(mac)
    assert icons(windows) == {"ui.minus", "ui.maximize", "ui.close"}
    assert not plain.find_all("circle") and not icons(plain)
    title = windows.find_all("text")[0]
    assert title.get("text-anchor") is None and mac.find_all("text")[0].get("text-anchor") == "middle"
    with pytest.raises(ValueError, match="unknown window chrome 'linux'"):
        svg.frames.window(None, chrome="linux")  # type: ignore[arg-type]


@pytest.mark.parametrize("make", [svg.frames.window, svg.frames.editor, svg.frames.terminal, svg.frames.browser,
                                  svg.frames.phone, svg.frames.tablet, svg.frames.laptop])
def test_every_frame_takes_a_shadow_level(make: object) -> None:
    flat, lifted = make(None), make(None, shadow=2)  # type: ignore[operator]
    doc = svg.Document(2000, 2000)
    doc.add(lifted)
    assert "<filter" in doc.to_string()
    plain = svg.Document(2000, 2000)
    plain.add(flat)
    assert "<filter" not in plain.to_string()
    with pytest.raises(ValueError, match="shadow"):
        make(None, shadow=-1)  # type: ignore[operator]


@pytest.mark.parametrize("make", [svg.frames.window, svg.frames.editor, svg.frames.terminal, svg.frames.browser])
def test_windows_take_a_corner_radius_that_fits(make: object) -> None:
    square = make(None, radius=0)  # type: ignore[operator]
    assert square[0].get("rx") in (None, 0, 0.0)
    with pytest.raises(ValueError, match="radius"):
        make(None, radius=5000)  # type: ignore[operator]


def test_the_editor_draws_code_with_line_numbers_in_the_code_area() -> None:
    frame = svg.frames.editor("x = 1\ny = 2", tabs=["main.py"])
    block = frame.display
    assert isinstance(block, svg.CodeBlock) and block.line_numbers and block.language == "python"
    assert frame.screen.bbox == svg.BBox(0, WINDOW_TITLE + EDITOR_BAR, EDITOR_MINIMUM[0], EDITOR_MINIMUM[1])
    assert block.min_width == EDITOR_MINIMUM[0]
    assert "main.py" in words(frame) and "Python" in words(frame) and "UTF-8" in words(frame)


def test_the_editor_language_follows_the_first_tab() -> None:
    frame = svg.frames.editor("fn main() {}", tabs=["main.rs", "lib.py"])
    assert isinstance(frame.display, svg.CodeBlock) and frame.display.language == "rust"
    assert svg.frames.editor("x").display.language == "python"  # type: ignore[union-attr]
    assert svg.frames.editor("x", tabs=["a.py"], language="text").display.language == "text"  # type: ignore[union-attr]


def test_the_editor_side_parts_move_the_code_area_right() -> None:
    frame = svg.frames.editor("x = 1", tabs=["app.py"], files=["src/", "  app.py", "README.md"], activity=True)
    assert frame.screen.x == EDITOR_ACTIVITY["width"] + EDITOR_FILES["width"]
    assert {"ui.folder", "ui.file", "ui.search", "ui.settings"} <= icons(frame)
    assert {"frame.sidebar", "frame.selection", "frame.accent"} <= roles(frame)
    selected = [rect for rect in frame.find_all("rect") if "role-frame-selection" in rect.classes]
    assert len(selected) == 1 and selected[0].y == WINDOW_TITLE + EDITOR_FILES["header"] + EDITOR_FILES["row"]


def test_the_editor_status_bar_takes_items_or_goes() -> None:
    custom = svg.frames.editor("x", status=["main", "Ln 1, Col 1"])
    assert {"main", "Ln 1, Col 1"} <= set(words(custom))
    gone = svg.frames.editor("x", status=False)
    assert custom.bbox is not None and gone.bbox is not None
    assert custom.bbox.height - gone.bbox.height == pytest.approx(EDITOR_STATUS["height"])


def test_the_editor_shows_any_drawing_as_it_is() -> None:
    frame = svg.frames.editor(svg.rect(0, 0, 700, 300), tabs=["design.svg"])
    assert frame.screen.width == 700 and frame.screen.height == 300


def test_dark_windows_use_only_the_dark_roles() -> None:
    frame = svg.frames.editor("x = 'a'", tabs=["a.py", "b.py"], files=["a.py"], activity=True, dark=True)
    used = roles(frame)
    assert used and not {name for name in used if name != "frame.camera" and not name.endswith(".dark")}


def test_the_terminal_draws_a_session_with_a_cursor() -> None:
    frame = svg.frames.terminal("$ echo hi\nhi\n$ ", title="shell")
    assert {"code.prompt.dark", "code.output.dark", "code.dark", "frame.chrome.dark"} <= roles(frame)
    assert frame.screen.width == TERMINAL_MINIMUM[0]
    cursors = [rect for rect in frame.find_all("rect") if "role-code-dark" in rect.classes]
    assert len(cursors) == 1
    assert not [rect for rect in svg.frames.terminal("$ ls", cursor=False).find_all("rect")
                if "role-code-dark" in rect.classes]
    light = roles(svg.frames.terminal("$ ls", dark=False))
    assert "code.prompt" in light and "frame.chrome" in light


def test_a_terminal_without_a_prompt_is_all_output() -> None:
    frame = svg.frames.terminal("one\ntwo", prompt="")
    spans = [span for span in frame.find_all("tspan") if "role-code-output-dark" in span.classes]
    assert [span.text_content for span in spans] == ["one", "two"]


def test_the_terminal_font_size_scales_the_session() -> None:
    small = svg.frames.terminal("$ " + "x" * 80)
    large = svg.frames.terminal("$ " + "x" * 80, font_size=20)
    assert large.screen.width > small.screen.width


def test_every_window_role_is_in_every_theme() -> None:
    used: set[str] = set()
    for dark in (False, True):
        used |= roles(svg.frames.editor("@d\ndef f(): return 1  # c", tabs=["a.py", "b.py"], files=["a/", "  a.py"],
                                        activity=True, highlight=1, chrome="windows", dark=dark, title="t"))
        used |= roles(svg.frames.terminal("$ ls\nout\n$ ", dark=dark, title="t"))
        used |= roles(svg.frames.window(None, title="t", dark=dark))
    for name in svg.themes.list():
        assert used <= set(svg.themes.get(name).roles), name


def test_window_frames_reopen_from_a_file() -> None:
    doc = svg.Document(1400, 900)
    doc.add(svg.frames.editor("x = 1", tabs=["a.py"]))
    doc.add(svg.frames.terminal("$ ls")).translate(0, 400)
    doc.add(svg.frames.window(svg.rect(0, 0, 200, 100, fill="teal"), title="W")).translate(700, 0)
    opened = svg.Document.from_string(doc.to_string())
    frames = [node for node in opened.root.iter() if isinstance(node, svg.frames.DeviceFrame)]
    assert len(frames) == 3
    assert isinstance(frames[0].display, svg.CodeBlock) and frames[0].display.code == "x = 1"
