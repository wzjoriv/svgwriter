from __future__ import annotations

import asyncio
import sys
import types

import pytest

from svgwriter._internal._platform import (
    available,
    can_wait,
    find_executable,
    in_browser,
    missing,
    open_tree,
    page_clipboard,
    wait,
)
from svgwriter.errors import ClipboardError

from .browser import Browser, browser  # noqa: F401


async def _answer() -> int:
    await asyncio.sleep(0)
    return 42


def test_desktop_waits_with_its_own_loop_but_not_inside_a_running_one() -> None:
    assert not in_browser() and can_wait()
    assert wait(_answer, "answering", "await answer()") == 42

    async def inside() -> None:
        with pytest.raises(RuntimeError, match="running event loop; use await answer"):
            wait(_answer, "answering", "await answer()")

    asyncio.run(inside())


def test_browser_waits_only_with_promise_integration(browser: Browser) -> None:
    made = []

    def make():
        made.append(True)
        return _answer()

    assert in_browser() and not can_wait()
    with pytest.raises(ClipboardError, match="Promise Integration .*use await answer"):
        wait(make, "answering", "await answer()", ClipboardError)
    assert not made
    browser.promise_integration = True
    assert wait(make, "answering", "await answer()") == 42 and made and browser.waited


def test_programs_are_never_found_or_started_in_the_browser(browser: Browser) -> None:
    assert find_executable(sys.executable) is None
    with pytest.raises(OSError, match="cannot run in the browser"):
        open_tree([sys.executable, "-c", "pass"])
    error = missing("graphviz", "Graphviz DOT diagrams")
    assert "which is not available in Pyodide (https://graphviz.org/download/)" in str(error)
    assert "install it with" not in str(error)


def test_the_page_clipboard_is_found_only_where_it_exists(browser: Browser) -> None:
    assert page_clipboard() is None and not available("clipboard")
    browser.js.navigator.clipboard = types.SimpleNamespace(write=None)
    assert page_clipboard() is browser.js.navigator.clipboard and available("clipboard")
    browser.js.navigator.clipboard = browser.ffi.jsnull
    assert page_clipboard() is None


def test_missing_keeps_install_commands_on_desktop() -> None:
    assert "install it with:" in str(missing("fonttools", "building fonts"))
