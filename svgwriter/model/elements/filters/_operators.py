"""
Filter arithmetic: ``+`` layers filters, ``|`` blends them, ``>>`` keeps result names apart.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, NoReturn

from ._constants import (
    ALPHA_ONLY,
    DEFAULT_BLEND_MODE,
    DEFAULT_REGION,
    ELEMENT_HINT,
    OPERATOR_HINT,
    SOURCE_ALPHA,
    SOURCE_GRAPHIC,
    SUBREGION,
)

if TYPE_CHECKING:
    from ...._internal._typing import BlendModeName
    from ..core import Element
    from ._compositing import BlendMode
    from ._filter import Filter
    from .base import FilterPrimitive

__all__ = ["FilterOperators", "as_blend_mode", "blend", "chain", "layer"]

_INPUTS = ("in", "in2")


def as_blend_mode(mode: BlendMode | BlendModeName | str) -> BlendMode:
    """The :class:`BlendMode` named by *mode*, written with ``-`` or ``_``.

    Parameters
    ----------
    mode : BlendMode or str
        A mode such as ``"multiply"``, ``"color-dodge"`` or ``"color_dodge"``.

    Returns
    -------
    BlendMode
        The mode.

    Raises
    ------
    ValueError
        If `mode` names no blend mode.

    Examples
    --------
    >>> from svgwriter.model.elements.filters._operators import as_blend_mode
    >>> as_blend_mode("soft_light").value
    'soft-light'
    """
    from ._compositing import BlendMode

    if isinstance(mode, BlendMode):
        return mode
    name = str(mode).strip().lower().replace("_", "-")
    try:
        return BlendMode(name)
    except ValueError:
        choices = ", ".join(repr(m.value) for m in BlendMode)
        raise ValueError(f"unknown blend mode {mode!r}; choose one of {choices}") from None


def _upstream(primitive: FilterPrimitive) -> list[FilterPrimitive]:
    order: list[FilterPrimitive] = []

    def visit(node: FilterPrimitive) -> None:
        if any(node is seen for seen in order):
            return
        for item in node.iter():
            for source in getattr(item, "_sources", {}).values():
                visit(source)
        order.append(node)

    visit(primitive)
    return order


def _operand(value: object, symbol: str) -> tuple[list[FilterPrimitive], dict[str, Any]]:
    from ._filter import Filter
    from .base import FilterPrimitive, SingleInput

    if isinstance(value, Filter):
        nodes, attributes = value.primitives, {k: v for k, v in value.attributes.items() if k != "id"}
    elif isinstance(value, FilterPrimitive):
        nodes, attributes = _upstream(value), {}
    else:
        raise TypeError(f"unsupported operand for {symbol}: filter and {type(value).__name__}; {_hint(value)}")
    copies = [node.clone() for node in nodes]
    if copies and isinstance(copies[0], SingleInput) and copies[0].get("in") is None:
        copies[0].set("in", SOURCE_GRAPHIC)
    return copies, attributes


def _hint(value: object) -> str:
    from ..core import Element

    items = value if isinstance(value, (list, tuple)) else (value,)
    return ELEMENT_HINT if any(isinstance(item, Element) for item in items) else OPERATOR_HINT


def _fresh(name: str, used: set[str]) -> str:
    number = 2
    while f"{name}-{number}" in used:
        number += 1
    return f"{name}-{number}"


def _separate(groups: list[list[FilterPrimitive]]) -> None:
    from .base import FilterPrimitive

    ids: set[str] = set()
    results: set[str] = set()
    for group in groups:
        renamed: dict[str, str] = {}
        nodes = [node for primitive in group for node in primitive.iter()]
        for node in nodes:
            identifier, result = node.get("id"), node.get("result") if isinstance(node, FilterPrimitive) else None
            if identifier is not None and str(identifier) in ids:
                node.set("id", _fresh(str(identifier), ids))
                if result is not None and str(result) == f"{identifier}-out":
                    renamed[str(result)] = f"{node.get('id')}-out"
                    node.set("result", renamed[str(result)])
            if identifier is not None:
                ids.add(str(node.get("id")))
            if result is not None and str(node.get("result")) in results:
                renamed[str(result)] = _fresh(str(result), results)
                node.set("result", renamed[str(result)])
            if result is not None:
                results.add(str(node.get("result")))
        for node in nodes:
            for name in _INPUTS:
                value = node.get(name)
                if value is not None and str(value) in renamed:
                    node.set(name, renamed[str(value)])


def _fraction(value: object) -> float | None:
    text = str(value).strip()
    try:
        return float(text[:-1]) / 100 if text.endswith("%") else float(text)
    except ValueError:
        return None


def _region(owns: list[dict[str, Any]]) -> dict[str, str] | None:
    framed = [own for own in owns if any(name in own for name in SUBREGION)]
    if not framed:
        return None
    boxes = []
    for own in framed:
        if own.get("filterUnits") == "userSpaceOnUse":
            return None
        box = [_fraction(own.get(name, default)) for name, default in zip(SUBREGION, DEFAULT_REGION, strict=True)]
        if any(value is None for value in box):
            return None
        boxes.append(box)
    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right, bottom = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
    return {name: f"{round(value * 100, 6):g}%" for name, value in zip(
        SUBREGION, (left, top, right - left, bottom - top), strict=True)}


def _combined(operands: tuple[object, ...], symbol: str) -> tuple[list[list[FilterPrimitive]], dict[str, Any]]:
    groups: list[list[FilterPrimitive]] = []
    owns: list[dict[str, Any]] = []
    attributes: dict[str, Any] = {}
    for operand in operands:
        copies, own = _operand(operand, symbol)
        groups.append(copies)
        owns.append(own)
        for key, value in own.items():
            attributes.setdefault(key, value)
    attributes.update(_region(owns) or {})
    _separate(groups)
    return groups, attributes


def _output(group: list[FilterPrimitive]) -> str:
    return group[-1].result if group else SOURCE_GRAPHIC


def _layers(group: list[FilterPrimitive]) -> tuple[list[FilterPrimitive], list[str]]:
    last = group[-1] if group else None
    if last is None or last.tag != "feMerge" or any(last.get(name) is not None for name in SUBREGION):
        return group, [_output(group)]
    inputs = [node.get("in") for node in last]
    if any(value is None for value in inputs):
        return group, [_output(group)]
    return group[:-1], [str(value) for value in inputs]


def _build(primitives: list[Element], attributes: dict[str, Any]) -> Filter:
    from ._filter import Filter

    built = Filter(*primitives)
    built.attributes.update(attributes)
    return built


def layer(*operands: Filter | FilterPrimitive) -> Filter:
    """One filter stacking the results of *operands*, each run on the element, later ones on top.

    Parameters
    ----------
    *operands : Filter or FilterPrimitive
        Filters, or primitives standing for the filter of their graph.

    Returns
    -------
    Filter
        A new filter ending in one ``feMerge``; the operands are copied, never changed. An operand that
        already ends in a merge adds its layers to this one, so ``a + b + c`` is one flat stack, and an
        input stacked twice (``SourceGraphic`` from two shadows) is kept once, at its upper place. The
        filter region covers the region of every operand that sets one; other filter attributes come
        from the first operand that sets them.

    Raises
    ------
    TypeError
        If an operand is neither a filter nor a primitive.

    See Also
    --------
    blend : Combine two filters with a blend mode.
    chain : Run filters one after the other.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.filters._operators import layer
    >>> both = layer(svg.FeGaussianBlur(3), svg.FeOffset(2, 2))
    >>> [p.tag for p in both.primitives]
    ['feGaussianBlur', 'feOffset', 'feMerge']
    """
    from ._merge import FeMerge

    groups, attributes = _combined(operands, "+")
    primitives: list[Element] = []
    inputs: list[str] = []
    for group in groups:
        kept, outputs = _layers(group)
        primitives.extend(kept)
        inputs.extend(outputs)
    stacked = [name for index, name in enumerate(inputs) if name not in inputs[index + 1:]]
    return _build([*primitives, FeMerge(*stacked)], attributes)


def blend(bottom: Filter | FilterPrimitive, top: Filter | FilterPrimitive,
          mode: BlendMode | BlendModeName | str = DEFAULT_BLEND_MODE) -> Filter:
    """One filter blending *top*'s result onto *bottom*'s with *mode*, both run on the element.

    Parameters
    ----------
    bottom, top : Filter or FilterPrimitive
        The backdrop (``in2``) and the blended layer (``in``).
    mode : BlendMode or str, optional
        Any ``feBlend`` mode, written with ``-`` or ``_``. Defaults to ``"screen"``.

    Returns
    -------
    Filter
        A new filter ending in one ``feBlend``; the operands are copied, never changed.

    Raises
    ------
    TypeError
        If an operand is neither a filter nor a primitive.
    ValueError
        If `mode` names no blend mode.

    See Also
    --------
    layer : Stack filters without blending.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.filters._operators import blend
    >>> mixed = blend(svg.FeGaussianBlur(3), svg.FeOffset(2, 2), "multiply")
    >>> str(mixed.primitives[-1].get("mode"))
    'multiply'
    """
    from ._compositing import FeBlend

    chosen = as_blend_mode(mode)
    (under, over), attributes = _combined((bottom, top), "|")
    return _build([*under, *over, FeBlend(chosen, in_=_output(over), in2=_output(under))], attributes)


def _graph(value: object) -> tuple[list[FilterPrimitive], dict[str, Any]]:
    """Copies of *value*'s primitives, as written, and its own filter attributes (no id)."""
    from ._filter import Filter
    from .base import FilterPrimitive

    if isinstance(value, Filter):
        nodes, attributes = value.primitives, {k: v for k, v in value.attributes.items() if k != "id"}
    elif isinstance(value, FilterPrimitive):
        nodes, attributes = _upstream(value), {}
    else:
        raise TypeError(f"unsupported operand for >>: filter and {type(value).__name__}; {_hint(value)}")
    return [node.clone() for node in nodes], attributes


