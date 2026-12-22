"""
The page's clipboard in Pyodide, through the asynchronous Clipboard API (``navigator.clipboard``).

Copying starts the write at once, so it runs inside the click or key press the browser requires; when Pyodide can
wait on the page (JavaScript Promise Integration), it also waits, so a refusal raises here. Pasting has to wait
for the page, so it works only where Pyodide can.
"""

from __future__ import annotations

from typing import Any, Final

from ...._internal._errors import ClipboardError
from ...._internal._platform import can_wait, defined, javascript, page_clipboard, wait
from ._base import Backend

__all__ = ["BrowserBackend"]

FFI_MODULE: Final = "pyodide.ffi"
TEXT: Final = "text/plain"
WRITABLE: Final = frozenset({TEXT, "text/html", "image/png"})
"""The types every browser with ``ClipboardItem`` writes; others are asked with ``ClipboardItem.supports``."""
PASTE_INSTEAD: Final = ("navigator.clipboard.read() in JavaScript, and open what it gives with "
                        "svg.Document.from_string or svg.Image")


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
        self.ffi = importlib.import_module(FFI_MODULE)
        self._items: list[Any] | None = None

    def _object(self, value: dict[str, Any]) -> Any:
        return self.ffi.to_js(value, dict_converter=self.scope.Object.fromEntries)

    def _item_class(self) -> Any:
        found = getattr(self.scope, "ClipboardItem", None)
        return found if defined(found) else None

    def accepts(self, name: str) -> bool:
        item = self._item_class()
        if item is None:
            return name == TEXT
        supports = getattr(item, "supports", None)
        return bool(supports(name)) if supports is not None and defined(supports) else name in WRITABLE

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
            text = next(data for name, data in kept if name == TEXT)
            self._settle(self.clipboard.writeText(text.decode("utf-8")), "copying")
            return [TEXT]
        blobs = {name: self.scope.Blob.new(self.ffi.to_js([data]), self._object({"type": name}))
                 for name, data in kept}
        self._settle(self.clipboard.write(self.ffi.to_js([item.new(self._object(blobs))])), "copying")
        self._items = None
        return list(blobs)

    def clear(self) -> None:
        self._settle(self.clipboard.writeText(""), "clearing the clipboard")
        self._items = None

    def _read_items(self) -> list[Any]:
        if self._items is None:
            async def read() -> list[Any]:
                return list(await self.clipboard.read())

            try:
                self._items = wait(read, "pasting in the browser", PASTE_INSTEAD, ClipboardError)
            except ClipboardError:
                raise
            except Exception as error:
                raise ClipboardError(f"the browser refused pasting: {error}") from error
        return self._items

    def names(self) -> list[str]:
        return [str(kind) for item in self._read_items() for kind in item.types]

    def read(self, name: str) -> bytes | None:
        found = next((item for item in self._read_items() if name in [str(kind) for kind in item.types]), None)
        if found is None:
            return None

        async def data() -> bytes:
            blob = await found.getType(name)
            return bytes((await blob.arrayBuffer()).to_bytes())

        return wait(data, "pasting in the browser", PASTE_INSTEAD, ClipboardError)
