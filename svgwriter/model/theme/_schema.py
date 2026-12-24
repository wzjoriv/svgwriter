"""
The ``[schema]`` of the built-in theme files: the kind, unit, range and note of each typed key, and the checking
of values against it.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from ..._internal._messages import suggest
from ...errors import ThemeError
from ._constants import (
    EXPRESSION_MARK,
    MAX_MAGNITUDE,
    NUMBER_RE,
    REFERENCE_RE,
    SCHEMA_FIELDS,
    SCHEMA_KINDS,
    SCHEMA_SECTIONS,
    UNIT_DIGITS,
    UNIT_FACTORS,
)

__all__ = ["KeySpec", "check_typed", "read_schema", "unit_factors"]

_NOUNS: Final = {"length": "a length", "number": "a number", "ratio": "a ratio", "duration": "a number of seconds",
                 "angle": "an angle in degrees", "integer": "a whole number", "choice": "a name", "color": "a color",
                 "list": "a list"}


@dataclass(frozen=True)
class KeySpec:
    """What one typed theme key holds, from ``[schema]``.

    Attributes
    ----------
    key : str
        The key, such as ``"dimensions.code.padding"``.
    kind : str
        ``"length"`` (user units, px), ``"number"``, ``"ratio"``, ``"duration"`` (seconds), ``"angle"`` (degrees),
        ``"integer"``, ``"choice"``, ``"color"`` or ``"list"``.
    minimum, maximum : float or None
        The inclusive range; None leaves that end open.
    above : float or None
        A bound the value must exceed (``duration`` above 0).
    step : float or None
        The step an editing tool offers.
    choices : tuple of str
        The names a ``choice`` key takes.
    items : str or None
        The kind of a ``list`` key's items.
    length : tuple of int or None
        The fewest and most items of a ``list`` key.
    note : str
        One line on what the key does.
    core : bool
        Whether tools show the key first: the few values the rest derive from.
    owner : str
        The file that declares the key (``"default"``, ``"library/code"``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> spec = svg.themes.default.schema["dimensions.code.padding"]
    >>> spec.kind, spec.minimum, spec.owner
    ('length', 0, 'library/code')
    """

    key: str
    kind: str
    minimum: float | None = None
    maximum: float | None = None
    above: float | None = None
    step: float | None = None
    choices: tuple[str, ...] = ()
    items: str | None = None
    length: tuple[int, int] | None = None
    note: str = ""
    core: bool = False
    owner: str = ""

    @property
    def unit(self) -> str:
        """The unit values are converted to: ``px``, ``s``, ``deg``, or ``""`` for plain values."""
        return {"length": "px", "duration": "s", "angle": "deg"}.get(self.kind, "")


def _spec(section: str, key: str, data: Mapping[str, Any], owner: str) -> KeySpec:
    where = f"schema.{section}.{key}"
    unknown = sorted(set(data) - SCHEMA_FIELDS)
    if unknown:
        raise ThemeError(f"{where}: unknown field {unknown[0]!r}{suggest(unknown[0], SCHEMA_FIELDS)}")
    kind = data.get("kind")
    if kind not in SCHEMA_KINDS:
        raise ThemeError(f"{where}: kind must be one of {', '.join(SCHEMA_KINDS)}, got {kind!r}")
    items = data.get("items")
    if kind == "list" and items not in SCHEMA_KINDS:
        raise ThemeError(f"{where}: a list names the kind of its items (items = \"length\")")
    length = data.get("length")
    choices = tuple(str(c) for c in data.get("choices", ()))
    if kind == "choice" and not choices:
        raise ThemeError(f"{where}: a choice lists its choices")
    return KeySpec(f"{section}.{key}", str(kind), data.get("min"), data.get("max"), data.get("above"),
                   data.get("step"), choices, items, tuple(length) if length is not None else None,  # type: ignore[arg-type]
                   str(data.get("note", "")), bool(data.get("core", False)), owner)


def _flat(table: Mapping[str, Any], prefix: str = "") -> dict[str, Mapping[str, Any]]:
    found: dict[str, Mapping[str, Any]] = {}
    for key, value in table.items():
        if not isinstance(value, Mapping):
            raise ThemeError(f"schema: {prefix}{key} must be a table such as {{kind = \"length\"}}")
        if "kind" in value:
            found[f"{prefix}{key}"] = value
        else:
            found.update(_flat(value, f"{prefix}{key}."))
    return found


def read_schema(table: Mapping[str, Any], owner: str) -> dict[str, KeySpec]:
    """The key specs of a file's ``[schema]`` table, by full key (``"dimensions.radius"``).

    Raises
    ------
    ThemeError
        For an unknown section, field or kind.
    """
    specs: dict[str, KeySpec] = {}
    for section, entries in table.items():
        if section not in SCHEMA_SECTIONS:
            raise ThemeError(f"schema: unknown section {section!r}{suggest(section, SCHEMA_SECTIONS)}")
        for key, data in _flat(entries).items():
            spec = _spec(section, key, data, owner)
            specs[spec.key] = spec
    return specs


def unit_factors(kind: str, em: float) -> dict[str, float]:
    """The units a value of *kind* may be written in, each as a factor to the kind's own unit."""
    factors = dict(UNIT_FACTORS.get(kind, {}))
    if kind == "length":
        factors["em"] = em
    return factors


def _number(spec: KeySpec, where: str, value: float) -> float:
    noun = _NOUNS[spec.kind]
    if not math.isfinite(value) or abs(value) > MAX_MAGNITUDE:
        raise ThemeError(f"{where}: {value:g} is out of range; the limit is {MAX_MAGNITUDE:g}")
    bounds = []
    if spec.above is not None and not value > spec.above:
        bounds.append(f"greater than {spec.above:g}")
    if spec.minimum is not None and value < spec.minimum or spec.maximum is not None and value > spec.maximum:
        if spec.minimum is not None and spec.maximum is not None:
            bounds.append(f"from {spec.minimum:g} to {spec.maximum:g}")
        elif spec.minimum is not None:
            bounds.append(f"{spec.minimum:g} or more")
        else:
            bounds.append(f"{spec.maximum:g} or less")
    if bounds:
        raise ThemeError(f"{where}: {value:g} is out of range; use {noun} {bounds[0]}")
    if spec.kind == "integer":
        if value != int(value):
            raise ThemeError(f"{where}: expected a whole number, got {value:g}")
        return int(value)
    if isinstance(value, float):
        return round(value, UNIT_DIGITS) if value != int(value) else value
    return value


def _text_number(spec: KeySpec, where: str, text: str, em: float) -> float | None:
    """A number written as text with a unit (``"4px"``, ``"0.5em"``, ``"50%"``), or None if *text* is not one."""
    stripped = text.strip()
    sign = -1.0 if stripped.startswith("-") else 1.0
    match = NUMBER_RE.fullmatch(stripped.lstrip("+-"))
    if match is None:
        return None
    unit = match.group(2) or ""
    factors = unit_factors(spec.kind, em)
    if unit and unit not in factors:
        written = f"; write it in {', '.join(factors)}" if factors else "; write a plain number"
        raise ThemeError(f"{where}: {unit!r} is not a unit of {_NOUNS[spec.kind]}{written}")
    return sign * float(match.group(1)) * (factors[unit] if unit else 1.0)


def check_typed(spec: KeySpec, where: str, value: object, evaluate: Callable[[str, dict[str, float]], object],
                reference: Callable[[str], object], em: float) -> object:
    """*value* as *spec*'s kind: a number in its unit, a choice name or a list of items.

    *evaluate* works out an ``=`` expression with the unit factors given, *reference* a lone ``{section.key}``.

    Raises
    ------
    ThemeError
        If the value is of another kind, out of range, or not one of the choices; the message starts with *where*.
    """
    noun = _NOUNS[spec.kind]
    if spec.kind == "list":
        if not isinstance(value, (list, tuple)):
            raise ThemeError(f"{where}: expected a list, got {value!r}")
        low, high = spec.length or (0, MAX_MAGNITUDE)
        if not low <= len(value) <= high:
            raise ThemeError(f"{where}: expected {low:g} to {high:g} items, got {len(value)}")
        item = KeySpec(spec.key, str(spec.items))
        return [check_typed(item, f"{where}.{index + 1}", entry, evaluate, reference, em)
                for index, entry in enumerate(value)]
    if isinstance(value, str):
        whole = REFERENCE_RE.fullmatch(value.strip())
        if whole is not None:
            value = reference(whole.group(1))
        elif value.lstrip().startswith(EXPRESSION_MARK):
            value = evaluate(value, unit_factors(spec.kind, em) if spec.kind != "choice" else {})
        elif spec.kind != "choice":
            found = _text_number(spec, where, value, em)
            if found is None:
                raise ThemeError(f"{where}: expected {noun}, got {value!r}")
            value = found
    if spec.kind == "choice":
        if not isinstance(value, str):
            raise ThemeError(f"{where}: expected a name, one of {', '.join(map(repr, spec.choices))}; got {value!r}")
        if value.replace("_", "-") not in spec.choices:
            raise ThemeError(f"{where}: unknown choice {value!r}"
                             f"{suggest(value.replace('_', '-'), spec.choices) or '; use one of ' + ', '.join(spec.choices)}")
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        kind = "text" if isinstance(value, str) else type(value).__name__
        kind = "color" if hasattr(value, "hex") else kind
        raise ThemeError(f"{where}: expected {noun}, got {value!r}" if kind != "color"
                         else f"{where}: gives a color, not {noun}")
    return _number(spec, where, value)
