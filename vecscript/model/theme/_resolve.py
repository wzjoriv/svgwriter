"""
Resolve role sources (mappings, functions, ``{section.name}`` references and expressions) into styles.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from typing import TYPE_CHECKING, Any, Final, cast

from ...errors import ThemeError
from ..attributes.style import Style
from ..color.color import Color, parse_color
from ._constants import (
    EFFECT_KEY,
    EFFECT_TABLE_KEYS,
    LENGTH_PROPERTIES,
    OPACITY_PROPERTIES,
    PAINT_PROPERTIES,
    PAINT_SPEC_PROPERTIES,
    PATH_EFFECT_KEY,
    REFERENCE_RE,
    ROLE_NAME_RE,
)
from ._expression import evaluate, is_expression
from ._specs import is_paint_spec, paint_id, resolved_options, role_effect, role_paint, role_path_effect
from ._validate import check_property, check_value, renamed_role

if TYPE_CHECKING:
    from ...types import RoleSource
    from .theme import Theme

__all__ = ["PAINTS", "check_role_name", "flatten_roles", "palette_paint", "resolve_role", "resolve_value", "role_source"]

PAINTS: Final = "paints"


def check_role_name(name: str) -> str:
    """Return *name* if it is a valid role name (dotted lower-case words), else raise ThemeError."""
    if not isinstance(name, str) or ROLE_NAME_RE.fullmatch(name) is None:
        raise ThemeError(f"invalid role name {name!r}: use lower-case words joined by dots, like 'arrow.head'")
    now = renamed_role(name)
    if now is not None:
        raise ThemeError(f"role {name!r} is now {now!r}")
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
    if section in ("dimensions", "motion"):
        from ._typed import reference_lookup

        return reference_lookup(theme, where)(path)
    if path in theme._data_sources:
        from ._data import data_reference

        return data_reference(theme, path)
    raise ThemeError(f"{where}: unknown reference {{{path}}}; use {{palette.name}}, {{fonts.name}}, "
                     "{dimensions.name}, {motion.name} or a key of your own tables")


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


def _special(theme: Theme, name: str, where: str, prop: str, raw: object, style: MutableMapping[str, object],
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


def _is_child(key: object, value: object) -> bool:
    """Whether *key*: *value* in a role mapping is a nested child role rather than a style property."""
    return (isinstance(value, Mapping) and not isinstance(value, Style) and isinstance(key, str)
            and key not in EFFECT_TABLE_KEYS and key not in PAINT_SPEC_PROPERTIES)


def flatten_roles(roles: Mapping[str, RoleSource], prefix: str = "") -> dict[str, RoleSource]:
    """Nested role mappings as dotted names: ``{"arrow": {"stroke": "red", "head": {...}}}`` gives ``arrow``
    (its style keys) and ``arrow.head``. A key whose value is a mapping is a child role, except ``effect``,
    ``path-effect`` and a ``fill`` or ``stroke`` paint. A parent with only children adds no role of its own.
    """
    flat: dict[str, RoleSource] = {}
    for name, source in roles.items():
        full = f"{prefix}{name}"
        if isinstance(source, Mapping) and not isinstance(source, Style):
            own = {key: value for key, value in source.items() if not _is_child(key, value)}
            children = {str(key): cast("RoleSource", value) for key, value in source.items() if _is_child(key, value)}
            if own or not children:
                flat[full] = {**flat[full], **own} if isinstance(flat.get(full), Mapping) else own  # type: ignore[dict-item]
            for key in children:
                if ROLE_NAME_RE.fullmatch(f"{full}.{key}") is None:
                    raise ThemeError(f"roles.{full}.{key}: a mapping inside a role is a child role, and {key!r} is not "
                                     f"a role name; use lower-case words like 'head', or a plain value for a property")
            for child, value in flatten_roles(children, f"{full}.").items():
                existing = flat.get(child)
                flat[child] = {**existing, **value} if isinstance(existing, Mapping) and isinstance(value, Mapping) else value  # type: ignore[dict-item]
        else:
            flat[full] = source
    return flat


def role_source(theme: Theme, where: str, source: RoleSource) -> Style:
    """*source* as a :class:`Style` of unresolved values: a function role is called with *theme*."""
    if callable(source):
        try:
            source = source(theme)
        except AttributeError as error:
            raise ThemeError(f"{where}: {error}") from None
    if not isinstance(source, (Style, Mapping, str)):
        from .roles import Role

        hint = (f"; give {source.name!r}'s look as its style (role.style) or its source (role.source)"
                if isinstance(source, Role) else "")
        raise ThemeError(f"{where}: expected a mapping of CSS properties, got {type(source).__name__}{hint}")
    return Style(source)


def palette_paint(theme: Theme, value: object) -> Color | None:
    """The palette color *value* names (``"accent"``, ``"tiger.shade"``, a group's name for its ``base``), or None.

    A CSS color's own name wins, so ``"red"`` stays red even when the palette has a ``red``.
    """
    if not isinstance(value, str) or not (text := value.strip()) or text not in theme.palette:
        return None
    try:
        parse_color(text)
    except ValueError:
        return theme.palette[text]
    return None


def _text(value: object) -> str:
    return value.svg_value() if isinstance(value, Color) else str(value)


def resolve_role(theme: Theme, name: str, source: RoleSource, where: str | None = None, *,
                 specials: dict[str, Any] | None = None) -> Style:
    """Resolve one role's source against *theme* into a :class:`~vecscript.model.attributes.Style`.

    Errors start with *where*, by default ``roles.<name>``. With *specials*, the role's ``effect`` and its
    gradient or pattern paints are checked and collected there (``"effect"``: a ``RoleEffect`` or None,
    ``"path-effect"``: a ``RolePathEffect`` or None, ``"paints"``: property to ``RolePaint``) and each paint property becomes ``url(#role-<name>-<property>)``;
    without, they are errors (hover styles and parsed sheets take plain CSS only).
    """
    where = f"roles.{name}" if where is None else where
    style: dict[str, object] = {}
    for prop, raw in role_source(theme, where, source).items():
        if prop in (EFFECT_KEY, PATH_EFFECT_KEY) or (prop in PAINT_SPEC_PROPERTIES and is_paint_spec(raw)):
            _special(theme, name, where, prop, raw, style, specials)
            continue
        check_property(f"{where}.{prop}", prop)
        named = palette_paint(theme, raw) if prop in PAINT_PROPERTIES else None
        value = named if named is not None else resolve_value(theme, f"{where}.{prop}", raw)
        if isinstance(value, bool) or not isinstance(value, (str, int, float, Color)):
            raise ThemeError(f"{where}.{prop}: unsupported value {value!r}")
        check_value(f"{where}.{prop}", prop, value, palette=theme.palette)
        if prop in LENGTH_PROPERTIES and isinstance(value, (int, float)):
            value = f"{value:g}px"
        style[prop] = value
        if isinstance(value, Color) and value.a < 1 and prop in OPACITY_PROPERTIES:
            style[OPACITY_PROPERTIES[prop]] = value.a
    return Style(style)
