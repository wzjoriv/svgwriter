"""
Numpy broadcasting for shape functions: arrays for numeric arguments give one path with a subpath per item.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Iterable, Mapping
from typing import TYPE_CHECKING, Any

from .._internal._lazy import lazy_numpy

if TYPE_CHECKING:
    import numpy as np

    from ..model.elements.core import Element
    from ..model.elements.shapes import Path
else:
    np = lazy_numpy(globals())

__all__ = ["broadcast", "broadcast_shape", "join_outlines", "numeric_parameters"]


NUMERIC_ANNOTATIONS = frozenset({
    "float", "int", "float | None", "int | None", "NumbersLike", "NumbersLike | None", "LengthLike",
    "LengthLike | None",
})
"""Annotations (as written) of the parameters that broadcast; unannotated parameters broadcast too."""
_KINDS = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY, inspect.Parameter.POSITIONAL_ONLY)


def is_array(value: object) -> bool:
    """Whether *value* is a non-scalar numeric input: a list, tuple, range or an array with at least one axis."""
    if isinstance(value, np.ndarray):
        return value.ndim > 0
    return isinstance(value, (list, tuple, range))


def numeric_parameters(function: Callable[..., Any]) -> frozenset[str]:
    """The names of the parameters of *function* that broadcast (numbers by annotation, or unannotated)."""
    found = set()
    for parameter in inspect.signature(function).parameters.values():
        if parameter.kind not in _KINDS:
            continue
        annotation = parameter.annotation
        text = annotation if isinstance(annotation, str) else getattr(annotation, "__name__", str(annotation))
        if annotation is inspect.Parameter.empty or text in NUMERIC_ANNOTATIONS:
            found.add(parameter.name)
    return frozenset(found)


def broadcast(values: Mapping[str, Any]) -> list[dict[str, Any]] | None:
    """Spread *values* over their broadcast shape.

    Parameters
    ----------
    values : mapping of str to object
        Argument values; lists, tuples and arrays broadcast against each other, everything else is kept.

    Returns
    -------
    list of dict or None
        None when every value is a scalar; otherwise one mapping of scalars per item, in C order.

    Raises
    ------
    ValueError
        If the arrays do not broadcast together.

    Examples
    --------
    >>> from svgwriter._internal._broadcast import broadcast
    >>> broadcast({"x": [0, 10], "y": 5})
    [{'x': 0, 'y': 5}, {'x': 10, 'y': 5}]
    >>> broadcast({"x": 0}) is None
    True
    """
    arrays = {name: np.asarray(value) for name, value in values.items() if is_array(value)}
    if not arrays:
        return None
    try:
        spread = np.broadcast_arrays(*arrays.values())
    except ValueError:
        shapes = ", ".join(f"{name} {array.shape}" for name, array in arrays.items())
        raise ValueError(f"arguments do not broadcast together: {shapes}") from None
    flat = [array.ravel() for array in spread]
    return [{**values, **{name: column[index].item() for name, column in zip(arrays, flat, strict=True)}}
            for index in range(flat[0].size)]


def join_outlines(elements: Iterable[Element]) -> Path:
    """One ``<path>`` holding every element's outline as subpaths; the first element's attributes are kept.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._broadcast import join_outlines
    >>> str(join_outlines([svg.rect(0, 0, 1, 1, fill="red"), svg.rect(2, 0, 1, 1)]))
    '<path d="M0 0 H1 V1 H0 Z M2 0 H3 V1 H2 Z" fill="red"/>'
    """
    from ..model.elements.shapes import Path
    from ..model.pathdata import PathData

    items = list(elements)
    if not items:
        return Path()
    if items[0].get("sodipodi:type") is not None:
        raise ValueError("parametric shapes keep one set of parameters and cannot be broadcast; drop parametric=True")
    result = items[0].to_path()
    result.d = PathData([command for item in items for command in item.outline()])  # type: ignore[attr-defined]
    return result


def broadcast_shape(function: Callable[..., Any]) -> Callable[..., Any]:
    """Let *function* take arrays for its numeric arguments.

    A call with only scalars runs *function* unchanged. When a numeric argument is a list, tuple or array, the
    arguments broadcast (numpy rules) and *function* runs once per item; the result is one ``<path>`` with a
    subpath per item, holding the first item's attributes.

    Parameters
    ----------
    function : callable
        A function returning an element with an outline.

    Returns
    -------
    callable
        The broadcasting function.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._broadcast import broadcast_shape
    >>> disc = broadcast_shape(lambda cx, cy, r: svg.circle(cx, cy, r))
    >>> len(disc([0, 10], 0, 1).d.subpaths())
    2
    """
    signature = inspect.signature(function)
    numeric = numeric_parameters(function)

    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if not any(map(is_array, args)) and not any(is_array(kwargs[name]) for name in numeric & kwargs.keys()):
            return function(*args, **kwargs)
        bound = signature.bind(*args, **kwargs)
        items = broadcast({name: value for name, value in bound.arguments.items() if name in numeric})
        if items is None:
            return function(*args, **kwargs)
        calls = []
        for item in items:
            call = inspect.BoundArguments(signature, bound.arguments.copy())
            call.arguments.update(item)
            calls.append(function(*call.args, **call.kwargs))
        return join_outlines(calls)

    return wrapper
