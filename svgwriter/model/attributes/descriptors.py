"""
``Attr``: a data descriptor that stores values in ``element.attributes``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Generic, TypeVar, overload

from .names import svg_name

if TYPE_CHECKING:
    from ..elements.core import Element
    from ..units.lengths import Length

__all__ = ["Attr", "LengthAttr"]

T = TypeVar("T")
Unset = TypeVar("Unset")


class Attr(Generic[T, Unset]):
    """Expose one SVG attribute as a Python attribute.

    An attribute with a `default` reads as that value when it is not set, so its type has no None:
    geometry such as ``circle.r`` or ``rect.x`` always reads as a number (SVG's initial value, 0, once
    deleted). Without one, an unset attribute reads as None.

    Parameters
    ----------
    name : str, optional
        SVG attribute name; derived from the Python name when omitted.
    convert : callable, optional
        Applied to raw strings (for instance values read by the parser).
    default : object, optional
        Returned when the attribute is not set: the SVG initial value. When omitted, an unset
        attribute reads as None.

    See Also
    --------
    LengthAttr : Attribute that reads lengths.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Rect.width.key
    'width'
    >>> svg.Rect(width=3, height=1).width
    3.0
    >>> svg.Rect(width=3, height=1).opacity is None
    True
    """

    __slots__ = ("convert", "default", "name", "svg")

    @overload
    def __init__(self: Attr[T, None], name: str | None = None, *,
                 convert: Callable[[Any], T] | None = None) -> None: ...
    @overload
    def __init__(self: Attr[T, T], name: str | None = None, *,
                 convert: Callable[[Any], T] | None = None, default: T) -> None: ...
    def __init__(
        self,
        name: str | None = None,
        *,
        convert: Callable[[Any], T] | None = None,
        default: T | None = None,
    ) -> None:
        self.svg = name
        self.name = name or ""
        self.convert = convert
        self.default = default

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name
        if self.svg is None:
            self.svg = svg_name(name)

    @overload
    def __get__(self, obj: None, owner: type | None = None) -> Attr[T, Unset]: ...
    @overload
    def __get__(self, obj: Element, owner: type | None = None) -> T | Unset: ...
    def __get__(self, obj: Element | None, owner: type | None = None) -> Any:
        if obj is None:
            return self
        raw = obj.get(self.key)
        if raw is None:
            return self.default
        if self.convert is not None and isinstance(raw, str):
            return self.convert(raw)
        return raw

    def __set__(self, obj: Element, value: T | str | None) -> None:
        obj.set(self.key, value)

    def __delete__(self, obj: Element) -> None:
        obj.attributes.pop(self.key, None)

    @property
    def key(self) -> str:
        """The SVG attribute name this descriptor reads and writes.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Rect.stroke_width.key
        'stroke-width'
        """
        assert self.svg is not None
        return self.svg

    def __repr__(self) -> str:
        return f"Attr({self.key!r})"


class LengthAttr(Attr["float | Length", Unset]):
    """A length attribute: reads a ``float`` when unitless, a :class:`~svgwriter.Length` when it has a unit.

    Values that cannot be parsed as a length are returned unchanged.

    Parameters
    ----------
    name : str, optional
        SVG attribute name; derived from the Python name when omitted.
    default : float, optional
        Returned when the attribute is not set, such as 0 for ``cx``; when omitted, an unset length
        reads as None.

    See Also
    --------
    Attr : The general attribute descriptor.

    Notes
    -----
    Declare one with its type, ``cx: LengthAttr[float] = LengthAttr(default=0.0)`` or
    ``rx: LengthAttr[None] = LengthAttr()``: the type in brackets is what an unset attribute reads as, and
    spelling it out keeps it in the generated stubs.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Rect(width=5, height=1).width, svg.io.parse('<rect width="2mm"/>').width
    (5.0, Length(value=2.0, unit=<Unit.MM: 'mm'>))
    >>> svg.io.parse('<circle r="2"/>').cx
    0.0
    """

    __slots__ = ()

    @overload
    def __init__(self: LengthAttr[None], name: str | None = None) -> None: ...
    @overload
    def __init__(self: LengthAttr[float], name: str | None = None, *, default: float) -> None: ...
    def __init__(self, name: str | None = None, *, default: float | None = None) -> None:
        self.svg = name
        self.name = name or ""
        self.convert = None
        self.default = default

    @overload
    def __get__(self, obj: None, owner: type | None = None) -> LengthAttr[Unset]: ...
    @overload
    def __get__(self, obj: Element, owner: type | None = None) -> float | Length | Unset: ...
    def __get__(self, obj: Element | None, owner: type | None = None) -> Any:
        if obj is None:
            return self
        raw = obj.get(self.key)
        if raw is None:
            return self.default
        from ..units.lengths import Length, Unit

        try:
            length = Length.from_string(raw)
        except (TypeError, ValueError):
            return raw
        return length.value if length.unit is Unit.NONE else length

    def __set__(self, obj: Element, value: float | Length | str | None) -> None:
        obj.set(self.key, value)