def _alpha_of(source: str, used: set[str]) -> FilterPrimitive:
    """A primitive giving the alpha channel of *source* in black, as ``SourceAlpha`` is for the element."""
    from ._effects import ColorMatrixType, FeColorMatrix

    name = f"{source}-alpha"
    return FeColorMatrix(ColorMatrixType.MATRIX, ALPHA_ONLY, in_=source, result=_fresh(name, used) if name in used else name)


def chain(first: Filter | FilterPrimitive, second: Filter | FilterPrimitive) -> Filter:
    """One filter applying *first*, then *second* to its result, with clashing names kept apart.

    Parameters
    ----------
    first, second : Filter or FilterPrimitive
        The filters, in order; a primitive stands for the filter of its graph.

    Returns
    -------
    Filter
        A new filter; copies of *second*'s primitives read *first*'s output wherever they read
        ``SourceGraphic`` (explicitly or as the first primitive), and its alpha channel wherever they read
        ``SourceAlpha``. Filter attributes come from *first*, then *second*; the region covers both
        regions when either sets one.

    Raises
    ------
    TypeError
        If an operand is neither a filter nor a primitive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.filters._operators import chain
    >>> soft = svg.Filter(svg.FeGaussianBlur(1, id="soft"))
    >>> [p.get("id") for p in chain(soft, soft).primitives]
    ['soft', 'soft-2']
    >>> shadow = svg.Filter(svg.FeOffset(2, 2, in_="SourceAlpha"))
    >>> [p.tag for p in chain(soft, shadow).primitives]
    ['feGaussianBlur', 'feColorMatrix', 'feOffset']
    """
    from .base import SingleInput

    head, own_head = _graph(first)
    tail, own_tail = _graph(second)
    _separate([head, tail])
    last = head[-1].result if head else SOURCE_GRAPHIC
    alpha: FilterPrimitive | None = None
    for position, primitive in enumerate(tail):
        for node in primitive.iter():
            for name in _INPUTS:
                value = node.get(name)
                if value == SOURCE_GRAPHIC or (
                        position == 0 and name == "in" and value is None and isinstance(node, SingleInput)):
                    node.set(name, last)
                elif value == SOURCE_ALPHA and head:
                    if alpha is None:
                        used = {str(n.get("result")) for p in (*head, *tail) for n in p.iter()
                                if n.get("result") is not None}
                        alpha = _alpha_of(last, used)
                    node.set(name, alpha.result)
    attributes = dict(own_head)
    for key, value in own_tail.items():
        attributes.setdefault(key, value)
    attributes.update(_region([own_head, own_tail]) or {})
    return _build([*head, *([alpha] if alpha is not None else []), *tail], attributes)


