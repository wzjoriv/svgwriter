"""
One reference-cycle detector for every theme table that references others (palette, dimensions, motion).
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from ...errors import ThemeError
from ._constants import MAX_REFERENCE_DEPTH

__all__ = ["CycleError", "Resolving"]


class CycleError(ThemeError):
    """References that lead back to where they started, or nest too deeply; expressions pass it on unchanged."""


class Resolving:
    """The keys being worked out right now, innermost last: a key met again closes a cycle.

    Examples
    --------
    >>> from vecscript.model.theme._cycles import Resolving
    >>> busy = Resolving()
    >>> with busy.entering("dimensions.a"):
    ...     with busy.entering("dimensions.b"):
    ...         busy.entering("dimensions.a").__enter__()
    Traceback (most recent call last):
    ...
    vecscript.model.theme._cycles.CycleError: reference cycle: dimensions.a -> dimensions.b -> dimensions.a
    """

    __slots__ = ("_stack",)

    def __init__(self) -> None:
        self._stack: list[str] = []

    @contextmanager
    def entering(self, key: str) -> Generator[None, None, None]:
        """Work out *key* inside the block; raise ThemeError on a cycle or a chain deeper than the limit."""
        if key in self._stack:
            cycle = " -> ".join([*self._stack[self._stack.index(key):], key])
            raise CycleError(f"reference cycle: {cycle}")
        if len(self._stack) >= MAX_REFERENCE_DEPTH:
            raise CycleError(f"{key}: references nest deeper than {MAX_REFERENCE_DEPTH} levels")
        self._stack.append(key)
        try:
            yield
        finally:
            self._stack.pop()
