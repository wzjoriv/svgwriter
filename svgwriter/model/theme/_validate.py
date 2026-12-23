"""
Checks on resolved role styles: known property names, paints that parse and values that stay inside their declaration.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Iterable

from ..._internal._constants import SUGGESTIONS
from ...errors import ThemeError
from ..attributes.names import PRESENTATION_ATTRIBUTES
from ..color.color import Color
from ._constants import (
    CSS_FILTER_FUNCTIONS,
    EXTRA_ROLE_PROPERTIES,
    MOTION_PROPERTIES,
    PAINT_PROPERTIES,
    RENAMED_ROLES,
    ROLE_ATTRIBUTES,
    UNSAFE_VALUE_RE,
)

__all__ = ["check_property", "check_value", "renamed_role", "role_hint", "suggest"]

ROLE_PROPERTIES = PRESENTATION_ATTRIBUTES | ROLE_ATTRIBUTES | EXTRA_ROLE_PROPERTIES
_FILTER_ITEM_RE = re.compile(r"\s*(?:url\([^()]*\)|([a-z-]+)\([^()]*\))\s*")


def suggest(name: str, choices: Iterable[str]) -> str:
    """``"; did you mean 'x'?"`` for the names in *choices* closest to *name*, or ``""``."""
    close = difflib.get_close_matches(name, list(choices), n=SUGGESTIONS)
    return f"; did you mean {' or '.join(map(repr, close))}?" if close else ""


def renamed_role(name: str) -> str | None:
    """The current name of a former role (``"frame.bezel"`` -> ``"mockup.bezel"``), roles below it too, else None.

    Examples
    --------
    >>> from svgwriter.model.theme._validate import renamed_role
    >>> renamed_role("frame.bezel"), renamed_role("frame.icon.hover"), renamed_role("frame.photo")
    ('mockup.bezel', 'mockup.icon.hover', None)
    """
    head, _, rest = name.partition(".")
    middle, _, tail = rest.partition(".")
    now = RENAMED_ROLES.get(f"{head}.{middle}")
    return None if now is None else f"{now}.{tail}" if tail else now


def role_hint(name: str, roles: Iterable[str]) -> str:
    """``"; it is now 'x'"`` for a former role name, else the closest *roles* (:func:`suggest`)."""
    now = renamed_role(name)
    return f"; it is now {now!r}" if now is not None else suggest(name, roles)


def check_property(where: str, prop: str) -> None:
    """Raise ThemeError unless *prop* is a presentation property a role can set."""
    if prop in MOTION_PROPERTIES:
        raise ThemeError(f"{where}: roles cannot set {prop!r}; animate with element.animate presets, whose "
                         "defaults come from the theme's [motion] table, and style states with roles such as "
                         "'button.hover'")
    if prop not in ROLE_PROPERTIES:
        raise ThemeError(f"{where}: unknown property {prop!r}{suggest(prop, ROLE_PROPERTIES)}")


def _valid_filter(text: str) -> bool:
    if text.strip() == "none":
        return True
    position, found = 0, False
    while position < len(text):
        match = _FILTER_ITEM_RE.match(text, position)
        if match is None or match.end() == position or (match.group(1) and match.group(1) not in CSS_FILTER_FUNCTIONS):
            return False
        position, found = match.end(), True
    return found


def check_value(where: str, prop: str, value: object) -> None:
    """Raise ThemeError if a resolved *value* could break out of its CSS declaration or is not a valid paint."""
    if isinstance(value, Color) or not isinstance(value, str):
        return
    if UNSAFE_VALUE_RE.search(value) or value.count('"') % 2 or value.count("'") % 2:
        raise ThemeError(f"{where}: {value!r} is not a safe CSS value; braces, ';', '<', '>', '@', '\\', "
                         "comments and unbalanced quotes are not allowed")
    if prop == "filter" and not _valid_filter(value):
        raise ThemeError(f"{where}: {value!r} is not a CSS filter list; use a filter function such as "
                         "blur(2px) or url(#id), or name a filter preset with the role's 'effect' key")
    if prop in PAINT_PROPERTIES:
        from ..color import NAMED_COLORS
        from ..color.paint import parse_paint

        try:
            parse_paint(value)
        except ValueError:
            hint = suggest(value.strip().lower(), NAMED_COLORS) or "; use a name, #rrggbb, rgb(...), none or url(#id)"
            raise ThemeError(f"{where}: {value!r} is not a color{hint}") from None
