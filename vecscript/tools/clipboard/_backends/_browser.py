"""
The page's clipboard in Pyodide, through the asynchronous Clipboard API (``navigator.clipboard``).

Copying starts the write at once, so it runs inside the click or key press the browser requires; when Pyodide can
wait on the page (JavaScript Promise Integration), it also waits, so a refusal raises here. Pasting has to wait
for the page: :func:`~vecscript.tools.clipboard.paste_async` awaits it anywhere, and ``paste()`` works only where
Pyodide can wait. Either way the whole clipboard is read at once, since the page hands its formats out only
asynchronously.
"""

from __future__ import annotations

from typing import Any

from ...._internal._errors import ClipboardError
from ...._internal._platform import can_wait, defined, javascript, page_clipboard, wait
from .._constants import BROWSER_FFI_MODULE, BROWSER_TEXT, BROWSER_WRITABLE, PASTE_INSTEAD
from ._base import Backend

__all__ = ["BrowserBackend"]


class BrowserBackend(Backend):
    """``navigator.clipboard`` of the page Pyodide runs in; format names are MIME types.

    Parameters
    ----------
    clipboard : JsProxy, optional
        The page's ``navigator.clipboard``. Defaults to None, which finds it.
    scope : JsProxy, optional
        The page's global scope (Pyodide's ``js`` module). Defaults to None, which finds it.

    Raises
    ------
    ClipboardError
        When the page has no clipboard: a Web Worker or Node, or a page not served over HTTPS.
    """

    platform = "browser"

    def __init__(self, clipboard: Any = None, scope: Any = None) -> None:
        import importlib

        self.clipboard = clipboard if clipboard is not None else page_clipboard()
        if self.clipboard is None:
            raise ClipboardError("no clipboard here: this page has no navigator.clipboard (a Web Worker or Node "
                                 "has none, and a page needs HTTPS or localhost)")
        self.scope = scope if scope is not None else javascript()
        self.ffi = importlib.import_module(BROWSER_FFI_MODULE)
        self._data: dict[str, bytes] | None = None

    def _object(self, value: dict[str, Any]) -> Any:
        return self.ffi.to_js(value, dict_converter=self.scope.Object.fromEntries)

    def _item_class(self) -> Any:
        found = getattr(self.scope, "ClipboardItem", None)
        return found if defined(found) else None

    def accepts(self, name: str) -> bool:
        item = self._item_class()
        if item is None:
            return name == BROWSER_TEXT
        supports = getattr(item, "supports", None)
        return bool(supports(name)) if supports is not None and defined(supports) else name in BROWSER_WRITABLE

    def _settle(self, promise: Any, action: str) -> None:
        """Wait for *promise* where Pyodide can, raising ClipboardError when the page refuses."""
        if not can_wait():
            return
        try:
            wait(lambda: promise, action, "a click handler that copies", ClipboardError)
        except ClipboardError:
            raise
        except Exception as error:
            raise ClipboardError(f"the browser refused {action}: {error}") from error

    def write(self, items: list[tuple[str, bytes]]) -> list[str]:
        kept = [(name, data) for name, data in items if self.accepts(name)]
        if not kept:
            return []
        item = self._item_class()
        if item is None:
            text = next(data for name, data in kept if name == BROWSER_TEXT)
            self._settle(self.clipboard.writeText(text.decode("utf-8")), "copying")
            return [BROWSER_TEXT]
        blobs = {name: self.scope.Blob.new(self.ffi.to_js([data]), self._object({"type": name}))
                 for name, data in kept}
        self._settle(self.clipboard.write(self.ffi.to_js([item.new(self._object(blobs))])), "copying")
        self._data = None
        return list(blobs)

    def clear(self) -> None:
        self._settle(self.clipboard.writeText(""), "clearing the clipboard")
        self._data = None

    async def read_ahead(self) -> None:
        try:
            data: dict[str, bytes] = {}
            for item in await self.clipboard.read():
                for kind in item.types:
                    name = str(kind)
                    if name not in data:
                        blob = await item.getType(name)
                        data[name] = bytes((await blob.arrayBuffer()).to_bytes())
        except Exception as error:
            raise ClipboardError(f"the browser refused pasting: {error}") from error
        self._data = data

    def _pasted(self) -> dict[str, bytes]:
        if self._data is None:
            wait(self.read_ahead, "pasting in the browser", PASTE_INSTEAD, ClipboardError)
        assert self._data is not None
        return self._data

    def names(self) -> list[str]:
        return list(self._pasted())

    def read(self, name: str) -> bytes | None:
        return self._pasted().get(name)
