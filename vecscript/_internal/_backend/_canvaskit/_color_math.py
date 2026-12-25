"""
Color filters and blend modes on premultiplied float pixels, as skia computes them, for filters run in numpy.

Pixels are ``float32`` arrays of shape ``(rows, columns, 4)`` holding premultiplied RGBA in ``0..1``.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable
from typing import Any, Final

import numpy as np

from ._adapter import FilterSpec

__all__ = ["apply_color_filter", "blend", "premultiply", "transfer_functions", "unpremultiply"]

LUMA: Final = np.array([0.2126, 0.7152, 0.0722], np.float32)
"""The luminance weights of skia's luma color filter."""
NONSEPARABLE_LUMA: Final = np.array([0.3, 0.59, 0.11], np.float32)
"""The luminance weights of the hue, saturation, color and luminosity blend modes."""
LINEAR_KNEE: Final = 0.04045
LINEAR_SLOPE: Final = 12.92
GAMMA: Final = 2.4
GAMMA_OFFSET: Final = 0.055
SRGB_KNEE: Final = 0.0031308
CHANNEL_MAX: Final = 255
HALF: Final = 0.5
SOFT_KNEE: Final = 0.25
TRANSFER_NAMES: Final = ("r", "g", "b", "a")
FUNCTION: Final = re.compile(r"float f_([rgba])\(float c\) \{ (.*?) \}(?=\nfloat f_|\nhalf4 main)", re.S)
STATEMENT: Final = re.compile(r"(?:if \(x < ([0-9.e+-]+)\) \{ return (.+?); \}|float x = (.+?);|return (.+?);)\s*")
ALLOWED_NODES: Final = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub,
                        ast.Constant, ast.Name, ast.Load, ast.Call)
TRANSFER_MAIN: Final = """half4 main(half4 color) {
    float4 c = float4(unpremul(color));
    float4 r = clamp(float4(f_r(c.r), f_g(c.g), f_b(c.b), f_a(c.a)), 0.0, 1.0);
    return half4(r.rgb * r.a, r.a);
}"""
"""The only runtime color filter body read: ``feComponentTransfer``'s per-channel functions on straight color."""


def unpremultiply(pixels: np.ndarray) -> np.ndarray:
    """Straight RGBA of premultiplied *pixels*; transparent pixels stay zero."""
    alpha = pixels[..., 3:]
    colors = np.divide(pixels[..., :3], alpha, out=np.zeros_like(pixels[..., :3]), where=alpha > 0)
    return np.concatenate([np.clip(colors, 0.0, 1.0), alpha], axis=-1)


def premultiply(pixels: np.ndarray) -> np.ndarray:
    """Premultiplied RGBA of straight *pixels*."""
    return np.concatenate([pixels[..., :3] * pixels[..., 3:], pixels[..., 3:]], axis=-1)


def _to_linear(values: np.ndarray) -> np.ndarray:
    return np.where(values <= LINEAR_KNEE, values / LINEAR_SLOPE,
                    ((np.maximum(values, 0.0) + GAMMA_OFFSET) / (1 + GAMMA_OFFSET)) ** GAMMA)


def _to_srgb(values: np.ndarray) -> np.ndarray:
    return np.where(values <= SRGB_KNEE, values * LINEAR_SLOPE,
                    (1 + GAMMA_OFFSET) * np.maximum(values, SRGB_KNEE) ** (1 / GAMMA) - GAMMA_OFFSET)


