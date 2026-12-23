"""
The warning a layout gives, once, when its children need more room than its fixed size.
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING

from ..._internal._errors import LayoutOverflowWarning
from ..._internal._losses import outside_stacklevel
from ..._internal._tree import cursor_of
from ._constants import OVERFLOW_NEED, OVERFLOW_TOLERANCE, OVERFLOW_WARNED, TIMED_VISIBILITY

if TYPE_CHECKING:
    from ._layout_arrange import LayoutArranging

__all__ = ["check_overflow", "note_need"]


def note_need(layout: LayoutArranging, needed: tuple[float, float], given: tuple[float | None, float | None]) -> None:
    """Keep what an arrangement of *layout* needed and had, for :func:`check_overflow` once it is final.

    Parameters
    ----------
    layout : Layout
        The layout being arranged.
    needed : tuple of float
        The content width and height the children take up.
    given : tuple of float or None
        The content width and height the layout has; None for a side that fits its content.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._overflow import note_need
    >>> row = svg.HStack()
    >>> note_need(row, (10.0, 4.0), (8.0, None))
    >>> row.__dict__["_overflow_need"]
    ((10.0, 4.0), (8.0, None))
    """
    object.__setattr__(layout, OVERFLOW_NEED, (needed, given) if given != (None, None) else None)


def check_overflow(layout: LayoutArranging) -> None:
    """Warn with :class:`~svgwriter.errors.LayoutOverflowWarning` when the last arrangement overflowed.

    The need :func:`note_need` kept is checked after the final arrangement, so passes that try a size
    first stay quiet, and so does a layout in no document yet: its text takes the theme's sizes only once it
    is added, so it warns when it is arranged there. Children that take turns being shown (a baked sweep or
    scene, each with a ``<set>`` of its visibility) share their place, so they do not overflow either.

    Children may reach into the padding (a shadow, a long word); only content past the layout's outer edge
    overflows. A clipped layout hides what overflows on purpose, so it stays quiet.

    Parameters
    ----------
    layout : Layout
        The layout just arranged.

    Examples
    --------
    >>> import warnings
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._overflow import check_overflow, note_need
    >>> column = svg.Document(40, 40).add(svg.VStack())
    >>> note_need(column, (10.0, 30.0), (None, 20.0))
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     check_overflow(column)
    >>> print(caught[0].message)
    VStack overflows its height: the children need 30 but it is 20
    """
    kept = layout.__dict__.get(OVERFLOW_NEED)
    if kept is None or OVERFLOW_WARNED in layout.__dict__ or layout.clipped:
        return
    needed, given = kept
    pad = layout._pad
    for axis in (0, 1):
        room = given[axis]
        if room is None:
            continue
        edges = pad.left + pad.right if axis == 0 else pad.top + pad.bottom
        if needed[axis] <= room + edges + OVERFLOW_TOLERANCE * max(abs(room), 1.0):
            continue
        root = layout.root
        if root.tag != "svg" or cursor_of(root) is None or _takes_turns(layout):
            return
        object.__setattr__(layout, OVERFLOW_WARNED, True)
        side = "width" if axis == 0 else "height"
        name = type(layout).__name__
        label = layout.attributes.get("id")
        warnings.warn(f"{name}{f' {label!r}' if label else ''} overflows its {side}: the children need "
                      f"{needed[axis] + edges:g} but it is {room + edges:g}", LayoutOverflowWarning,
                      stacklevel=outside_stacklevel())
        return


def _takes_turns(layout: LayoutArranging) -> bool:
    """Whether a child of *layout* shows only part of the time, switched by a ``<set>`` of its visibility."""
    return any(not isinstance(item, str) and item.tag == "set" and item.get("attributeName") in TIMED_VISIBILITY
               for child in layout.slots for item in child.children)
