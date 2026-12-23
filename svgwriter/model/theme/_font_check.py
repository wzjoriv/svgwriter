"""
Checking the font families a theme's roles name against registered and installed fonts, once per family list.
"""

from __future__ import annotations

import difflib
import warnings
from functools import lru_cache
from typing import TYPE_CHECKING

from ..._internal._backend import lazy_backend
from ..._internal._constants import GENERIC_FAMILIES, SUGGESTIONS

if TYPE_CHECKING:
    import skia as sk

    from .theme import Theme
else:
    sk = lazy_backend(globals(), "font discovery")

__all__ = ["check_families"]

_CHECKED: set[str] = set()


@lru_cache(maxsize=1)
def _installed() -> dict[str, str] | None:
    """Installed font families by lower-case name; None in the browser, which has none, and without skia."""
    from ..._internal._platform import in_browser

    if in_browser():
        return None
    try:
        manager = sk.FontMgr.RefDefault()
    except ImportError:
        return None
    return {name.lower(): name for name in (manager.getFamilyName(i) for i in range(manager.countFamilies()))}


def _known(installed: dict[str, str]) -> dict[str, str]:
    from ..._internal._presets import FONTS

    return {**installed, **{name.lower(): name for name in FONTS.list()}}


def _available(family: str, installed: dict[str, str]) -> bool:
    from ..._internal._presets import FONTS

    lowered = family.lower()
    return lowered in GENERIC_FAMILIES or bool(FONTS.faces(family)) or lowered in installed


def family_problem(stack: str) -> str | None:
    """Why the CSS family list *stack* may not show as intended, or None.

    Families are read in order until one is registered, installed or generic. A family before it that looks
    like a typo of a known font is reported with the suggestion; so is a list where nothing is available.
    Without skia the installed fonts are unknown, so nothing is reported.
    """
    installed = _installed()
    if installed is None:
        return None
    families = [name.strip().strip("'\"") for name in stack.split(",") if name.strip()]
    known = _known(installed)
    for family in families:
        if _available(family, installed):
            return None
        close = [known[name] for name in difflib.get_close_matches(family.lower(), list(known), n=SUGGESTIONS)
                 if known[name].lower() not in {item.lower() for item in families}]
        if close:
            return (f"font family {family!r} is not registered or installed; did you mean "
                    f"{' or '.join(map(repr, close))}?")
    if families:
        return (f"none of the font families {', '.join(map(repr, families))} is registered or installed; register "
                "one with svg.registry.font or end the list with a generic family such as sans-serif")
    return None


def check_families(theme: Theme, roles: list[str]) -> None:
    """Warn once per family list for the ``font-family`` values of *roles* that will not show as written."""
    for role in roles:
        stack = theme._styles[role].get("font-family")
        if not isinstance(stack, str) or stack in _CHECKED:
            continue
        _CHECKED.add(stack)
        problem = family_problem(stack)
        if problem is not None:
            warnings.warn(f"theme {theme.name!r}, role {role!r}: {problem}", UserWarning, stacklevel=2)
