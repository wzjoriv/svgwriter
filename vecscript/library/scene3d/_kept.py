"""
Lengths kept until their unit is known, in the smallest form that settles exactly when a node joins a world:

- a distance setting (a gap, a camera's near limit) keeps the length itself (:class:`LengthField`);
- a transform keeps how much of its translation came from lengths (:func:`moves`);
- geometry keeps the call that made it, and makes itself again in the world's unit (:func:`remade`).

:func:`settle` converts everything a tree of nodes kept, once, when it joins a world.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, Concatenate, Generic, ParamSpec, TypeVar, cast, overload

import numpy as np

from ...model.transform.matrix3d import Matrix3D
from ._changes import changed
from ._constants import DEFAULT_UNIT, PROBE_SCALE, PROBE_UNIT
from ._units import into, reading, reading_unit, tracking, world_length

if TYPE_CHECKING:
    from .world import Node

__all__ = ["LengthField", "length_fields", "move", "moves", "remade", "settle"]

F = TypeVar("F", bound=Callable[..., Any])
S = TypeVar("S")
P = ParamSpec("P")
Read = TypeVar("Read")
Given = TypeVar("Given")


def remade(make: F) -> F:
    """Make *make* (a primitive, a method that returns a new node or a node class's ``__init__``) keep its call
    when it reads lengths whose unit is not known yet, so the node it makes can be made again in a world's unit.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> scene3d.box("1cm")._remake is not None, scene3d.box(2)._remake is None
    (True, True)
    """
    @functools.wraps(make)
    def call(*args: Any, **kwargs: Any) -> Any:
        with tracking() as seen:
            made = make(*args, **kwargs)
        if seen[0]:
            node = args[0] if made is None else made
            again = functools.partial(_construct, make, type(node), args[1:], kwargs) if made is None else \
                functools.partial(make, *args, **kwargs)
            fields = vars(node)
            fields["_remake"] = again
            fields["_made_in"] = reading_unit()
        return made

    return call  # type: ignore[return-value]


def moves(method: Callable[Concatenate[S, P], object]) -> Callable[Concatenate[S, P], S]:
    """Make *method*, which changes its node's transform, return the node, and convert lengths into the unit of
    the node's parent, or keep them when that unit is not known yet.

    A node outside any world moves once reading everything in pixels; when that read a length, it moves again
    reading lengths in a unit twice the pixel, and the two give the part of the translation that came from
    lengths.

    Raises
    ------
    ValueError
        If the move turns the node by an amount that depends on the unit (it aims at a point given partly in
        lengths, partly in plain numbers): the node has to be in its world first.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> moved = scene3d.Node().translate("1in", 2, 0)
    >>> moved.position, moved._t_split.tolist()
    (Point3D(x=96.0, y=2.0, z=0.0), [96.0, 0.0, 0.0])
    """
    @functools.wraps(method)
    def call(self: S, /, *args: P.args, **kwargs: P.kwargs) -> S:
        move(cast("Node", self), functools.partial(method, self, *args, **kwargs))
        return self

    return call


def move(node: Node, step: Callable[[], Any]) -> Any:
    """Run *step*, which changes *node*'s transform, as :func:`moves` runs a move method, and return its result.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._kept import move
    >>> post = scene3d.Node()
    >>> _ = move(post, lambda: post.translate("1in", 0, 0))
    >>> post._t_split.tolist()
    [96.0, 0.0, 0.0]
    """
    if _MOVING.get() is node:
        return step()
    outer = node._outer_space()
    token = _MOVING.set(node)
    try:
        if outer is not None:
            with into(outer):
                return step()
        return _kept_move(node, step)
    finally:
        _MOVING.reset(token)


class LengthField(Generic[Read, Given]):
    """A node's distance setting (a layout's gap, a camera's near limit), a length kept as given until its unit is
    known: the setting reads as a number in the node's unit, or in pixels before the node is in a world.

    ``LengthField[float, LengthLike]`` reads as a float and takes a number or a length; a setting that also
    takes a pair names the pair in both.

    Parameters
    ----------
    what : str
        What the distance is, for error messages.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> world = scene3d.World(unit="mm")
    >>> row = scene3d.Stack3D(gap="1cm")
    >>> round(row.gap, 3)
    37.795
    >>> world.add(row).gap
    10.0
    """

    def __init__(self, what: str) -> None:
        self._what = what
        self._slot = ""

    def __set_name__(self, owner: type, name: str) -> None:
        self._slot = f"_{name}"

    @overload
    def __get__(self, node: None, owner: type | None = None) -> LengthField[Read, Given]: ...
    @overload
    def __get__(self, node: object, owner: type | None = None) -> Read: ...
    def __get__(self, node: Any, owner: type | None = None) -> Any:
        if node is None:
            return self
        value = vars(node)[self._slot]
        if isinstance(value, float) or (isinstance(value, tuple) and all(isinstance(item, float) for item in value)):
            return value
        return _converted(value, self._what)

    def __set__(self, node: Any, value: Given) -> None:
        space = node._space()
        if space is not None:
            with into(space):
                setattr(node, self._slot, _converted(value, self._what))
            return
        read = _converted(value, self._what)
        setattr(node, self._slot, read if _plain(value) else value)

    def settle(self, node: Any, unit: str) -> None:
        """Convert a kept length of *node* into *unit*, the unit of the node's space now known."""
        value = vars(node).get(self._slot)
        if value is not None and not _plain(value):
            with into(unit):
                setattr(node, self._slot, _converted(value, self._what))


def settle(node: Node, outer: str) -> None:
    """Settle *node* and everything below it into the units of their spaces, *node*'s parent being in *outer*.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> crate = scene3d.box("1cm").translate("1cm", 0, 0)
    >>> round(crate.bbox.width, 3)
    37.795
    >>> _ = scene3d.World(unit="mm").add(crate)
    >>> crate.bbox.width, crate.position.x
    (10.0, 10.0)
    """
    own = node._unit or outer
    node._settle(own, outer)
    for child in node.children:
        settle(child, own)


@functools.cache
def length_fields(cls: type) -> tuple[LengthField, ...]:
    """The :class:`LengthField` settings of node class *cls*, inherited ones first.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._kept import length_fields
    >>> len(length_fields(scene3d.OrthographicCamera))
    3
    """
    return tuple(item for klass in reversed(cls.__mro__) for item in vars(klass).values() if isinstance(item, LengthField))



_MOVING: ContextVar[Any] = ContextVar("vecscript_scene3d_moving", default=None)
"""The node whose move is being worked out, so the moves it calls run as part of it."""


def _plain(value: Any) -> bool:
    if isinstance(value, tuple):
        return all(_plain(item) for item in value)
    return isinstance(value, (int, float, np.number)) and not isinstance(value, bool)


def _converted(value: Any, what: str) -> Any:
    if isinstance(value, tuple):
        return tuple(world_length(item, what) for item in value)
    return world_length(value, what)


def _construct(init: Callable[..., None], cls: type[Any], args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
    twin = object.__new__(cls)
    init(twin, *args, **kwargs)
    return twin


def _kept_move(node: Node, step: Callable[[], Any]) -> Any:
    """Run a move of *node* outside any world, keeping the part of its translation that came from lengths."""
    fields = vars(node)
    names = [name for pair in node._KEPT for name in pair] + list(node._MOVED)
    before = {name: fields[name] for name in names if name in fields}
    with tracking() as seen, reading(DEFAULT_UNIT):
        result = step()
    if not seen[0]:
        return result
    first = {name: fields[name] for name in names if name in fields}
    _restore(fields, names, before)
    with reading(PROBE_UNIT):
        step()
    second = {name: fields[name] for name in names if name in fields}
    _restore(fields, names, first)
    for value_field, split_field in node._KEPT:
        if value_field not in first:
            continue
        here, there = first[value_field], second[value_field]
        if isinstance(here, Matrix3D):
            low, high = np.asarray(here), np.asarray(there)
            if not np.allclose(low[:3, :3], high[:3, :3], rtol=1e-9, atol=1e-12):
                _restore(fields, names, before)
                raise ValueError("this move turns the node by an amount that depends on the world's unit (it mixes "
                                 "lengths with units and plain numbers); add the node to its world first, or give "
                                 "every coordinate a unit")
            low, high = low[:3, 3], high[:3, 3]
        else:
            low, high = np.asarray(here, dtype=float), np.asarray(there, dtype=float)
        lengths = (low - high) * (PROBE_SCALE / (PROBE_SCALE - 1.0))
        if np.any(np.abs(lengths) > 1e-9 * np.maximum(np.abs(low), 1.0)):
            fields[split_field] = lengths
    changed(node)
    return result


def _restore(fields: dict[str, Any], names: list[str], values: dict[str, Any]) -> None:
    for name in names:
        if name in values:
            fields[name] = values[name]
        else:
            fields.pop(name, None)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
