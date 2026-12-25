"""
The browser as Pyodide sees it: the page's JavaScript scope, and waiting on its promises from synchronous code.

Drawing and saving stay synchronous in the browser. A few steps can only finish once the page answers (a video
encoder flushing, the clipboard granting access), and plain synchronous Python cannot wait for that. Pyodide can when
the page runs Python through ``pyodide.runPythonAsync`` with JavaScript Promise Integration (``run_sync``); elsewhere
:func:`wait` says which asynchronous call to use instead.
"""

from __future__ import annotations

import asyncio
import importlib
import sys
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from ._constants import BROWSER_PLATFORM, FFI_MODULE, JS_MODULE

__all__ = ["can_wait", "defined", "in_browser", "javascript", "page_clipboard", "wait"]

T = TypeVar("T")


def in_browser() -> bool:
    """Whether this is Pyodide in a browser, a Web Worker or Node.

    Examples
    --------
    >>> from vecscript._internal._platform import in_browser
    >>> in_browser()
    False
    """
    return sys.platform == BROWSER_PLATFORM


def javascript() -> Any:
    """Pyodide's ``js`` module (the page's global scope), or None outside the browser.

    Examples
    --------
    >>> from vecscript._internal._platform import javascript
    >>> javascript() is None
    True
    """
    return importlib.import_module(JS_MODULE) if in_browser() else None


def defined(value: Any) -> bool:
    """Whether a JavaScript value from Pyodide is neither ``null`` (``jsnull``) nor ``undefined`` (None).

    Examples
    --------
    >>> from vecscript._internal._platform import defined
    >>> defined(None)
    False
    """
    if value is None:
        return False
    if not in_browser():
        return True
    return value is not getattr(importlib.import_module(FFI_MODULE), "jsnull", None)


def page_clipboard() -> Any:
    """The page's ``navigator.clipboard``, or None outside the browser and in a Web Worker, which has none.

    Examples
    --------
    >>> from vecscript._internal._platform import page_clipboard
    >>> page_clipboard() is None
    True
    """
    scope = javascript()
    navigator = getattr(scope, "navigator", None) if scope is not None else None
    found = getattr(navigator, "clipboard", None) if defined(navigator) else None
    return found if defined(found) else None


def _running_loop() -> asyncio.AbstractEventLoop | None:
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def can_wait() -> bool:
    """Whether synchronous code can wait on an awaitable here.

    Outside the browser it can unless an event loop is already running in this thread. In Pyodide it can only
    through ``pyodide.ffi.run_sync``, which needs JavaScript Promise Integration and Python entered through
    ``pyodide.runPythonAsync``.

    Examples
    --------
    >>> from vecscript._internal._platform import can_wait
    >>> can_wait()
    True
    """
    if not in_browser():
        return _running_loop() is None
    check = getattr(importlib.import_module(FFI_MODULE), "can_run_sync", None)
    return bool(check is not None and check())


async def _awaited(awaitable: Awaitable[T]) -> T:
    return await awaitable


def wait(make: Callable[[], Awaitable[T]], action: str, instead: str, error: type[Exception] = RuntimeError) -> T:
    """Wait for the awaitable ``make()`` returns, from synchronous code; *make* is called only when that can work.

    Parameters
    ----------
    make : callable
        Returns the awaitable (a coroutine or a JavaScript promise).
    action : str
        What waits (``"saving clip.webm"``), for the error.
    instead : str
        The asynchronous call to use where waiting is impossible (``"await doc.save_async(path)"``).
    error : type of Exception, optional
        The exception class to raise. Defaults to RuntimeError.

    Returns
    -------
    object
        What the awaitable resolves to.

    Raises
    ------
    Exception
        An instance of *error*, before *make* runs, when synchronous code cannot wait here.

    Examples
    --------
    >>> import asyncio
    >>> from vecscript._internal._platform import wait
    >>> async def answer():
    ...     await asyncio.sleep(0)
    ...     return 42
    >>> wait(answer, "answering", "await answer()")
    42
    """
    if not can_wait():
        if in_browser():
            raise error(f"{action} waits on the browser, which synchronous Python can do only through Pyodide's "
                        f"JavaScript Promise Integration (code run with pyodide.runPythonAsync in a browser that has "
                        f"it); use {instead}")
        raise error(f"{action} cannot wait inside a running event loop; use {instead}")
    if in_browser():
        return importlib.import_module(FFI_MODULE).run_sync(make())  # type: ignore[no-any-return]
    return asyncio.run(_awaited(make()))
