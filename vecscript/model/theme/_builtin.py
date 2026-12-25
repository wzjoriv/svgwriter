"""
The built-in themes: default, paper, print, mono, brutalist, dracula, one and sketch, each read from its TOML file
in ``builtin/`` the first time it is asked for.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

from ._constants import BUILTIN_NAMES, DEFAULT_THEME
from .theme import THEMES, Theme

__all__ = ["LazyEntries", "load_builtin", "register_builtins"]


class LazyEntries(dict):  # type: ignore[type-arg]
    """Registry entries made on first lookup: each name maps to a loader until it is asked for."""

    def __init__(self, loaders: dict[str, Callable[[], Any]]) -> None:
        super().__init__(dict.fromkeys(loaders))
        self._loaders = loaders

    def __getitem__(self, name: str) -> Any:
        value = dict.__getitem__(self, name)
        if value is None and name in self._loaders:
            value = self._loaders.pop(name)()
            dict.__setitem__(self, name, value)
        return value

    def get(self, name: str, default: Any = None) -> Any:
        return self[name] if name in self else default

    def values(self) -> Iterator[Any]:  # type: ignore[override]
        return (self[name] for name in self)

    def items(self) -> Iterator[tuple[str, Any]]:  # type: ignore[override]
        return ((name, self[name]) for name in self)


def load_builtin(name: str) -> Theme:
    """Built-in theme *name*, read from its file: ``default`` is the standard set itself, the others extend it."""
    from ._standard import builtin_data
    from ._toml_read import theme_from_data

    data = builtin_data(name)
    if name == DEFAULT_THEME:
        from ._toml_read import side_changes

        dark = side_changes(data["dark"], "dark", None) if "dark" in data else None
        return Theme(DEFAULT_THEME, label=data.get("label"), dark=dark)
    return theme_from_data(data, package=True)._from_file(DEFAULT_THEME, None)


def register_builtins() -> None:
    """Register every built-in theme (the theme registry calls it on first use); each file is read when first used."""
    THEMES.builtins = LazyEntries({name: (lambda name=name: load_builtin(name)) for name in BUILTIN_NAMES})
