"""
The unit plain numbers mean in length arithmetic: ``svg.units.default("mm")``.
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from types import TracebackType
from typing import TYPE_CHECKING

from ._constants import DEFAULT_LENGTH_UNIT

if TYPE_CHECKING:
    from .lengths import Unit

__all__ = ["default", "default_unit"]

_global: list[Unit | None] = [None]
"""The process-wide unit set by a plain ``default(...)`` call; None until the first call."""
_scoped: ContextVar[Unit | None] = ContextVar("svgwriter_default_length_unit", default=None)
"""The unit set by ``with default(...)`` in this thread or task; None outside any ``with`` block."""


def default_unit() -> Unit:
    """The unit plain numbers mean next to a length right now.

    Returns
    -------
    Unit
        The innermost ``with svg.units.default(...)`` unit in this thread or task, else the unit set
        process-wide, else user units.

    Examples
    --------
    >>> from svgwriter.model.units._default import default_unit
    >>> default_unit().value
    ''
    """
    scoped = _scoped.get()
    if scoped is not None:
        return scoped
    chosen = _global[0]
    if chosen is None:
        from .lengths import Unit

        return Unit(DEFAULT_LENGTH_UNIT)
    return chosen


class default:  # noqa: N801 - reads as a function: svg.units.default("mm")
    """Set the unit plain numbers mean in length arithmetic and comparisons.

    Called on its own, it sets the unit process-wide, for every thread. Used as a context manager it
    sets the unit only inside the block, in the current thread or async task, and restores the previous
    unit on exit; blocks nest. It affects ``Length`` arithmetic and ordering only (``mm(10) + 5``,
    ``mm(10) > 5``, ``"5"``). ``==`` keeps reading plain numbers as user units so hashes stay
    consistent; element coordinates and attributes keep reading plain numbers as user
    units.

    Parameters
    ----------
    unit : Unit or str
        Any length unit or spelling: ``"mm"``, ``"in"``, ``"px"``, ``""`` for user units, ...

    Raises
    ------
    ValueError
        If `unit` is not a length unit.

    Notes
    -----
    The result of ``length + number`` keeps the length's unit whichever side the number is on, so
    ``mm(10) + 5`` and ``5 + mm(10)`` are both millimetres; the number is converted from the default
    unit. Relative lengths (``em``, ``ex``, ``%``) only combine with plain numbers when the default unit
    is the same relative unit.

    ``with default(...)`` first sets the process-wide unit when the object is built, then puts it back
    in ``__enter__``; another thread reading the default in that instant can see the new unit.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.mm(10) + 96)               # plain numbers are user units: 96 px is 1 inch
    '35.4mm'
    >>> with svg.units.default("mm"):
    ...     str(svg.mm(10) + 5), str(5 + svg.cm(1)), svg.inch(1) > 25
    ('15mm', '1.5cm', True)
    >>> str(svg.mm(10) + 96)
    '35.4mm'
    """

    __slots__ = ("_previous", "_token", "unit")

    def __init__(self, unit: Unit | str) -> None:
        from .lengths import Length

        self.unit = Length(0, unit).unit
        self._token: Token[Unit | None] | None = None
        self._previous = _global[0]
        _global[0] = self.unit

    def __enter__(self) -> Unit:
        if _global[0] is self.unit:
            _global[0] = self._previous  # a with block is scoped: undo the process-wide set from __init__
        self._token = _scoped.set(self.unit)
        return self.unit

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None,
                 traceback: TracebackType | None) -> None:
        if self._token is not None:
            _scoped.reset(self._token)
            self._token = None
