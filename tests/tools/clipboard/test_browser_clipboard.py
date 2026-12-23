from __future__ import annotations

import types
from typing import Any

import pytest

import svgwriter as svg
from svgwriter.errors import ClipboardError
from svgwriter.tools.clipboard._backends import current
from svgwriter.tools.clipboard._backends._browser import BrowserBackend


class Promise:
    """A settled JavaScript promise: awaiting it gives *value* or raises *error*."""

    def __init__(self, value: Any = None, error: Exception | None = None) -> None:
        self.value, self.error = value, error

    def __await__(self) -> Any:
        if self.error is not None:
            raise self.error
        return self.value
        yield


class Blob:
    def __init__(self, parts: list[bytes], options: dict[str, str]) -> None:
        self.data, self.type = b"".join(parts), options["type"]

    @classmethod
    def new(cls, parts: list[bytes], options: dict[str, str]) -> Blob:
        return cls(parts, options)

    def arrayBuffer(self) -> Promise:  # noqa: N802 - the JavaScript name
        return Promise(types.SimpleNamespace(to_bytes=lambda: self.data))


class ClipboardItem:
    supported = ("text/plain", "text/html", "image/png", "image/svg+xml")

    def __init__(self, blobs: dict[str, Blob]) -> None:
        self.blobs = blobs
        self.types = list(blobs)

    @classmethod
    def new(cls, blobs: dict[str, Blob]) -> ClipboardItem:
        return cls(blobs)

    @classmethod
    def supports(cls, kind: str) -> bool:
        return kind in cls.supported

    def getType(self, kind: str) -> Promise:  # noqa: N802 - the JavaScript name
        return Promise(self.blobs[kind])


class Clipboard:
    def __init__(self) -> None:
        self.items: list[ClipboardItem] = []
        self.refuse: Exception | None = None

    def write(self, items: list[ClipboardItem]) -> Promise:
        if self.refuse is None:
            self.items = list(items)
        return Promise(error=self.refuse)

    def writeText(self, text: str) -> Promise:  # noqa: N802 - the JavaScript name
        if self.refuse is None:
            self.items = [ClipboardItem({"text/plain": Blob([text.encode()], {"type": "text/plain"})})] if text else []
        return Promise(error=self.refuse)

    def read(self) -> Promise:
        return Promise(list(self.items), self.refuse)


@pytest.fixture
def page(pyodide: Any) -> Clipboard:
    """The fake page's clipboard, with ``ClipboardItem`` and ``Blob``."""
    board = Clipboard()
    pyodide.js.navigator.clipboard = board
    pyodide.js.ClipboardItem = ClipboardItem
    pyodide.js.Blob = Blob
    return board


def _drawing() -> svg.Document:
    doc = svg.Document(20, 10)
    doc.rect(0, 0, 20, 10, fill="teal")
    return doc


def test_the_browser_backend_is_the_pages_clipboard(page: Clipboard) -> None:
    backend = current()
    assert isinstance(backend, BrowserBackend) and backend.platform == "browser"


def test_a_worker_has_no_clipboard(pyodide: Any) -> None:
    with pytest.raises(ClipboardError, match="no navigator.clipboard"):
        current()


def test_copy_writes_every_type_the_page_supports_in_one_item(page: Clipboard) -> None:
    written = svg.clipboard.copy(_drawing())
    assert written == ["image/svg+xml", "image/png", "text/html", "text/plain"]
    assert len(page.items) == 1 and page.items[0].types == written
    assert page.items[0].blobs["image/png"].data[:4] == b"\x89PNG"


def test_unsupported_types_are_left_out_or_refused_when_named(page: Clipboard, monkeypatch) -> None:
    monkeypatch.setattr(ClipboardItem, "supported", ("text/plain", "image/png"))
    assert svg.clipboard.copy(_drawing()) == ["image/png", "text/plain"]
    with pytest.raises(ClipboardError, match="image/svg\\+xml can't be written on browser"):
        svg.clipboard.copy(_drawing(), formats=["image/svg+xml"])
    monkeypatch.delattr(ClipboardItem, "supports")
    assert svg.clipboard.copy(_drawing()) == ["image/png", "text/html", "text/plain"]


def test_without_clipboard_item_only_text_goes_on(page: Clipboard, pyodide: Any) -> None:
    del pyodide.js.ClipboardItem
    assert svg.clipboard.copy("hello") == ["text/plain"]
    assert page.items[0].blobs["text/plain"].data == b"hello"


def test_a_refusal_is_raised_only_where_pyodide_can_wait(page: Clipboard, pyodide: Any) -> None:
    page.refuse = RuntimeError("NotAllowedError: no user gesture")
    assert svg.clipboard.copy("hello") == ["text/plain"]
    pyodide.promise_integration = True
    with pytest.raises(ClipboardError, match="refused copying: NotAllowedError"):
        svg.clipboard.copy("hello")


def test_paste_waits_on_the_page(page: Clipboard, pyodide: Any) -> None:
    svg.clipboard.copy(_drawing(), formats=["image/svg+xml", "text/plain"])
    with pytest.raises(ClipboardError, match="pasting in the browser waits on the browser.*navigator.clipboard.read"):
        svg.clipboard.paste()
    pyodide.promise_integration = True
    clip = svg.clipboard.paste()
    assert clip["text/plain"].startswith(b"<?xml") and clip.to(svg.Document).root.width == 20


def test_clear(page: Clipboard, pyodide: Any) -> None:
    svg.clipboard.copy("hello")
    svg.clipboard.clear()
    pyodide.promise_integration = True
    assert len(svg.clipboard.paste()) == 0


def test_browser_names_are_mime_types() -> None:
    png = svg.clipboard.known.get("image/png")
    assert png.names("browser") == ("image/png",) and png.offered_on("browser")
    assert not svg.clipboard.known.get("application/pdf").offered_on("browser")
    assert not svg.clipboard.known.get("application/x-office-drawing").offered_on("browser")
