"""
What every clipboard backend provides: the names on offer, reading and writing them, and a change counter.
"""

from __future__ import annotations

__all__ = ["Backend"]


class Backend:
    """One system clipboard, spoken to in its own format names (``"PNG"``, ``"public.png"``, ``"image/png"``).

    Subclasses implement every method; bytes go in and come out already decoded from the system's own
    encodings (UTF-8 text, plain HTML, PNG for bitmaps).
    """

    platform: str = ""
    """``"windows"``, ``"macos"``, ``"linux"`` or ``"browser"``: which names of a clipboard format this backend uses."""

    single: bool = False
    """Whether a copy holds only one format (the Linux clipboard programs offer one type per copy)."""

    def accepts(self, name: str) -> bool:
        """Whether the format *name* can be written here (a browser writes only some types); True by default."""
        return True

    def names(self) -> list[str]:
        """The format names on the clipboard now, in the order the system lists them."""
        raise NotImplementedError

    def read(self, name: str) -> bytes | None:
        """The data of the format *name*, or None when it has none (gone, or a handle that is not memory)."""
        raise NotImplementedError

    def write(self, items: list[tuple[str, bytes]]) -> list[str]:
        """Replace the clipboard with *items* (name, data), richest first; the names actually written."""
        raise NotImplementedError

    def clear(self) -> None:
        """Empty the clipboard."""
        raise NotImplementedError

    def sequence(self) -> int | None:
        """A number that changes whenever the clipboard does, or None when the system has none."""
        return None

    async def read_ahead(self) -> None:
        """Wait for whatever :meth:`names` and :meth:`read` would wait on, so they answer at once afterward.

        A system clipboard answers synchronously, so this does nothing by default; the browser's reads every
        format here, as the page hands them out only asynchronously.
        """
        return None
