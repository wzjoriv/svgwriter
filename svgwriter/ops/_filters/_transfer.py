"""
``feComponentTransfer`` as an exact per-channel color filter, evaluated in float for every shade.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING, Any

from ..._internal._backend import lazy_backend, on_switch
from ..._internal._numbers import number_values
from .._constants import TRANSFER_CHANNELS, TRANSFER_SHADER

if TYPE_CHECKING:
    import skia as sk

    from ...model.elements.core import Element
else:
    sk = lazy_backend(globals(), "rendering filters")

__all__ = ["transfer_filter"]


def _literal(value: float) -> str:
    return repr(float(value))


def _channel(function: Element | None, name: str) -> str:
    """SkSL ``float f_<name>(float c)`` for one transfer function, as the SVG filter spec defines it."""
    body = "return c;"
    if function is not None:
        kind = str(function.get("type", "identity"))
        table = number_values(function.get("tableValues"))
        if kind == "linear":
            body = f"return {_literal(function.get('slope', 1))} * c + {_literal(function.get('intercept', 0))};"
        elif kind == "gamma":
            body = (f"return {_literal(function.get('amplitude', 1))} * pow(c, {_literal(function.get('exponent', 1))})"
                    f" + {_literal(function.get('offset', 0))};")
        elif kind == "table" and len(table) > 1:
            steps = len(table) - 1
            pieces = [f"if (x < {k + 1}.0) {{ return {_literal(table[k])} + (x - {k}.0) * "
                      f"{_literal(table[k + 1] - table[k])}; }}" for k in range(steps - 1)]
            last = steps - 1
            body = (f"float x = c * {steps}.0; " + " ".join(pieces) + f" return {_literal(table[last])} + "
                    f"(x - {last}.0) * {_literal(table[last + 1] - table[last])};")
        elif kind == "discrete" and table:
            pieces = [f"if (x < {k + 1}.0) {{ return {_literal(value)}; }}" for k, value in enumerate(table[:-1])]
            body = f"float x = c * {len(table)}.0; " + " ".join(pieces) + f" return {_literal(table[-1])};"
    return f"float f_{name}(float c) {{ {body} }}"


@lru_cache(maxsize=64)
def _effect(source: str) -> Any:
    try:
        return sk.RuntimeEffect.MakeForColorFilter(source)
    except RuntimeError:
        return None


on_switch(_effect.cache_clear)


def transfer_filter(primitive: Element) -> Any:
    """``feComponentTransfer`` as a color filter computed in float, or None when it cannot be compiled.

    Gamma, table and discrete functions are evaluated per pixel at full precision instead of
    through a 256-entry lookup, so a transfer in linear light keeps the darkest shades apart.

    Parameters
    ----------
    primitive : Element
        The ``<feComponentTransfer>``.

    Returns
    -------
    skia.ColorFilter or None
        The filter, acting on unpremultiplied color as the filter spec asks.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._filters._transfer import transfer_filter
    >>> transfer = svg.elements.FeComponentTransfer(svg.elements.FeFuncR.gamma(1, 2.2, 0))
    >>> transfer_filter(transfer) is not None
    True
    """
    functions = {child.tag: child for child in primitive if not isinstance(child, str)}
    source = TRANSFER_SHADER.format(helpers="\n".join(_channel(functions.get(tag), name) for tag, name in TRANSFER_CHANNELS))
    effect = _effect(source)
    if effect is None:
        return None
    return effect.makeColorFilter(sk.Data.MakeEmpty())