def _on_straight(pixels: np.ndarray, change: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    straight = unpremultiply(pixels)
    return premultiply(np.clip(change(straight), 0.0, 1.0)).astype(np.float32)


def _matrix(pixels: np.ndarray, values: tuple[float, ...]) -> np.ndarray:
    matrix = np.array(values, np.float32).reshape(4, 5)
    return _on_straight(pixels, lambda straight: straight @ matrix[:, :4].T + matrix[:, 4])


def _gamma(pixels: np.ndarray, convert: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    return _on_straight(pixels, lambda straight: np.concatenate([convert(straight[..., :3]), straight[..., 3:]],
                                                                axis=-1))


def _table(pixels: np.ndarray, tables: tuple[tuple[int, ...] | None, ...]) -> np.ndarray:
    """skia's table filter: each straight channel rounded to 8 bits and looked up; tables in ARGB order."""
    def change(straight: np.ndarray) -> np.ndarray:
        levels = np.rint(straight * CHANNEL_MAX).astype(np.intp)
        result = straight.copy()
        for channel, table in zip((3, 0, 1, 2), tables, strict=True):
            if table is not None:
                result[..., channel] = np.asarray(table, np.float32)[levels[..., channel]] / CHANNEL_MAX
        return result

    return _on_straight(pixels, change)


def _transfer(pixels: np.ndarray, functions: tuple[Callable[[np.ndarray], np.ndarray], ...]) -> np.ndarray:
    def change(straight: np.ndarray) -> np.ndarray:
        return np.stack([function(straight[..., index]) for index, function in enumerate(functions)], axis=-1)

    return _on_straight(pixels, change)


def apply_color_filter(spec: FilterSpec, pixels: np.ndarray) -> np.ndarray:
    """*pixels* through the color filter *spec* (see :data:`~._adapter.FilterSpec`, plus ``("table", tables)`` and
    ``("transfer", functions)``)."""
    kind = spec[0]
    if kind == "matrix":
        return _matrix(pixels, spec[1])
    if kind == "srgb_to_linear":
        return _gamma(pixels, _to_linear)
    if kind == "linear_to_srgb":
        return _gamma(pixels, _to_srgb)
    if kind == "luma":
        alpha = np.clip(pixels[..., :3] @ LUMA, 0.0, 1.0)
        return np.concatenate([np.zeros_like(pixels[..., :3]), alpha[..., None]], axis=-1).astype(np.float32)
    if kind == "blend":
        red, green, blue, alpha = spec[1]
        color = np.array([red * alpha, green * alpha, blue * alpha, alpha], np.float32)
        return blend(spec[2], np.broadcast_to(color, pixels.shape), pixels)
    if kind == "table":
        return _table(pixels, spec[1])
    if kind == "transfer":
        return _transfer(pixels, spec[1])
    return apply_color_filter(spec[1], apply_color_filter(spec[2], pixels))


def _safe_divide(top: np.ndarray, bottom: np.ndarray, fallback: float) -> np.ndarray:
    return np.divide(top, bottom, out=np.full_like(top, fallback), where=bottom != 0)


def _soft_light(cs: np.ndarray, cb: np.ndarray) -> np.ndarray:
    d = np.where(cb <= SOFT_KNEE, ((16 * cb - 12) * cb + 4) * cb, np.sqrt(cb))
    return np.where(cs <= HALF, cb - (1 - 2 * cs) * cb * (1 - cb), cb + (2 * cs - 1) * (d - cb))


def _hard_light(cs: np.ndarray, cb: np.ndarray) -> np.ndarray:
    return np.where(cs <= HALF, cb * 2 * cs, cb + (2 * cs - 1) - cb * (2 * cs - 1))


SEPARABLE: Final[dict[str, Callable[[np.ndarray, np.ndarray], np.ndarray]]] = {
    "kMultiply": lambda cs, cb: cs * cb,
    "kScreen": lambda cs, cb: cs + cb - cs * cb,
    "kOverlay": lambda cs, cb: _hard_light(cb, cs),
    "kDarken": np.minimum,
    "kLighten": np.maximum,
    "kColorDodge": lambda cs, cb: np.where(cb == 0, 0.0, np.where(cs >= 1, 1.0, np.minimum(
        1.0, _safe_divide(cb, 1 - cs, 1.0)))),
    "kColorBurn": lambda cs, cb: np.where(cb >= 1, 1.0, np.where(cs <= 0, 0.0, 1 - np.minimum(
        1.0, _safe_divide(1 - cb, cs, 1.0)))),
    "kHardLight": _hard_light,
    "kSoftLight": _soft_light,
    "kDifference": lambda cs, cb: np.abs(cs - cb),
    "kExclusion": lambda cs, cb: cs + cb - 2 * cs * cb,
}


def _lum(colors: np.ndarray) -> np.ndarray:
    return (colors @ NONSEPARABLE_LUMA)[..., None]


def _clip_color(colors: np.ndarray) -> np.ndarray:
    lum = _lum(colors)
    low, high = colors.min(axis=-1, keepdims=True), colors.max(axis=-1, keepdims=True)
    colors = np.where(low < 0, lum + _safe_divide((colors - lum) * lum, lum - low, 0.0), colors)
    return np.where(high > 1, lum + _safe_divide((colors - lum) * (1 - lum), high - lum, 0.0), colors)


def _set_lum(colors: np.ndarray, lum: np.ndarray) -> np.ndarray:
    return _clip_color(colors + (lum - _lum(colors)))


def _set_sat(colors: np.ndarray, saturation: np.ndarray) -> np.ndarray:
    low, high = colors.min(axis=-1, keepdims=True), colors.max(axis=-1, keepdims=True)
    return _safe_divide((colors - low) * saturation, high - low, 0.0)


def _sat(colors: np.ndarray) -> np.ndarray:
    return colors.max(axis=-1, keepdims=True) - colors.min(axis=-1, keepdims=True)


NONSEPARABLE: Final[dict[str, Callable[[np.ndarray, np.ndarray], np.ndarray]]] = {
    "kHue": lambda cs, cb: _set_lum(_set_sat(cs, _sat(cb)), _lum(cb)),
    "kSaturation": lambda cs, cb: _set_lum(_set_sat(cb, _sat(cs)), _lum(cb)),
    "kColor": lambda cs, cb: _set_lum(cs, _lum(cb)),
    "kLuminosity": lambda cs, cb: _set_lum(cb, _lum(cs)),
}


def _porter_duff(name: str, s: np.ndarray, d: np.ndarray, sa: np.ndarray, da: np.ndarray) -> np.ndarray | None:
    table: dict[str, Callable[[], np.ndarray]] = {
        "kClear": lambda: np.zeros_like(s), "kSrc": lambda: s, "kDst": lambda: d,
        "kSrcOver": lambda: s + d * (1 - sa), "kDstOver": lambda: d + s * (1 - da),
        "kSrcIn": lambda: s * da, "kDstIn": lambda: d * sa, "kSrcOut": lambda: s * (1 - da),
        "kDstOut": lambda: d * (1 - sa), "kSrcATop": lambda: s * da + d * (1 - sa),
        "kDstATop": lambda: d * sa + s * (1 - da), "kXor": lambda: s * (1 - da) + d * (1 - sa),
        "kPlus": lambda: np.minimum(s + d, 1.0), "kModulate": lambda: s * d,
    }
    found = table.get(name)
    return None if found is None else found()


def blend(mode: int, source: np.ndarray, destination: np.ndarray) -> np.ndarray:
    """*source* drawn over *destination* with the ``BlendMode`` *mode*, both premultiplied."""
    from ._paint import BlendMode

    name = BlendMode(int(mode)).name
    s, d = np.asarray(source, np.float32), np.asarray(destination, np.float32)
    sa, da = s[..., 3:], d[..., 3:]
    plain = _porter_duff(name, s, d, sa, da)
    if plain is not None:
        return np.asarray(plain, np.float32)
    cs, cb = unpremultiply(s)[..., :3], unpremultiply(d)[..., :3]
    mixed = SEPARABLE[name](cs, cb) if name in SEPARABLE else NONSEPARABLE[name](cs, cb)
    colors = s[..., :3] * (1 - da) + d[..., :3] * (1 - sa) + sa * da * mixed
    return np.concatenate([colors, sa + da - sa * da], axis=-1).astype(np.float32)


def _expression(text: str) -> Callable[[dict[str, Any]], Any]:
    """An SkSL arithmetic expression over ``c`` and ``x`` (``pow`` allowed) as a function of the names."""
    tree = ast.parse(text, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_NODES) or (isinstance(node, ast.Call) and not (
                isinstance(node.func, ast.Name) and node.func.id == "pow" and len(node.args) == 2)) or (
                isinstance(node, ast.Name) and node.id not in ("c", "x", "pow")):
            raise RuntimeError(f"unsupported color filter expression: {text}")
    code = compile(tree, "<color filter>", "eval")
    return lambda names: eval(code, {"__builtins__": {}, "pow": np.power}, names)  # noqa: S307


def _function(body: str) -> Callable[[np.ndarray], np.ndarray]:
    """One ``f_<channel>`` body (a ``return``, or ``float x = ...`` and an ``if`` chain) as a numpy function."""
    steps: list[tuple[float | None, Callable[[dict[str, Any]], Any]]] = []
    scaled: Callable[[dict[str, Any]], Any] | None = None
    position = 0
    while position < len(body):
        match = STATEMENT.match(body, position)
        if match is None:
            raise RuntimeError(f"unsupported color filter statement: {body[position:]}")
        limit, guarded, assigned, final = match.groups()
        if assigned is not None:
            scaled = _expression(assigned)
        else:
            steps.append((None if limit is None else float(limit), _expression(guarded or final)))
        position = match.end()

    def run(values: np.ndarray) -> np.ndarray:
        names: dict[str, Any] = {"c": values}
        if scaled is not None:
            names["x"] = scaled(names)
        result = np.broadcast_to(np.asarray(steps[-1][1](names), np.float32), values.shape).copy()
        for limit, step in reversed(steps[:-1]):
            result = np.where(names["x"] < limit, step(names), result)
        return result.astype(np.float32)

    return run


def transfer_functions(source: str) -> tuple[Callable[[np.ndarray], np.ndarray], ...]:
    """The red, green, blue and alpha functions of an ``feComponentTransfer`` color filter's SkSL.

    Raises
    ------
    RuntimeError
        For any other program, as compiling one that does not build does.
    """
    if not source.endswith(TRANSFER_MAIN):
        raise RuntimeError("only feComponentTransfer's runtime color filter can run in numpy")
    bodies = dict(FUNCTION.findall(source))
    if set(bodies) != set(TRANSFER_NAMES):
        raise RuntimeError("the color filter does not define f_r, f_g, f_b and f_a")
    return tuple(_function(bodies[name].strip()) for name in TRANSFER_NAMES)
