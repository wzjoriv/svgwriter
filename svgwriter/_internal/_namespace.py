"""
``__dir__`` for public modules: their own names, without imported typing helpers, ``annotations`` or
third-party and standard-library modules.
"""

from __future__ import annotations
import __future__

import types
from collections.abc import Callable, Iterable
from typing import Any

__all__ = ["public_dir", "stray"]

_HELPER_MODULES = frozenset({"__future__", "abc", "collections.abc", "typing", "typing_extensions"})
_PACKAGE = __name__.partition(".")[0]


def stray(value: Any) -> bool:
    """Whether *value* is an implementation import rather than a public name of the module holding it.

    Examples
    --------
    >>> import typing, math
    >>> from svgwriter._internal._namespace import stray
    >>> stray(typing.Any), stray(math), stray(stray)
    (True, True, False)
    """
    if isinstance(value, __future__._Feature):
        return True
    if isinstance(value, types.ModuleType):
        return value.__name__.partition(".")[0] != _PACKAGE
    return getattr(value, "__module__", None) in _HELPER_MODULES


def public_dir(namespace: dict[str, Any], extra: Iterable[str] = (), hidden: Iterable[str] = ()) -> Callable[[], list[str]]:
    """A module ``__dir__`` listing ``__all__``, *extra* (lazy names) and every other public, non-stray name but *hidden*.

    Use as ``__dir__ = public_dir(globals())`` so ``dir(module)`` and completion show what the module
    offers, not ``annotations``, ``Any`` or ``skia``.
    """
    lazy = tuple(extra)
    unlisted = frozenset(hidden)

    def __dir__() -> list[str]:
        listed = {*namespace.get("__all__", ()), *lazy}
        own = (name for name, value in namespace.items()
               if not name.startswith("_") and name not in listed and name not in unlisted and name != "TYPE_CHECKING" and not stray(value))
        return sorted({*listed, *own})

    return __dir__
