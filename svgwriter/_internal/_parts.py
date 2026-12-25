"""
Named parts of a component: pieces ``draw()`` names, whose edits and hiding survive every redraw.

``draw()`` returns a mapping of part name to element (or a plain list, whose pieces stay unnamed). Each
redraw first records how every named part differs from what was drawn (attributes, styles, transforms), then
draws again and applies those differences to the new parts. The differences are saved with the component's parameters (``parts=``).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from typing import TYPE_CHECKING, Any, cast

from ._constants import ANIMATION_TAGS
from ._generation import attributes_stamp, generation

if TYPE_CHECKING:
    from ..model.elements import Group

    class Assembly(Group):
        """What a function component returning a mapping gives: a group with its named ``parts``."""

        @property
        def parts(self) -> Parts: ...

__all__ = ["BASE", "DRAWN", "EDITED", "EDITS", "OWN_PARTS", "PARTS", "REPAINTED", "SAME", "STYLED", "Parts", "adopt",
           "apply_edits", "assembled", "capture", "edited", "fill", "part_map", "remember", "remember_repaint",
           "saved_edits", "unscoped"]

PARTS = "_component_parts"
"""Instance field: the named parts drawn last, by name."""
EDITS = "_component_part_edits"
"""Instance field: each edited part's changed attributes (a removed one maps to None)."""
BASE = "_component_part_base"
"""Instance field: each named part's attributes as drawn, to tell the edits apart."""
DRAWN = "_component_drawn"
"""Instance field: the generation and fingerprint of the drawn content, taken after each draw (see :func:`remember`)."""
REPAINTED = "_component_repainted"
"""Instance field: the fingerprint of the drawn content repainted under an output's theme, as drawn too (see
:func:`remember_repaint`)."""
EDITED = "edited"
"""The :data:`DRAWN` value of a copy of a component whose drawing had been edited."""
STYLED = "_styled_parts"
"""Instance field: drawn children meant to be restyled in place (a 3D view's edge lines), whose own attributes
are not edits; what they hold still is."""
OWN_PARTS = "_own_parts"
"""Method an element may define to make its parts its own children before they are read or edited (an icon
turning its linked clone into an unlinked one)."""


def _own(element: Any) -> None:
    """Let *element* make its parts its own children first, when it defines :data:`OWN_PARTS`."""
    own = getattr(element, OWN_PARTS, None)
    if callable(own):
        own()


def part_map(element: Any) -> dict[str, Any]:
    """The named parts of *element*: its drawn parts, and a layout's ``box``."""
    _own(element)
    found = {name: part for name, part in element.__dict__.get(PARTS, {}).items() if part.parent is element}
    own = getattr(element, "_layout_parts", None)
    if callable(own):
        for name, part in cast("dict[str, Any]", own()).items():
            found.setdefault(name, part)
    return found


def capture(element: Any) -> None:
    """Record how each named part differs from how it was drawn."""
    edits: dict[str, Any] = element.__dict__.setdefault(EDITS, {})
    base: dict[str, dict[str, Any]] = element.__dict__.get(BASE, {})
    for name, part in element.__dict__.get(PARTS, {}).items():
        if name not in base:
            continue
        drawn = base[name]
        now = part.attributes
        diff: dict[str, Any] = {key: value for key, value in now.items() if drawn.get(key, _MISSING) != value}
        diff.update({key: None for key in drawn if key not in now})
        if diff:
            edits[name] = diff
        else:
            edits.pop(name, None)


_MISSING = object()


def fill(element: Any, drawn: Any) -> None:
    """Add what ``draw()`` returned to *element*, naming the parts of a mapping and applying their edits."""
    from ..model.elements.core import Element

    named: dict[str, Any] = {}
    if isinstance(drawn, Mapping):
        named = dict(drawn)
        pieces: Iterable[Any] = named.values()
    elif isinstance(drawn, Element) or not isinstance(drawn, Iterable):
        pieces = [drawn]
    else:
        pieces = drawn
    for piece in pieces:
        element.add(piece)
    adopt(element, named)


