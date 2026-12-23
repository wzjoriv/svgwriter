"""
The icon registry: drawing functions by dotted name, a unique last part of the name finding one too.
"""

from __future__ import annotations

import builtins
import difflib
from collections.abc import Callable
from typing import Any

from ..._internal._constants import SUGGESTIONS
from ..._internal._registry import Registry
from ._constants import PREVIEW_COLOR, PREVIEW_SIZE, SHAPES_SET

__all__ = ["ICONS", "IconDrawing", "IconRegistry"]

IconDrawing = Callable[..., Any]
"""What an icon is registered as: a function drawing it on the 24-unit grid (see :func:`svgwriter.icon`)."""


def _builtins() -> None:
    # Import to register icons
    from . import (  # noqa: F401
        _arrows,
        _commerce,
        _communication,
        _data,
        _devices,
        _education,
        _files,
        _health,
        _layout,
        _media,
        _nature,
        _people,
        _shapes,
        _social,
        _text,
        _time,
        _travel,
        _ui,
        _weather,
    )


class IconRegistry(Registry[IconDrawing]):
    """Icons by dotted name (``weather.rain``); the last part alone finds one when no other icon ends with it.

    The ``shapes.`` set (the ``svg.paths`` shapes) gives way: a short name another set also has finds that
    set's icon (``"heart"`` is ``ui.heart``; ``"shapes.heart"`` is the shape).

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.registry.icon.resolve("rain"), svg.registry.icon.group
    ('weather.rain', 'svgwriter.icon')
    """

    def resolve(self, name: str) -> str | None:
        """The full name *name* stands for: itself when registered, else the one icon whose last part it is.

        Parameters
        ----------
        name : str
            A full name (``"weather.rain"``) or the last part of one (``"rain"``).

        Returns
        -------
        str or None
            The full name, or None when no icon, or more than one, ends with *name*.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.registry.icon.resolve("search"), svg.registry.icon.resolve("no-such-icon")
        ('ui.search', None)
        """
        names = self.list()
        if name in names:
            return name
        matches = self._endings(name, names)
        return matches[0] if len(matches) == 1 else None

    @staticmethod
    def _endings(name: str, names: builtins.list[str]) -> builtins.list[str]:
        """The names whose last dotted part is *name*, those outside the ``shapes.`` set when there are any."""
        if "." in name:
            return []
        found = [full for full in names if full.rsplit(".", 1)[-1] == name]
        drawn = [full for full in found if not full.startswith(SHAPES_SET + ".")]
        return drawn or found

    def preview(self, name: str) -> Any:
        """A small picture of the icon *name* for the catalog sheet, drawn 48 units wide in slate gray.

        Parameters
        ----------
        name : str
            The icon's full name or the last part of it.

        Returns
        -------
        Icon
            The icon.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.registry.icon.preview("sun").name
        'weather.sun'
        """
        from ._icon import icon

        return icon(name, PREVIEW_SIZE, color=PREVIEW_COLOR)

    def find(self, name: str, *, plugins: bool = True) -> IconDrawing | None:
        """The icon registered as *name*, or as the one full name ending with it; None when there is none."""
        found = super().find(name, plugins=plugins)
        if found is not None:
            return found
        full = self.resolve(name)
        return None if full is None else super().find(full, plugins=False)

    def _unknown(self, name: str) -> str:
        """The message for an unknown or ambiguous *name*."""
        if name in self.renamed and name not in self.user:
            return super()._unknown(name)
        names = self.list()
        matches = self._endings(name, names)
        if len(matches) > 1:
            return f"icon {name!r} is ambiguous; it is one of {', '.join(map(repr, matches))}"
        endings = {full.rsplit(".", 1)[-1]: full for full in names}
        close = difflib.get_close_matches(name, [*names, *endings], n=SUGGESTIONS)
        if not close:
            return super()._unknown(name)
        shown = dict.fromkeys(endings.get(found, found) for found in close)
        return f"unknown icon {name!r}; did you mean {' or '.join(map(repr, shown))}? ({self.adds} adds one)"


ICONS: IconRegistry = IconRegistry("icon", _builtins)
"""Every icon by name (``svg.registry.icon``; browsed as ``svg.icons``)."""
ICONS.renamed.update({f"ui.{name}": f"{moved}.{name}" for moved, names in (
    ("media", ("play", "pause", "stop")), ("communication", ("mail",)), ("devices", ("signal", "wifi", "battery")),
    ("files", ("file", "folder", "code", "terminal", "branch")), ("layout", ("maximize",)), ("time", ("calendar", "clock")),
    ("people", ("user",)), ("travel", ("location",))) for name in names})
