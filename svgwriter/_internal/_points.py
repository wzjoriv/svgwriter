"""
Points given where coordinate pairs are expected: ``svg.circle(center, 5)``, ``path.line_to(point)``.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Sequence
from numbers import Real
from typing import Any, TypeVar

from ._frames import common_space, has_space, mark_space

__all__ = ["centered", "center_call", "ended", "end_call", "flatten_coordinates", "is_point", "line_ends", "split_point",
           "take_position"]

F = TypeVar("F", bound=Callable[..., Any])


def is_point(value: object) -> bool:
    """Whether *value* is a :class:`~svgwriter.Point` or an ``(x, y)`` pair of numbers (tuple, list or array).

    Examples
    --------
    >>> from svgwriter._internal._points import is_point
    >>> is_point((1, 2)), is_point(5), is_point("1 2"), is_point((1, 2, 3))
    (True, False, False, False)
    """
    if isinstance(value, (str, bytes)) or not hasattr(value, "__len__") or not hasattr(value, "__getitem__"):
        return False
    try:
        return len(value) == 2 and all(isinstance(v, Real) or hasattr(v, "dtype") for v in value)  # type: ignore[arg-type]
    except TypeError:
        return False


def flatten_coordinates(values: Sequence[Any], count: int, what: str) -> list[float]:
    """The numbers of *values* with each point written as its x and y; ``None`` values (unset) are skipped.

    Raises
    ------
    TypeError
        If the result is not *count* numbers (``what`` names the call in the message).

    Examples
    --------
    >>> from svgwriter._internal._points import flatten_coordinates
    >>> flatten_coordinates(((1, 2), None, 3, 4), 4, "x")
    [1, 2, 3, 4]
    """
    flat: list[Any] = []
    for value in values:
        if value is None:
            continue
        if is_point(value):
            flat.extend(value)  # type: ignore[call-overload]
        else:
            flat.append(value)
    if len(flat) != count:
        raise TypeError(f"{what} takes {count} coordinates (points count as two); got {len(flat)}")
    return flat  # type: ignore[return-value]


def split_point(first: Any, rest: Sequence[Any], names: int, what: str) -> tuple[Any, Any, list[Any]] | None:
    """The center of a shape given as one point, and the *names* sizes that follow it; None when *first* is no point.

    The sizes come positionally right after the point (``svg.circle(center, 5)``) or, as keywords, in
    their own slots, with the unused ``cy``-like slot left at its default 0. *rest* is the original
    slots after the first, in order, whose unset ones are ``None``.

    Raises
    ------
    TypeError
        If more sizes are given than the shape has.

    Examples
    --------
    >>> from svgwriter._internal._points import split_point
    >>> split_point((1, 2), (3, None), 1, "circle")
    (1, 2, [3])
    >>> split_point(5, (3, None), 1, "circle") is None
    True
    """
    if not is_point(first):
        return None
    given = list(rest)
    while given and given[-1] is None:
        given.pop()
    if len(given) == 1 and given[0] in (0, 0.0) and rest[0] is given[0]:
        given.clear()  # the unused slot at its default, not a size of 0
    if len(given) > names:
        if given[0] is not None and given[0] not in (0, 0.0):
            raise TypeError(f"{what}: a point already gives the center; got an extra coordinate {given[0]!r}")
        given = given[1:]
    return first[0], first[1], given


def line_ends(x1: Any, y1: Any, x2: Any, y2: Any) -> tuple[Any, Any, Any, Any]:
    """The four numbers of a line whose ends may be points: ``(p1, p2)``, ``(p1, x2, y2)`` or ``(x1, y1, p2)``.

    Examples
    --------
    >>> from svgwriter._internal._points import line_ends
    >>> line_ends((1, 2), (3, 4), 0, 0), line_ends(1, 2, (3, 4), 0), line_ends(1, 2, 3, 4)
    ((1, 2, 3, 4), (1, 2, 3, 4), (1, 2, 3, 4))
    """
    flat: list[Any] = []
    for value in (x1, y1, x2, y2):
        if len(flat) >= 4:
            break
        flat.extend(value) if is_point(value) else flat.append(value)
    return (*flat, *([0] * 4))[:4]  # type: ignore[return-value]


def take_position(args: tuple[Any, ...]) -> tuple[tuple[Any, ...], tuple[Any, Any] | None]:
    """Split a trailing position off positional content: a point, or two numbers after the first item.

    Examples
    --------
    >>> from svgwriter._internal._points import take_position
    >>> take_position(("a", (1, 2))), take_position(("a", 1, 2)), take_position(("a", "b"))
    ((('a',), (1, 2)), (('a',), (1, 2)), (('a', 'b'), None))
    """
    if len(args) > 1 and is_point(args[-1]):
        return args[:-1], (args[-1][0], args[-1][1])
    numbers = [isinstance(a, Real) and not isinstance(a, bool) for a in args[-2:]]
    if len(args) > 2 and all(numbers):
        return args[:-2], (args[-2], args[-1])
    return args, None


def center_call(args: tuple[Any, ...], kwargs: dict[str, Any], sizes: Sequence[str]) -> tuple[Any, ...]:
    """The positional arguments of a centred shape call written in full: ``(cx, cy, *rest)``.

    The shape takes the sizes named in *sizes* (all required) after ``cx, cy``. The count decides: a call
    with fewer positional numbers than ``cx, cy`` and the sizes, and no ``cx=``/``cy=``, leaves the center
    out and the shape sits at the origin; a first argument that is a point (a tuple or
    :class:`~svgwriter.Point`, or a list or array when the call is short) stands for ``cx, cy``. A size given
    as a keyword counts as given.

    Examples
    --------
    >>> from svgwriter._internal._points import center_call
    >>> center_call((10,), {}, ("outer",)), center_call((0, 0, 10), {}, ("outer",))
    ((0, 0, 10), (0, 0, 10))
    >>> center_call(((1, 2), 10), {}, ("outer",)), center_call((10,), {"sides": 6}, ("r", "sides"))
    ((1, 2, 10), (0, 0, 10))
    >>> center_call(([0, 5], 0, 10), {}, ("outer",))
    ([0, 5], 0, 10)
    """
    need = 2 + len(sizes)
    short = len(args) + sum(name in kwargs for name in sizes) < need
    if args and is_point(args[0]) and (short or not (isinstance(args[0], (list, range)) or hasattr(args[0], "ndim"))):
        return (args[0][0], args[0][1], *args[1:])
    if short and "cx" not in kwargs and "cy" not in kwargs:
        return (0, 0, *args)
    return args


def _spaced_call(function: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any],
                 expand: Callable[[tuple[Any, ...]], tuple[Any, ...]]) -> Any:
    """Call *function* with *args* expanded; an element made from points read from elements remembers their
    space, so its geometry converts when it is added (see :mod:`svgwriter._internal._frames`)."""
    if not has_space(args):
        return function(*expand(args), **kwargs)
    given, space = common_space(list(args))
    result = function(*expand(tuple(given)), **kwargs)
    mark_space(result, space)
    return result


def centered(sizes: Sequence[str]) -> Callable[[F], F]:
    """Decorate a function whose first two parameters are ``cx, cy``.

    The decorated callable takes the short forms of :func:`center_call`; its signature is unchanged for
    introspection, so write the :func:`typing.overload` signatures of the forms above it.

    Examples
    --------
    >>> from svgwriter._internal._points import centered
    >>> @centered(("r",))
    ... def disc(cx, cy, r):
    ...     return cx, cy, r
    >>> disc(5), disc((1, 2), 5), disc(1, 2, 5)
    ((0, 0, 5), (1, 2, 5), (1, 2, 5))
    """
    def decorate(function: F) -> F:
        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return _spaced_call(function, args, kwargs, lambda given: center_call(given, kwargs, sizes))

        return wrapper  # type: ignore[return-value]

    return decorate


def end_call(args: tuple[Any, ...]) -> tuple[Any, ...]:
    """The positional arguments of a two-ended shape call written in full: ``(x1, y1, x2, y2, *rest)``.

    Either end may be a point (a tuple or :class:`~svgwriter.Point`, or a list or array when fewer than
    four positional arguments are given, so ``([0, 5], 0, 10, 0)`` stays an array).

    Examples
    --------
    >>> from svgwriter._internal._points import end_call
    >>> end_call(((0, 0), (10, 5))), end_call((0, 0, (10, 5), 8)), end_call((0, 0, 10, 5))
    ((0, 0, 10, 5), (0, 0, 10, 5, 8), (0, 0, 10, 5))
    """
    flat: list[Any] = []
    used = 0
    for arg in args:
        if len(flat) >= 4:
            break
        array = isinstance(arg, (list, range)) or hasattr(arg, "ndim")
        flat.extend(arg) if is_point(arg) and (len(args) < 4 or not array) else flat.append(arg)
        used += 1
    return (*flat, *args[used:])


def ended(function: F) -> F:
    """Let a function of ``x1, y1, x2, y2`` take its ends as points; see :func:`end_call`."""

    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return _spaced_call(function, args, kwargs, end_call)

    return wrapper  # type: ignore[return-value]