def adopt(element: Any, named: Mapping[str, Any]) -> None:
    """Make *named* (children already in *element*) its named parts, as drawn, and apply its edits to them."""
    edits: dict[str, Any] = element.__dict__.setdefault(EDITS, {})
    element.__dict__[PARTS] = dict(named)
    element.__dict__[BASE] = {name: dict(part.attributes) for name, part in named.items()}
    for name, change in edits.items():
        part = named.get(name)
        if part is None:
            continue
        for key, value in change.items():
            if value is None:
                part.attributes.pop(key, None)
            else:
                part.set(key, value)


def _fingerprint(element: Any) -> list[Any]:
    """Each drawn node of *element* with its attribute stamp, and its text, in a fixed order.

    A named part stands for itself only (its own edits are kept as part edits), as does a part listed in
    :data:`STYLED`; a layout's children keep their attributes but the transform the layout places them with,
    and its box is left out, as are animations (parameter animations add them to drawn parts and keep them
    across redraws).
    """
    named = {id(part) for part in element.__dict__.get(PARTS, {}).values()}
    named.update(id(part) for part in element.__dict__.get(STYLED, ()))
    found: list[Any] = []
    pending = [element]
    while pending:
        node = pending.pop()
        frame = getattr(node, "_is_frame", None)
        for child in node.children:
            if isinstance(child, str):
                found.append(child)
                continue
            if child.tag in ANIMATION_TAGS or frame is not None and frame(child):
                continue
            found.append(child)
            if id(child) in named:
                found.append(None)
            elif frame is not None:
                found.append({key: value for key, value in child.attributes.items() if key != "transform"})
            else:
                found.append(attributes_stamp(child.attributes))
            pending.append(child)
    return found


def _same(before: Any, now: Any) -> bool:
    if before is now:
        return True
    if isinstance(before, str) or isinstance(before, dict) and isinstance(now, dict) and before.keys() == now.keys():
        try:
            return bool(before == now)
        except (TypeError, ValueError):  # values such as arrays that don't compare as one truth value
            return False
    return False


def remember(element: Any) -> None:
    """Take the fingerprint of *element*'s drawn content, so :func:`edited` can tell it was changed since."""
    element.__dict__[DRAWN] = (generation(), _fingerprint(element))
    element.__dict__.pop(REPAINTED, None)


def remember_repaint(element: Any) -> None:
    """Take the fingerprint of *element*'s drawing repainted in place under an output's theme, which the output
    undoes afterwards: while it lasts, :func:`edited` takes it as drawn, not as an edit."""
    element.__dict__[REPAINTED] = _fingerprint(element)


def edited(element: Any) -> bool:
    """Whether *element*'s drawn content changed since its last draw (named parts' own attributes aside)."""
    taken = element.__dict__.get(DRAWN)
    if taken is None:
        return False
    if isinstance(taken, str):
        return True
    marker, before = taken
    if marker is generation():
        return False
    now = _fingerprint(element)
    return _differs(before, now) and _differs(element.__dict__.get(REPAINTED), now)


def _differs(before: list[Any] | None, now: list[Any]) -> bool:
    if before is None:
        return True
    return len(now) != len(before) or not all(_same(old, new) for old, new in zip(before, now, strict=True))

def apply_edits(element: Any, edits: Mapping[str, Mapping[str, Any]]) -> None:
    """Apply saved part edits to *element*'s named parts, keeping them as its edits."""
    _own(element)
    element.__dict__[EDITS] = {name: dict(change) for name, change in edits.items()}
    named = element.__dict__.get(PARTS, {})
    for name, change in edits.items():
        part = named.get(name)
        if part is None:
            continue
        for key, value in change.items():
            if value is None:
                part.attributes.pop(key, None)
            else:
                part.set(key, value)


def assembled(drawn: Mapping[str, Any]) -> Any:
    """A group holding the named parts a function component returned, with ``parts`` to edit them."""
    holder = _assembly()()
    fill(holder, drawn)
    return holder


def _assembly() -> type:
    global _ASSEMBLY
    if _ASSEMBLY is None:
        from ..model.elements import Group

        class Assembly(Group):
            """A function component's group of named parts."""

            parts = property(lambda self: Parts(self), doc="The named parts the function returned.")

        _ASSEMBLY = Assembly
    return _ASSEMBLY


