"""
A clipboard held in memory: the stand-in for tests, doctests and hosts without a system clipboard.
"""

from __future__ import annotations

from ._base import Backend

__all__ = ["MemoryBackend"]


class MemoryBackend(Backend):
    """A clipboard in a dict, speaking the names of *platform* (``"windows"`` by default).

    Examples
    --------
    >>> board = MemoryBackend()
    >>> board.write([("CF_UNICODETEXT", b"hi")])
    ['CF_UNICODETEXT']
    >>> board.names(), board.read("CF_UNICODETEXT"), board.sequence()
    (['CF_UNICODETEXT'], b'hi', 1)
    """

    def __init__(self, platform: str = "windows", *, single: bool = False) -> None:
        self.platform = platform
        self.single = single
        self.data: dict[str, bytes] = {}
        self.count = 0

    def names(self) -> list[str]:
        return list(self.data)

    def read(self, name: str) -> bytes | None:
        return self.data.get(name)

    def write(self, items: list[tuple[str, bytes]]) -> list[str]:
        self.data = dict(items[:1] if self.single else items)
        self.count += 1
        return list(self.data)

    def clear(self) -> None:
        self.data = {}
        self.count += 1

    def sequence(self) -> int:
        return self.count
