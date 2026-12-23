"""
Attributes an element class sets through a parameter: given under another spelling, they raise instead of
losing to the parameter.

``FeGaussianBlur(stdDeviation=3)`` would otherwise store ``stdDeviation="3"``, and then the parameter
``std_deviation`` (default 0) would write over it.
"""

from __future__ import annotations

import functools
import inspect
import reprlib
from collections.abc import Mapping
from typing import Any, NamedTuple

from ...attributes.names import py_name, svg_name
from ._constants import KEYWORD_KINDS

__all__ = ["Parameters", "overwritten", "parameters", "python_property", "repeated", "respelled"]


class Parameters(NamedTuple):
    """The attributes an element class's constructors take as parameters, by SVG name.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.core._spelled import parameters
    >>> known = parameters(svg.elements.FeGaussianBlur)
    >>> known.names["stdDeviation"], known.defaulted["stdDeviation"]
    (frozenset({'std_deviation'}), 'std_deviation')
    >>> known.names["fill-opacity"]
    frozenset({'fill_opacity'})
    """

    names: Mapping[str, frozenset[str]]
    """Each SVG name with the parameter names that set it."""
    defaulted: Mapping[str, str]
    """The SVG names whose parameter is required or has a default other than None, which the constructor
    writes whatever ``attributes=`` held."""


@functools.cache
def parameters(cls: type) -> Parameters:
    """The attributes the constructors of *cls* and its bases take as keyword parameters.

    Parameters
    ----------
    cls : type
        An element class.

    Returns
    -------
    Parameters
        The parameter names by SVG name, and those the constructor always writes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.core._spelled import parameters
    >>> sorted(parameters(svg.elements.FeTurbulence).defaulted)[:3]
    ['baseFrequency', 'numOctaves', 'stitchTiles']
    """
    names: dict[str, set[str]] = {}
    defaulted: dict[str, str] = {}
    for base in reversed(cls.__mro__):
        init = base.__dict__.get("__init__")
        if init is None or base is object:
            continue
        try:
            signature = inspect.signature(init)
        except (TypeError, ValueError):
            continue
        for parameter in signature.parameters.values():
            if parameter.kind not in KEYWORD_KINDS or parameter.name == "self":
                continue
            key = svg_name(parameter.name)
            if parameter.default is not None:
                defaulted[key] = parameter.name
            else:
                defaulted.pop(key, None)
            names.setdefault(key, set()).add(parameter.name)
    return Parameters({key: frozenset(found) for key, found in names.items()}, defaulted)


@functools.cache
def python_property(cls: type, key: str) -> str | None:
    """The settable class attribute of *cls* that stands for attribute *key* under its Python name, if any.

    ``el.viewBox = (0, 0, 4, 2)`` goes through the ``view_box`` property that way, so it converts the value
    as ``el.view_box = ...`` and ``view_box=`` do.

    Parameters
    ----------
    cls : type
        An element class.
    key : str
        An SVG attribute name.

    Returns
    -------
    str or None
        The Python name of a property or descriptor with a setter, or None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.core._spelled import python_property
    >>> python_property(svg.Symbol, "viewBox"), python_property(svg.elements.FeGaussianBlur, "stdDeviation")
    ('view_box', None)
    """
    name = py_name(key)
    found = inspect.getattr_static(cls, name, None)
    settable = found.fset is not None if isinstance(found, property) else hasattr(type(found), "__set__")
    return name if found is not None and settable else None


def respelled(owner: type, name: str, value: Any, parameter: str) -> TypeError:
    """The error for a keyword that spells the attribute of *parameter* another way.

    Parameters
    ----------
    owner : type
        The element class called.
    name : str
        The keyword given (``"stdDeviation"``).
    value : object
        Its value.
    parameter : str
        The parameter that sets that attribute (``"std_deviation"``).

    Returns
    -------
    TypeError
        The error to raise.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.core._spelled import respelled
    >>> print(respelled(svg.elements.FeGaussianBlur, "stdDeviation", 3, "std_deviation"))
    FeGaussianBlur() got stdDeviation=3; use std_deviation=3
    """
    shown = reprlib.repr(value)
    return TypeError(f"{owner.__name__}() got {name}={shown}; use {parameter}={shown}")


def overwritten(owner: type, name: str, value: Any, parameter: str) -> TypeError:
    """The error for an ``attributes=`` entry that the default of *parameter* would write over.

    Parameters
    ----------
    owner : type
        The element class called.
    name : str
        The attribute given (``"stdDeviation"``).
    value : object
        Its value.
    parameter : str
        The parameter that sets that attribute (``"std_deviation"``).

    Returns
    -------
    TypeError
        The error to raise.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.core._spelled import overwritten
    >>> print(overwritten(svg.elements.FeGaussianBlur, "stdDeviation", 3, "std_deviation"))
    FeGaussianBlur() got attributes={'stdDeviation': 3}, which the std_deviation parameter writes over; use std_deviation=3
    """
    shown = reprlib.repr(value)
    return TypeError(f"{owner.__name__}() got attributes={{{name!r}: {shown}}}, which the {parameter} parameter "
                     f"writes over; use {parameter}={shown}")


def repeated(owner: type, first: str, second: str) -> TypeError:
    """The error for two keywords that set the same attribute without a parameter (``path_length=``, ``pathLength=``).

    Parameters
    ----------
    owner : type
        The element class called.
    first, second : str
        The two keywords.

    Returns
    -------
    TypeError
        The error to raise.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.core._spelled import repeated
    >>> print(repeated(svg.Rect, "path_length", "pathLength"))
    Rect() got path_length= and pathLength=, which both set pathLength; give one
    """
    return TypeError(f"{owner.__name__}() got {first}= and {second}=, which both set {svg_name(first)}; give one")

