"""
Resolve role sources (mappings, functions, ``{section.name}`` references and expressions) into styles.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from ...errors import ThemeError
from ..attributes.style import Style
from ..color.color import Color
from ._constants import (
    EFFECT_KEY,
    LENGTH_PROPERTIES,
    OPACITY_PROPERTIES,
    PAINT_SPEC_PROPERTIES,
    PATH_EFFECT_KEY,
    REFERENCE_RE,
    ROLE_NAME_RE,
)
from ._expression import evaluate, is_expression
from ._specs import is_paint_spec, paint_id, resolved_options, role_effect, role_paint, role_path_effect
from ._validate import check_property, check_value

if TYPE_CHECKING:
    from ...types import RoleSource
    from .theme import Theme

__all__ = ["PAINTS", "check_role_name", "resolve_role", "resolve_value"]

PAINTS: Final = "paints"


def check_role_name(name: str) -> str:
    """Return *name* if it is a valid role name (dotted lower-case words), else raise ThemeError."""
    if not isinstance(name, str) or ROLE_NAME_RE.fullmatch(name) is None:
        raise ThemeError(f"invalid role name {name!r}: use lower-case words joined by dots, like 'arrow.head'")
    return name


def _reference(theme: Theme, where: str, path: str) -> object:
    section, _, rest = path.partition(".")
    if section == "palette":
        if rest not in theme.palette:
            raise ThemeError(f"{where}: unknown reference {{{path}}}")
        return theme.palette[rest]
    if section == "fonts":
        try:
            return theme.fonts.lookup(rest)
        except ThemeError:
            raise ThemeError(f"{where}: unknown reference {{{path}}}") from None
    raise ThemeError(f"{where}: unknown reference {{{path}}}; use {{palette.name}} or {{fonts.name}}")


def resolve_value(theme: Theme, where: str, value: object) -> object:
    """Resolve one role property value: call a function, evaluate an expression or fill in references."""
    if callable(value):
        try:
            value = value(theme)
        except AttributeError as error:
            raise ThemeError(f"{where}: {error}") from None
    if not isinstance(value, str):
        return value
    whole = REFERENCE_RE.fullmatch(value.strip())
    if whole is not None:
        return _reference(theme, where, whole.group(1))
    if is_expression(value):
        result = evaluate(value, lambda path: _reference(theme, where, path), where)
        if isinstance(result, bool):
            raise ThemeError(f"{where}: a condition is not a CSS value; choose one with if(...)")
        return result
    return REFERENCE_RE.sub(lambda m: _text(_reference(theme, where, m.group(1))), value)


def _special(theme: Theme, name: str, where: str, prop: str, raw: object, style: Style,
             specials: dict[str, Any] | None) -> None:
    """Check and collect a role's effect or gradient/pattern paint *raw*, given as *prop*."""
    if specials is None:
        kind = {EFFECT_KEY: "an effect", PATH_EFFECT_KEY: "a path effect"}.get(prop, "a gradient or pattern")
        raise ThemeError(f"{where}.{prop}: {kind} belongs in a theme role, not here")
    if prop in (EFFECT_KEY, PATH_EFFECT_KEY):
        effect = (role_effect if prop == EFFECT_KEY else role_path_effect)(f"{where}.{prop}", raw)
        if effect is not None:
            resolved_options(theme, f"{where}.{prop}", effect.options)
        specials[prop] = effect
        return
    paint = role_paint(f"{where}.{prop}", raw)
    resolved_options(theme, f"{where}.{prop}", paint.options)
    specials.setdefault(PAINTS, {})[prop] = paint
    style[prop] = f"url(#{paint_id(name, prop)})"


def _text(value: object) -> str:
    return value.svg_value() if isinstance(value, Color) else str(value)


def resolve_role(theme: Theme, name: str, source: RoleSource, where: str | None = None, *,
                 specials: dict[str, Any] | None = None) -> Style:
    """Resolve one role's source against *theme* into a :class:`~svgwriter.model.attributes.Style`.

    Errors start with *where*, by default ``roles.<name>``. With *specials*, the role's ``effect`` and its
    gradient or pattern paints are checked and collected there (``"effect"``: a ``RoleEffect`` or None,
    ``"path-effect"``: a ``RolePathEffect`` or None, ``"paints"``: property to ``RolePaint``) and each paint property becomes ``url(#role-<name>-<property>)``;
    without, they are errors (hover styles and parsed sheets take plain CSS only).
    """
    where = f"roles.{name}" if where is None else where
    if callable(source):
        try:
            source = source(theme)
        except AttributeError as error:
            raise ThemeError(f"{where}: {error}") from None
    if not isinstance(source, (Style, Mapping, str)):
        raise ThemeError(f"{where}: expected a mapping of CSS properties, got {type(source).__name__}")
    style = Style()
    for prop, raw in Style(source).items():
        if prop in (EFFECT_KEY, PATH_EFFECT_KEY) or (prop in PAINT_SPEC_PROPERTIES and is_paint_spec(raw)):
            _special(theme, name, where, prop, raw, style, specials)
            continue
        check_property(f"{where}.{prop}", prop)
        value = resolve_value(theme, f"{where}.{prop}", raw)
        if isinstance(value, bool) or not isinstance(value, (str, int, float, Color)):
            raise ThemeError(f"{where}.{prop}: unsupported value {value!r}")
        check_value(f"{where}.{prop}", prop, value)
        if prop in LENGTH_PROPERTIES and isinstance(value, (int, float)):
            value = f"{value:g}px"
        style[prop] = value
        if isinstance(value, Color) and value.a < 1 and prop in OPACITY_PROPERTIES:
            style[OPACITY_PROPERTIES[prop]] = value.a
    return style
