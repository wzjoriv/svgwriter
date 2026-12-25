"""
World units: what the plain numbers of a 3D world mean, and how lengths with units read in them.

A node's own numbers (its vertices, a layout's gap, a label's size) are in the node's space; its transform is
in its parent's. A space's unit is the nearest ``unit`` up the tree (a :class:`~svgwriter.scene3d.World` always
has one). A length with a unit (``"2cm"``) converts into that unit. Outside a world the unit is not known yet:
the length is read in pixels, and noted (:func:`noted`) so what is made from it is kept to settle later (see
:mod:`svgwriter.library.scene3d._kept`).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any

import numpy as np

from ..._internal._constants import PX_PER_INCH
from ...model.transform.matrix3d import Matrix3D
from ._constants import DEFAULT_UNIT, PROBE_SCALE, PROBE_UNIT, WORLD_UNITS

if TYPE_CHECKING:
    from ...types import LengthLike

__all__ = ["converted_from_pixels", "inside", "into", "kept", "noted", "page_length", "pixels_in", "positive_lengths", "reading",
           "reading_unit", "scale_between", "tracking", "unit_name", "world_length"]


def unit_name(value: object) -> str:
    """*value* as the name of a world unit (``"mm"``; :class:`~svgwriter.Unit` members work too).

    Raises
    ------
    ValueError
        If it names no world unit.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.library.scene3d._units import unit_name
    >>> unit_name("mm"), unit_name(svg.Unit.CM), unit_name("m")
    ('mm', 'cm', 'm')
    """
    name = str(value)
    if name not in WORLD_UNITS:
        raise ValueError(f"a world unit is one of {', '.join(map(repr, WORLD_UNITS))}, got {value!r}")
    return name


def world_length(value: LengthLike, what: str = "length") -> float:
    """*value* in the unit lengths convert into here: a number as is, a length with a unit converted.

    Inside a world that is the world's unit; outside one it is pixels (CSS user units), and the length counts as
    one to keep (see :func:`noted`).

    Raises
    ------
    ValueError
        If the length is relative (``%``, ``em``, ``ex``): a world has nothing to measure it against.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.library.scene3d._units import into, world_length
    >>> world_length(2), world_length("1in"), round(world_length(svg.mm(10)), 4)
    (2.0, 96.0, 37.7953)
    >>> with into("mm"):
    ...     world_length("2cm")
    20.0
    """
    if isinstance(value, (int, float, np.number)) and not isinstance(value, bool):
        return float(value)
    pixels = page_length(value, what)
    unit, known = _INTO.get()
    if not known:
        noted()
    return pixels if unit == DEFAULT_UNIT else converted_from_pixels(pixels, unit)


def page_length(value: LengthLike, what: str = "length") -> float:
    """*value* in user units of the page: a number as is, an absolute length in CSS pixels.

    Raises
    ------
    ValueError
        If the length is relative (``%``, ``em``, ``ex``).

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import page_length
    >>> page_length(3), page_length("1in")
    (3.0, 96.0)
    """
    if isinstance(value, (int, float, np.number)) and not isinstance(value, bool):
        return float(value)
    from ...model.units.lengths import Length

    try:
        length = Length.from_string(value)
    except (TypeError, ValueError) as error:
        raise type(error)(f"a 3D {what} is a number or a length such as '2cm', got {value!r}") from None
    if not length.absolute:
        raise ValueError(f"a 3D {what} needs an absolute unit (px, mm, cm, in, pt...), got {value!r}")
    return length.to_user_units()


def positive_lengths(*sizes: LengthLike) -> tuple[float, ...]:
    """*sizes* converted (see :func:`world_length`), each checked to be positive.

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import positive_lengths
    >>> positive_lengths(1, "1in")
    (1.0, 96.0)
    """
    values = tuple(world_length(size, "size") for size in sizes)
    for size in values:
        if not size > 0:
            raise ValueError(f"sizes are positive, got {size}")
    return values


@contextmanager
def into(unit: str) -> Iterator[None]:
    """Convert lengths into *unit* while inside, the unit of the space they are for.

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import into, world_length
    >>> with into("cm"):
    ...     world_length("1in")
    2.54
    """
    token = _INTO.set((unit, True))
    try:
        yield
    finally:
        _INTO.reset(token)


@contextmanager
def reading(unit: str) -> Iterator[None]:
    """Read lengths whose unit is not known yet in *unit* while inside (they are still kept as given).

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import reading, world_length
    >>> with reading("in"):
    ...     world_length("96px")
    1.0
    """
    token = _INTO.set((unit, False))
    try:
        yield
    finally:
        _INTO.reset(token)


@contextmanager
def inside(node: Any) -> Iterator[None]:
    """Convert lengths into the space of *node*'s own numbers while inside, when it is in a world.

    Outside any world nothing changes: lengths read in pixels, as for a node not added yet.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d._units import inside, world_length
    >>> desk = scene3d.World(unit="cm")
    >>> plate = desk.add(scene3d.box())
    >>> with inside(plate):
    ...     world_length("5mm")
    0.5
    """
    space = node._space()
    if space is None:
        yield
        return
    with into(space):
        yield


def reading_unit() -> str:
    """The unit lengths convert into, or are read in, now: a world's while settling into it, else pixels.

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import into, reading_unit
    >>> with into("mm"):
    ...     reading_unit()
    'mm'
    """
    return _INTO.get()[0]


def scale_between(inner: str, outer: str) -> float:
    """How much a number in *inner* units grows when read in *outer* units (10 from centimetres to millimetres).

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import scale_between
    >>> scale_between("cm", "mm"), scale_between("in", "px")
    (10.0, 96.0)
    """
    return _per_inch(outer) / WORLD_UNITS[inner]


def pixels_in(unit: str) -> float:
    """How many user units (CSS pixels) one *unit* is.

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import pixels_in
    >>> pixels_in("in"), round(pixels_in("mm"), 4)
    (96.0, 3.7795)
    """
    return PX_PER_INCH / _per_inch(unit)


def noted() -> None:
    """Note that a value read or converted now depends on a unit not known yet, so what is made from it is kept.

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import noted, tracking
    >>> with tracking() as seen:
    ...     noted()
    >>> seen[0]
    True
    """
    seen = _SEEN.get()
    if seen is not None:
        seen[0] = True


@contextmanager
def tracking() -> Iterator[list[bool]]:
    """A flag, ``[False]`` until a value that depends on a unit not known yet is read or converted inside.

    A tracker inside another passes what it saw on to the outer one.

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import tracking, world_length
    >>> with tracking() as seen:
    ...     _ = world_length(2)
    >>> seen[0]
    False
    """
    outer = _SEEN.get()
    mine = [False]
    token = _SEEN.set(mine)
    try:
        yield mine
    finally:
        _SEEN.reset(token)
        if mine[0] and outer is not None:
            outer[0] = True


def kept(value: Any, lengths: np.ndarray) -> Any:
    """A matrix or point moved partly by lengths whose unit is not known yet, as read now: *value* is its pixel
    reading and *lengths* the part of its translation that came from lengths, in pixels.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d._units import kept
    >>> kept((96.0, 1.0, 0.0), np.array([96.0, 0.0, 0.0]))
    (96.0, 1.0, 0.0)
    """
    noted()
    unit = _INTO.get()[0]
    if unit == DEFAULT_UNIT:
        return value
    if isinstance(value, Matrix3D):
        values = list(value.values)
        for row in range(3):
            slot = 4 * row + 3
            values[slot] = (values[slot] - float(lengths[row])) + converted_from_pixels(float(lengths[row]), unit)
        return Matrix3D(tuple(values))
    return tuple((float(v) - float(part)) + converted_from_pixels(float(part), unit) + 0.0
                 for v, part in zip(value, lengths, strict=True))


def converted_from_pixels(pixels: float, unit: str) -> float:
    """*pixels* in *unit*; in a world unit to 12 significant digits, so ``"1cm"`` is 10 millimetres, not 9.999...8.

    Examples
    --------
    >>> from svgwriter.library.scene3d._units import converted_from_pixels
    >>> converted_from_pixels(96 / 2.54, "mm")
    10.0
    """
    if unit == PROBE_UNIT:
        return pixels / PROBE_SCALE
    return float(f"{pixels * WORLD_UNITS[unit] / PX_PER_INCH:.12g}")


_INTO: ContextVar[tuple[str, bool]] = ContextVar("svgwriter_scene3d_into", default=(DEFAULT_UNIT, False))
"""The unit lengths convert into now, and whether it is known (inside a world) or only read (outside one)."""
_SEEN: ContextVar[list[bool] | None] = ContextVar("svgwriter_scene3d_seen", default=None)
"""The flag of the innermost :func:`tracking`, None outside one."""


def _per_inch(unit: str) -> float:
    return PX_PER_INCH / PROBE_SCALE if unit == PROBE_UNIT else WORLD_UNITS[unit]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
