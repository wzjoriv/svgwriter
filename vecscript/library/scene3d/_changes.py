"""
Change tracking for 3D objects: every write to a node or a material moves one counter, so a view can tell
cheaply that nothing changed, and which of its objects did when something has.
"""

from __future__ import annotations

import weakref
from typing import Any

from ..._internal._generation import bump

__all__ = ["changed", "count", "state", "version"]

_COUNT: list[int] = [0]
"""The number of writes to 3D objects so far."""
_VERSIONS: weakref.WeakKeyDictionary[Any, int] = weakref.WeakKeyDictionary()
"""The count at each node's and material's latest write (kept beside them, so their fields stay their own)."""


def changed(item: Any) -> None:
    """Note a write to *item* (a node or a material): its version and the counter move, and so does the tree generation.

    Moving the tree generation makes cached boxes measure again, so a view of the changed world is drawn anew
    before it is measured.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._changes import changed, count
    >>> crate = scene3d.box()
    >>> before = count()
    >>> changed(crate)
    >>> count() == before + 1
    True
    """
    _COUNT[0] += 1
    _VERSIONS[item] = _COUNT[0]
    bump()


def count() -> int:
    """The number of writes to 3D objects so far: the same number means nothing in any world changed.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._changes import count
    >>> before = count()
    >>> _ = scene3d.Node().translate(1, 0, 0)
    >>> count() > before
    True
    """
    return _COUNT[0]


def version(item: Any) -> int | None:
    """The count at *item*'s latest write, or None when it was never written to since it was made or copied.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._changes import count, version
    >>> crate = scene3d.box().translate(1, 0, 0)
    >>> version(crate) == count()
    True
    """
    return _VERSIONS.get(item)


def state(*roots: Any) -> tuple[Any, ...]:
    """What *roots* and everything below them are now, as the identity and version of each node and material.

    Two equal states mean the same objects with no write in between: the same nodes in the same order, each
    with the materials and inner nodes it holds.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._changes import state
    >>> world = scene3d.World()
    >>> crate = world.add(scene3d.box())
    >>> before = state(world)
    >>> state(world) == before, state(crate.translate(1, 0, 0).parent) == before
    (True, False)
    """
    from .materials import Material
    from .world import Node

    found: list[Any] = []
    for root in roots:
        for node in root.walk():
            found.append((id(node), _VERSIONS.get(node)))
            for name, value in node.__dict__.items():
                if isinstance(value, Material):
                    found.append((id(value), _VERSIONS.get(value)))
                elif isinstance(value, Node) and name != "parent":
                    found.extend(state(value))
    return tuple(found)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
