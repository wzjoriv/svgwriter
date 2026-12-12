"""
PDF functions evaluated in Python: sampled, exponential, stitching and PostScript calculator functions.
"""

from __future__ import annotations

import math
import operator
from collections.abc import Callable
from itertools import product
from typing import Any, Final

from ._constants import CALCULATOR, CALCULATOR_TOKEN_RE, EXPONENTIAL, PDF_MAX_DEPTH, SAMPLED, STITCHING
from ._pdf_objects import Stream, _decode, _resolve

__all__ = ["pdf_function"]

Function = Callable[[list[float]], list[float]]


def pdf_function(objects: dict[int, Any], value: Any, depth: int = 0) -> Function | None:
    """A PDF function (or an array of one-output functions) as a Python callable, or None if unsupported.

    Parameters
    ----------
    objects : dict of int to object
        The file's objects, for indirect references.
    value : object
        The function dictionary or stream, or an array of them.
    depth : int, optional
        Nesting depth so far. Defaults to 0.

    Returns
    -------
    callable or None
        Maps the input values to the output values, clipped to the function's domain and range.

    Examples
    --------
    >>> from svgwriter.formats.export._vector._pdf_functions import pdf_function
    >>> pdf_function({}, {"FunctionType": 2, "Domain": [0, 1], "C0": [0], "C1": [0.5], "N": 1})([0.5])
    [0.25]
    """
    value = _resolve(objects, value)
    if depth > PDF_MAX_DEPTH:
        return None
    if isinstance(value, list):
        parts = [pdf_function(objects, item, depth + 1) for item in value]
        if not parts or any(part is None for part in parts):
            return None
        return lambda inputs: [out for part in parts for out in part(inputs)]  # type: ignore[misc]
    info = value.info if isinstance(value, Stream) else value
    if not isinstance(info, dict):
        return None
    domain = _floats(objects, info.get("Domain")) or [0.0, 1.0]
    ranges = _floats(objects, info.get("Range"))
    kind = info.get("FunctionType")
    body: Function | None = None
    if kind == EXPONENTIAL:
        body = _exponential(objects, info)
    elif kind == STITCHING:
        body = _stitching(objects, info, domain, depth)
    elif kind == SAMPLED and isinstance(value, Stream):
        body = _sampled(objects, value, domain)
    elif kind == CALCULATOR and isinstance(value, Stream):
        body = _calculator(_decode(value))
    if body is None:
        return None
    run = body

    def evaluate(inputs: list[float]) -> list[float]:
        clipped = [min(max(x, domain[2 * i]), domain[2 * i + 1]) if 2 * i + 1 < len(domain) else x
                   for i, x in enumerate(inputs)]
        outputs = run(clipped)
        if ranges:
            outputs = [min(max(y, ranges[2 * i]), ranges[2 * i + 1]) if 2 * i + 1 < len(ranges) else y
                       for i, y in enumerate(outputs)]
        return outputs
    return evaluate


def _floats(objects: dict[int, Any], value: Any) -> list[float]:
    value = _resolve(objects, value)
    return [float(_resolve(objects, v)) for v in value] if isinstance(value, list) else []


def _exponential(objects: dict[int, Any], info: dict[str, Any]) -> Function:
    start = _floats(objects, info.get("C0")) or [0.0]
    end = _floats(objects, info.get("C1")) or [1.0]
    power = float(info.get("N", 1))
    return lambda inputs: [a + inputs[0] ** power * (b - a) for a, b in zip(start, end, strict=False)]


def _stitching(objects: dict[int, Any], info: dict[str, Any], domain: list[float], depth: int) -> Function | None:
    parts = [pdf_function(objects, part, depth + 1) for part in _resolve(objects, info.get("Functions")) or []]
    if not parts or any(part is None for part in parts):
        return None
    bounds = _floats(objects, info.get("Bounds"))
    encode = _floats(objects, info.get("Encode")) or [0.0, 1.0] * len(parts)
    edges = [domain[0], *bounds, domain[1]]

    def run(inputs: list[float]) -> list[float]:
        x = inputs[0]
        index = next((i for i, bound in enumerate(bounds) if x < bound), len(bounds))
        low, high = edges[index], edges[index + 1]
        t = (x - low) / (high - low) if high != low else 0.0
        return parts[index]([encode[2 * index] + t * (encode[2 * index + 1] - encode[2 * index])])  # type: ignore[misc]
    return run


