"""
The macOS pasteboard through ``AppKit.NSPasteboard`` (the ``[clipboard]`` extra installs pyobjc).
"""

from __future__ import annotations

from typing import Any

from ...._internal._errors import ClipboardError
from ._base import Backend

__all__ = ["MacBackend"]

EXTRA = "pip install 'pysvgwriter[clipboard]'"


class MacBackend(Backend):
    """The general pasteboard; format names are uniform type identifiers (``"public.png"``)."""

    platform = "macos"

    def __init__(self) -> None:
        try:
            import AppKit  # type: ignore[import-not-found]
        except ImportError as error:
            raise ClipboardError(f"the macOS clipboard needs pyobjc; {EXTRA}") from error
        self.appkit: Any = AppKit
        self.board: Any = AppKit.NSPasteboard.generalPasteboard()

    def sequence(self) -> int:
        return int(self.board.changeCount())

    def names(self) -> list[str]:
        return [str(name) for name in (self.board.types() or ())]

    def read(self, name: str) -> bytes | None:
        data = self.board.dataForType_(name)
        return None if data is None else bytes(data)

    def write(self, items: list[tuple[str, bytes]]) -> list[str]:
        self.board.clearContents()
        self.board.declareTypes_owner_([name for name, _ in items], None)
        written = []
        for name, data in items:
            value = self.appkit.NSData.dataWithBytes_length_(data, len(data))
            if self.board.setData_forType_(value, name):
                written.append(name)
        return written

    def clear(self) -> None:
        self.board.clearContents()
