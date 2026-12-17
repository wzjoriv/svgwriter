"""
The units plain numbers mean next to lengths and angles: ``svg.units.default("mm", "rad")``.
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from types import TracebackType
from typing import TYPE_CHECKING

from ._constants import ANGLE_SPELLINGS, ANGLE_UNITS, DEFAULT_ANGLE_UNIT, DEFAULT_LENGTH_UNIT

if TYPE_CHECKING:
    from .lengths import Unit

__all__ = ["default", "default_angle_unit", "default_unit"]

_LENGTH, _ANGLE = 0, 1
_global: list[object] = [None, None]
"""Process-wide (length unit, angle unit) set by plain ``default(...)`` calls; None until set."""
_scoped: ContextVar[tuple[object, object]] = ContextVar("svgwriter_default_units", default=(None, None))
"""(length unit, angle unit) set by ``with default(...)`` in this thread or task; None where unset."""


def default_unit() -> Unit:
    """The unit plain numbers mean next to a length right now.

    Returns
    -------
    Unit
        The innermost ``with svg.units.default(...)`` length unit in this thread or task, else the
        one set process-wide, else user units.

    Examples
    --------
    >>> from svgwriter.model.units._default import default_unit
    >>> default_unit().value
    ''
    """
    chosen = _pick(_LENGTH)
    if chosen is None:
        from .lengths import Unit

        return Unit(DEFAULT_LENGTH_UNIT)
    return chosen  # type: ignore[return-value]


def default_angle_unit() -> str:
    """The unit plain numbers mean next to an angle right now.

    Returns
    -------
    str
        ``"deg"``, ``"rad"``, ``"grad"`` or ``"turn"``: the innermost ``with svg.units.default(...)``
        angle unit, else the one set process-wide, else degrees.

    Examples
    --------
    >>> from svgwriter.model.units._default import default_angle_unit
    >>> default_angle_unit()
    'deg'
    """
    chosen = _pick(_ANGLE)
    return DEFAULT_ANGLE_UNIT if chosen is None else str(chosen)


def _pick(slot: int) -> object:
    """The scoped unit for *slot*, else the process-wide one, else None."""
    scoped = _scoped.get()[slot]
    return _global[slot] if scoped is None else scoped


def _kind(unit: object) -> tuple[int, object]:
    """(slot, canonical unit) for a length or angle unit spelling."""
    from .lengths import Length, Unit

    if isinstance(unit, str) and not isinstance(unit, Unit):
        spelling = ANGLE_SPELLINGS.get(unit.strip().lower())
        if spelling is not None and ANGLE_UNITS[spelling][1] == 1.0:
            return _ANGLE, ANGLE_UNITS[spelling][0]
    try:
        return _LENGTH, Length(0, unit).unit  # type: ignore[arg-type]
    except (ValueError, TypeError):
        raise ValueError(f"unknown unit {unit!r}: give a length unit (\"mm\", \"in\", \"\", ...) "
                         "or an angle unit (\"deg\", \"rad\", ...)") from None


class _Default:
    """The result of `default`: already applied process-wide, or scoped when used in ``with``."""

    __slots__ = ("_previous", "_token", "units")

    def __init__(self, units: tuple[object, object]) -> None:
        self.units = units
        self._previous = tuple(_global)
        self._token: Token[tuple[object, object]] | None = None
        for slot, unit in enumerate(units):
            if unit is not None:
                _global[slot] = unit

    def __enter__(self) -> _Default:
        _global[:] = self._previous  # a with block is scoped: undo the process-wide set
        outer = _scoped.get()
        self._token = _scoped.set(tuple(outer[slot] if unit is None else unit  # type: ignore[arg-type]
                                        for slot, unit in enumerate(self.units)))
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None,
                 traceback: TracebackType | None) -> None:
        if self._token is not None:
            _scoped.reset(self._token)
            self._token = None

    def __repr__(self) -> str:
        length, angle = self.units
        named = [repr(str(getattr(unit, "value", unit))) for unit in (length, angle) if unit is not None]
        return f"svg.units.default({', '.join(named)})"


def default(*units: Unit | str) -> _Default:
    """Set the units plain numbers mean next to lengths and angles.

    Each unit sets the default for its kind: a length unit (``"mm"``, ``"in"``, ``""`` for user units,
    ...) for lengths, an angle unit (``"deg"``, ``"rad"``, ``"grad"``, ``"turn"``) for angles. Give
    one of each to set both. Called on its own it applies process-wide, in every thread; used as a
    context manager it applies inside the block only, in the current thread or async task, and the
    previous units come back on exit. Blocks nest.

    Parameters
    ----------
    *units : Unit or str
        One length unit, one angle unit, or one of each.

    Returns
    -------
    _Default
        A context manager; ignore it to keep the units set.

    Raises
    ------
    ValueError
        If a unit is neither a length nor an angle unit, or two units are of the same kind.

    Notes
    -----
    The default covers arithmetic, ordering and equality with plain numbers and unitless text:
    ``mm(10) + 5``, ``5 + mm(10)``, ``mm(10) > 5``, ``mm(5) == 5``, ``deg(10) + "5"``. The result keeps
    the length's or angle's unit whichever side the number is on. Element coordinates and attributes
    keep reading plain numbers as user units, and rotations as degrees. A length and an angle never
    add. Relative lengths (``em``, ``ex``, ``%``) take plain numbers only when the default is that unit.

    Because equality depends on the default, `Length` and `Angle` are unhashable: use ``.to("px")``
    values or ``.degrees`` as dict keys and set members.

    ``with default(...)`` first sets the process-wide units when called, then puts them back in
    ``__enter__``; another thread reading the defaults in that instant can see the new units.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.mm(10) + 96), str(svg.deg(10) + 5)   # user units and degrees by default
    ('35.4mm', '15deg')
    >>> with svg.units.default("mm", "turn"):
    ...     str(5 + svg.cm(1)), svg.mm(5) == 5, str(svg.deg(0) + 0.25)
    ('1.5cm', True, '90deg')
    """
    chosen: list[object] = [None, None]
    for unit in units:
        slot, canonical = _kind(unit)
        if chosen[slot] is not None:
            raise ValueError(f"two {'angle' if slot else 'length'} units given: {chosen[slot]} and {canonical}")
        chosen[slot] = canonical
    if not units:
        raise ValueError("give a length unit, an angle unit, or one of each")
    return _Default((chosen[0], chosen[1]))