def _sampled(objects: dict[int, Any], stream: Stream, domain: list[float]) -> Function | None:
    info = stream.info
    size = [int(v) for v in _floats(objects, info.get("Size"))]
    bits = int(info.get("BitsPerSample", 8))
    ranges = _floats(objects, info.get("Range"))
    outputs = len(ranges) // 2
    data = _decode(stream)
    if not size or not outputs or bits % 8 or len(data) < math.prod(size) * outputs * bits // 8:
        return None
    width, top = bits // 8, (1 << bits) - 1
    encode = _floats(objects, info.get("Encode")) or [v for n in size for v in (0.0, n - 1.0)]
    decode = _floats(objects, info.get("Decode")) or ranges

    def sample(index: list[int], out: int) -> float:
        flat = 0
        for axis in reversed(range(len(size))):
            flat = flat * size[axis] + index[axis]
        start = (flat * outputs + out) * width
        raw = int.from_bytes(data[start:start + width], "big")
        return decode[2 * out] + raw / top * (decode[2 * out + 1] - decode[2 * out])

    def run(inputs: list[float]) -> list[float]:
        places = []
        for axis, x in enumerate(inputs[:len(size)]):
            low, high = domain[2 * axis], domain[2 * axis + 1]
            e = encode[2 * axis] + (x - low) / ((high - low) or 1.0) * (encode[2 * axis + 1] - encode[2 * axis])
            places.append(min(max(e, 0.0), size[axis] - 1.0))
        floors = [min(int(p), size[i] - 2) if size[i] > 1 else 0 for i, p in enumerate(places)]
        result = [0.0] * outputs
        for corner in product((0, 1), repeat=len(places)):
            weight = 1.0
            for i, step in enumerate(corner):
                fraction = places[i] - floors[i]
                weight *= fraction if step else 1.0 - fraction
            if weight:
                index = [min(f + step, size[i] - 1) for i, (f, step) in enumerate(zip(floors, corner, strict=True))]
                for out in range(outputs):
                    result[out] += weight * sample(index, out)
        return result
    return run


def _parse(tokens: list[str], start: int) -> tuple[list[Any], int]:
    """The procedure whose ``{`` precedes *start*, with nested procedures as lists."""
    body: list[Any] = []
    i = start
    while i < len(tokens):
        token = tokens[i]
        if token == "{":
            inner, i = _parse(tokens, i + 1)
            body.append(inner)
        elif token == "}":
            return body, i + 1
        else:
            body.append(token)
            i += 1
    return body, i


def _number(token: str) -> float | None:
    try:
        return float(token)
    except ValueError:
        return None


def _roll(stack: list[Any]) -> None:
    shift, count = int(stack.pop()), int(stack.pop())
    if count:
        part = stack[-count:]
        shift %= count
        stack[-count:] = part[-shift:] + part[:-shift]


def _copy(stack: list[Any]) -> None:
    count = int(stack.pop())
    stack.extend(stack[len(stack) - count:] if count else [])


_BINARY: Final[dict[str, Callable[[Any, Any], Any]]] = {
    "add": operator.add, "sub": operator.sub, "mul": operator.mul, "div": operator.truediv,
    "idiv": lambda a, b: int(a / b), "mod": lambda a, b: int(math.fmod(a, b)), "exp": operator.pow,
    "atan": lambda a, b: math.degrees(math.atan2(a, b)) % 360, "eq": operator.eq, "ne": operator.ne,
    "gt": operator.gt, "ge": operator.ge, "lt": operator.lt, "le": operator.le,
    "and": lambda a, b: a and b if isinstance(a, bool) else int(a) & int(b),
    "or": lambda a, b: a or b if isinstance(a, bool) else int(a) | int(b),
    "xor": lambda a, b: a != b if isinstance(a, bool) else int(a) ^ int(b),
    "bitshift": lambda a, b: int(a) << int(b) if b >= 0 else int(a) >> -int(b),
}
_UNARY: Final[dict[str, Callable[[Any], Any]]] = {
    "neg": operator.neg, "abs": abs, "ceiling": math.ceil, "floor": math.floor, "round": lambda a: math.floor(a + 0.5),
    "truncate": math.trunc, "sqrt": math.sqrt, "sin": lambda a: math.sin(math.radians(a)),
    "cos": lambda a: math.cos(math.radians(a)), "ln": math.log, "log": math.log10, "cvi": int, "cvr": float,
    "not": lambda a: not a if isinstance(a, bool) else ~int(a),
}
_STACK: Final[dict[str, Callable[[list[Any]], None]]] = {
    "dup": lambda s: s.append(s[-1]), "pop": lambda s: s.pop(),
    "exch": lambda s: s.extend([s.pop(), s.pop()]),
    "copy": _copy,
    "index": lambda s: s.append(s[-2 - int(s.pop())]), "roll": _roll,
    "true": lambda s: s.append(True), "false": lambda s: s.append(False),
}


def _execute(body: list[Any], stack: list[Any]) -> None:
    for item in body:
        if isinstance(item, list):
            stack.append(item)
        elif item in _BINARY:
            b, a = stack.pop(), stack.pop()
            stack.append(_BINARY[item](a, b))
        elif item in _UNARY:
            stack.append(_UNARY[item](stack.pop()))
        elif item in _STACK:
            _STACK[item](stack)
        elif item == "if":
            procedure, condition = stack.pop(), stack.pop()
            if condition:
                _execute(procedure, stack)
        elif item == "ifelse":
            otherwise, procedure, condition = stack.pop(), stack.pop(), stack.pop()
            _execute(procedure if condition else otherwise, stack)
        elif (number := _number(item)) is not None:
            stack.append(number)
        else:
            raise ValueError(f"unsupported calculator operator {item!r}")


def _calculator(code: bytes) -> Function | None:
    tokens = CALCULATOR_TOKEN_RE.findall(code.decode("latin-1"))
    if not tokens or tokens[0] != "{":
        return None
    body, _ = _parse(tokens, 1)

    def run(inputs: list[float]) -> list[float]:
        stack: list[Any] = list(inputs)
        _execute(body, stack)
        return [float(v) for v in stack]
    return run