def _refuse(symbol: str) -> Any:
    def operator(self: object, other: object) -> NoReturn:
        raise TypeError(f"unsupported operand for {symbol} on a filter; {OPERATOR_HINT}")

    operator.__doc__ = f"``{symbol}`` has no meaning for filters and raises TypeError naming the operators that do."
    return operator


class FilterOperators:
    """``+`` layers, ``|`` blends, ``blend`` and ``strength``; mixed into :class:`Filter` and every primitive.

    Every other arithmetic operator raises TypeError pointing at ``>>``, ``+`` and ``|``, so the
    element operators (``+`` grouping, ``-``/``&`` booleans) never reach a filter by accident; adding
    a filter to an element points at ``el.filtered(f)`` and ``el.filter = f``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> glow = svg.filters.blur(4) + svg.FeOffset(0, 0)
    >>> glow.primitives[-1].tag
    'feMerge'
    """

    __slots__ = ()
    _groupable: ClassVar[bool] = False

    def __add__(self, other: Filter | FilterPrimitive) -> Filter:
        """``f + g``: one filter stacking *g*'s result over *f*'s, both run on the element."""
        return layer(self, other)  # type: ignore[arg-type]

    def __radd__(self, other: object) -> NoReturn:
        """``x + f`` for a non-filter *x*: raises TypeError naming the filter operators."""
        raise TypeError(f"unsupported operand for +: {type(other).__name__} and filter; {_hint(other)}")

    def __iadd__(self, other: Filter | FilterPrimitive) -> Any:
        """``f += g``: *f* becomes ``f + g`` in place (a primitive rebinds to the new filter)."""
        return self._replace(layer(self, other))  # type: ignore[arg-type]

    def __or__(self, other: Filter | FilterPrimitive) -> Filter:
        """``f | g``: one filter blending *g*'s result onto *f*'s with ``screen``."""
        return blend(self, other)  # type: ignore[arg-type]

    def __ior__(self, other: Filter | FilterPrimitive) -> Any:
        """``f |= g``: *f* becomes ``f | g`` in place (a primitive rebinds to the new filter)."""
        return self._replace(blend(self, other))  # type: ignore[arg-type]

    def blend(self, other: Filter | FilterPrimitive, mode: BlendMode | BlendModeName | str = DEFAULT_BLEND_MODE,
              ) -> Filter:
        """A new filter blending *other*'s result onto this one's with *mode*.

        Parameters
        ----------
        other : Filter or FilterPrimitive
            The blended layer, run on the same element.
        mode : BlendMode or str, optional
            ``"normal"``, ``"multiply"``, ``"screen"``, ``"overlay"``, ``"darken"``, ``"lighten"``,
            ``"color-dodge"``, ``"color-burn"``, ``"hard-light"``, ``"soft-light"``, ``"difference"``,
            ``"exclusion"``, ``"hue"``, ``"saturation"``, ``"color"`` or ``"luminosity"``; ``_`` works in
            place of ``-``. Defaults to ``"screen"``, the mode of ``f | g``.

        Returns
        -------
        Filter
            A new filter; this one and *other* are unchanged.

        Raises
        ------
        TypeError
            If *other* is neither a filter nor a primitive.
        ValueError
            If `mode` names no blend mode.

        See Also
        --------
        Filter.__add__ : Stack without blending.

        Examples
        --------
        >>> import svgwriter as svg
        >>> texture = svg.filters.grain()
        >>> inked = svg.filters.blur(1).blend(texture, mode="soft_light")
        >>> str(inked.primitives[-1].get("mode"))
        'soft-light'
        """
        return blend(self, other, mode)  # type: ignore[arg-type]

    def strength(self, amount: float) -> Filter:
        """A new filter mixing this one's result with the unfiltered element at *amount*.

        Parameters
        ----------
        amount : float
            How much of the effect shows, from 0 (the element unchanged) to 1 (the full effect).

        Returns
        -------
        Filter
            A new filter ending in an arithmetic ``feComposite``; this one is unchanged.

        Raises
        ------
        ValueError
            If `amount` is outside ``0..1``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> half = svg.filters.glow(6).strength(0.5)
        >>> last = half.primitives[-1]
        >>> str(last.get("operator")), last.get("k2"), last.get("k3")
        ('arithmetic', 0.5, 0.5)
        """
        from ._compositing import CompositeOperator, FeComposite

        if not 0.0 <= amount <= 1.0:
            raise ValueError(f"strength must be between 0 and 1, got {amount}")
        (group,), attributes = _combined((self,), "strength")
        mix = FeComposite(CompositeOperator.ARITHMETIC, k2=amount, k3=1.0 - amount, in_=_output(group),
                          in2=SOURCE_GRAPHIC)
        return _build([*group, mix], attributes)

    def _replace(self, combined: Filter) -> Any:
        from ._filter import Filter

        if not isinstance(self, Filter):
            return combined
        self.clear()
        self.extend(list(combined.children))
        self.attributes.update({k: v for k, v in combined.attributes.items() if k != "id"})
        return self

    __sub__ = __rsub__ = _refuse("-")
    __and__ = __rand__ = _refuse("&")
    __xor__ = __rxor__ = _refuse("^")
    __mul__ = __rmul__ = _refuse("*")
    __matmul__ = __rmatmul__ = _refuse("@")
    __truediv__ = __rtruediv__ = _refuse("/")
    __lshift__ = __rlshift__ = _refuse("<<")
    __ror__ = _refuse("|")