_ASSEMBLY: type | None = None


def unscoped(key: str, value: Any, drawn: Mapping[str, Any]) -> Any:
    """*value* of attribute *key* without the theme scope classes writing adds (``theme-dark``), or :data:`SAME`
    when only those classes made it differ from the *drawn* attributes."""
    from ._constants import SCOPE_CLASS_PREFIX

    if key != "class" or not isinstance(value, str) or SCOPE_CLASS_PREFIX not in value:
        return value
    kept = " ".join(name for name in value.split() if not name.startswith(SCOPE_CLASS_PREFIX))
    return SAME if kept == str(drawn.get("class") or "") else kept or None


SAME: Any = object()
"""What :func:`unscoped` returns for a value that is the drawn one once the scope classes are left out."""


def saved_edits(element: Any) -> dict[str, Any]:
    """The part edits as data (attribute values written as SVG text), for saving.

    Theme scope classes a document adds to role elements while it is written are not edits.
    """
    capture(element)
    base: dict[str, dict[str, Any]] = element.__dict__.get(BASE, {})
    out: dict[str, Any] = {}
    for name, change in element.__dict__.get(EDITS, {}).items():
        kept = {key: unscoped(key, value, base.get(name, {})) for key, value in change.items()}
        kept = {key: value if value is None or isinstance(value, (str, int, float)) else str(value)
                for key, value in kept.items() if value is not SAME}
        if kept:
            out[name] = kept
    return out


class Parts:
    """The named parts of a component (``chart.parts.legend``): edits to them last across redraws.

    Read a part as an attribute; edit it like any element (``chart.parts.y_axis.opacity = 0.5``,
    ``chart.parts.legend.scale(2)``) and the change is re-applied after every redraw and saved with the
    component; :meth:`reset` brings parts back as drawn. To leave a part out, use the component's own
    parameters where it has them. Editing a child by position (``chart[0]``) does not survive a redraw.

    Parameters
    ----------
    owner : Element
        The component.

    Examples
    --------
    >>> import svgwriter as svg
    >>> chart = svg.charts.Bar([3, 1, 2])
    >>> chart.parts.y_axis.opacity = 0.4
    >>> chart.data = [1, 2, 3]
    >>> chart.parts.y_axis.opacity
    0.4
    """

    __slots__ = ("_owner",)

    def __init__(self, owner: Any) -> None:
        object.__setattr__(self, "_owner", owner)

    def __getattr__(self, name: str) -> Any:
        settle = getattr(self._owner, "settle", None)
        if callable(settle):
            settle()
        found = part_map(self._owner).get(name)
        if found is None:
            names = ", ".join(self) or "none"
            raise AttributeError(f"{type(self._owner).__name__} has no part {name!r} (parts: {names})")
        return found

    def __getitem__(self, name: str) -> Any:
        """``parts["x_axis"]``, the same as ``parts.x_axis``."""
        return self.__getattr__(name)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("parts are drawn by the component; edit one instead (parts.name.fill = ...)")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("parts can't be deleted; leave a part out through the component's parameters")

    def __iter__(self) -> Iterator[str]:
        return iter(part_map(self._owner))

    def __contains__(self, name: object) -> bool:
        return name in part_map(self._owner)

    def __dir__(self) -> list[str]:
        return sorted(part_map(self._owner))

    def __repr__(self) -> str:
        return f"<parts of {type(self._owner).__name__}: {', '.join(self)}>"

    def reset(self, name: str | None = None) -> None:
        """Undo the edits of one part, or of all, and draw again.

        Parameters
        ----------
        name : str, optional
            The part. Defaults to None, every part.

        Examples
        --------
        >>> import svgwriter as svg
        >>> chart = svg.charts.Bar([3, 1, 2])
        >>> chart.parts.x_axis.opacity = 0.2
        >>> chart.parts.reset()
        >>> chart.parts.x_axis.opacity is None
        True
        """
        owner = self._owner
        edits = owner.__dict__.setdefault(EDITS, {})
        owner.__dict__[BASE] = {}
        if name is None:
            edits.clear()
        else:
            edits.pop(name, None)
        owner.redraw()
