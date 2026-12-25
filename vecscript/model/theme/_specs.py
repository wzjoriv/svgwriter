"""
Role effects, path effects and paints: the ``effect`` and ``path-effect`` keys and gradient or pattern fills,
checked when a theme is made and built against a theme when a document is written.
"""

from __future__ import annotations

import importlib
import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from ..._internal._constants import ROLE_CLASS_PREFIX
from ..._internal._messages import suggest
from ...errors import ThemeError
from ._constants import EFFECT_LIBRARY, PAINT_KINDS, PATH_EFFECT_LIBRARY, RESERVED_ROLE_KEYS

if TYPE_CHECKING:
    from ..elements.core import Element
    from .theme import Theme

__all__ = ["RoleEffect", "RolePaint", "RolePathEffect", "child_role_error", "is_paint_spec", "resolved_options",
           "paint_id", "role_effect", "role_paint", "role_path_effect"]

_NAME = "name"
_NONE = "none"


def _options(where: str, function: Callable[..., Any], label: str, options: Mapping[str, object],
             skip: int) -> None:
    """Raise ThemeError for an option *function* does not take, suggesting the closest one."""
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
        return
    parameters = list(signature.parameters.values())[skip:]
    forwards = any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters)
    names = [p.name for p in parameters if p.kind not in (inspect.Parameter.VAR_POSITIONAL,
                                                           inspect.Parameter.VAR_KEYWORD)]
    for key in options:
        if key in names:
            continue
        hint = suggest(key, names)
        if not forwards or hint:  # extra keywords pass on (as attributes), unless they look like a typo
            raise ThemeError(f"{where}: {label} has no option {key!r}{hint}")


def _option_value(where: str, value: object) -> object:
    from ..color.color import Color

    if isinstance(value, (bool, int, float, str, Color)):
        return value
    raise ThemeError(f"{where}: unsupported option value {value!r}; use text, a number, true/false or a color")


def resolved_options(theme: Theme, where: str, options: Mapping[str, object]) -> dict[str, object]:
    """Options with ``{palette.name}`` references and ``=`` expressions resolved against *theme*."""
    from ._resolve import resolve_value

    return {key: resolve_value(theme, f"{where}.{key}", value) if isinstance(value, str) else value
            for key, value in options.items()}


@dataclass(frozen=True)
class RoleEffect:
    """An effect a role applies to each of its elements: a registered effect (or filter) name and its options."""

    name: str
    options: Mapping[str, object] = field(default_factory=dict)

    def data(self) -> str | dict[str, object]:
        """The effect as a theme file writes it: the name alone, or a table with ``name`` and the options."""
        return {_NAME: self.name, **self.options} if self.options else self.name

    def filter(self) -> Callable[..., Element] | None:
        """The filter preset behind the effect when it is one, built once per role and shared; else None."""
        from ..._internal._presets import EFFECTS

        return EFFECTS.filter_of(self.name)

    def build_filter(self, theme: Theme, where: str) -> Element:
        """The shared filter for the role, built inside *theme*."""
        preset = self.filter()
        assert preset is not None
        with theme:
            return preset(**resolved_options(theme, where, self.options))

    def apply(self, element: Element, theme: Theme, where: str) -> None:
        """Run the effect on *element* inside *theme*."""
        from ..._internal._presets import EFFECTS

        effect = EFFECTS.get(self.name)
        with theme:
            effect(element, **resolved_options(theme, where, self.options))


@dataclass(frozen=True)
class RolePathEffect:
    """A path effect a role reshapes each of its shapes with: a registered path effect name and its options."""

    name: str
    options: Mapping[str, object] = field(default_factory=dict)

    def data(self) -> str | dict[str, object]:
        """The path effect as a theme file writes it: the name alone, or a table with ``name`` and the options."""
        return {_NAME: self.name, **self.options} if self.options else self.name

    def apply(self, element: Element, theme: Theme, where: str) -> Element:
        """A new ``<path>``: *element* reshaped by the effect, as ``element.path_effect(name, **options)`` makes it."""
        with theme:
            return element.path_effect(self.name, **resolved_options(theme, where, self.options))  # type: ignore[attr-defined,no-any-return]


@dataclass(frozen=True)
class RolePaint:
    """A gradient or pattern a role paints with: a preset kind, name and options, or a paint element."""

    kind: str
    name: str | None = None
    options: Mapping[str, object] = field(default_factory=dict)
    element: Element | None = field(default=None, compare=False)

    def data(self) -> dict[str, object]:
        """The paint as a theme file writes it: ``{gradient = "theme", angle = 90}``."""
        if self.element is not None:
            raise ThemeError("a role paint given as an element cannot be written to a theme file; "
                             "use a preset such as {'gradient': 'theme'}")
        return {self.kind: self.name, **self.options}

    def build(self, theme: Theme, where: str) -> Element:
        """A fresh paint element for a document written with *theme*."""
        if self.element is not None:
            return self.element.clone()
        from ..._internal._presets import KINDS

        with theme:
            return KINDS[self.kind].get(self.name)(**resolved_options(theme, where, self.options))  # type: ignore[arg-type]

    def __repr__(self) -> str:
        if self.element is not None:
            return f"RolePaint(<{self.element.tag}>)"
        return f"RolePaint({self.data()!r})"


def role_effect(where: str, value: object) -> RoleEffect | None:
    """The effect a role's ``effect`` value names: ``"drop_shadow"`` or ``{"name": "drop_shadow", "blur": 4}``.

    ``"none"`` gives None (no effect, for a variant that drops one). Unknown names and options suggest close ones.
    """
    from ..._internal._presets import EFFECTS

    name, options = _named(where, value, '{name = "drop_shadow", blur = 4}')
    if name == _NONE and not options:
        return None
    importlib.import_module(EFFECT_LIBRARY)
    effect = EFFECTS.find(name)
    if effect is None:
        raise ThemeError(f"{where}: unknown effect {name!r}{suggest(name, EFFECTS.list())}")
    options = {key: _option_value(f"{where}.{key}", item) for key, item in options.items()}
    _options(where, effect, f"effect {name!r}", options, 1)
    return RoleEffect(name, MappingProxyType(options))


def _named(where: str, value: object, example: str) -> tuple[str, dict[str, object]]:
    """The name and options of an effect value: ``"name"`` or a table ``{name = "...", option = ...}``."""
    if isinstance(value, str):
        return value, {}
    if isinstance(value, Mapping):
        options = dict(value)
        name = options.pop(_NAME, None)
        if isinstance(name, str):
            return name, options
        if _NAME not in value:
            raise child_role_error(where, "name", example)
        raise ThemeError(f"{where}: an effect table needs a name, like {example}")
    raise ThemeError(f"{where}: expected an effect name or a table with a name, got {value!r}")


def role_path_effect(where: str, value: object) -> RolePathEffect | None:
    """The path effect a role's ``path-effect`` value names: ``"roughen"`` or ``{"name": "roughen", "deviation": 2}``.

    ``"none"`` gives None (a variant that drops one). Unknown names and options suggest close ones.
    """
    from ..._internal._presets import PATH_EFFECTS

    name, options = _named(where, value, '{name = "roughen", deviation = 2}')
    if name == _NONE and not options:
        return None
    importlib.import_module(PATH_EFFECT_LIBRARY)
    effect = PATH_EFFECTS.find(name)
    if effect is None:
        raise ThemeError(f"{where}: unknown path effect {name!r}{suggest(name, PATH_EFFECTS.list())}")
    options = {key: _option_value(f"{where}.{key}", item) for key, item in options.items()}
    _options(where, effect, f"path effect {name!r}", options, 1)
    return RolePathEffect(name, MappingProxyType(options))


def is_paint_spec(value: object) -> bool:
    """Whether a role property value is a gradient or pattern (a preset table or a paint element), not a color."""
    from ..elements.core import Element

    return isinstance(value, Mapping) or isinstance(value, Element)


def role_paint(where: str, value: object) -> RolePaint:
    """The paint a role property names: ``{"gradient": "theme", "angle": 90}``, ``{"pattern": "dots"}`` or an element.

    Raises ThemeError for anything else, an unknown preset or an option it does not take.
    """
    from ..._internal._presets import KINDS
    from ..elements import LinearGradient, Pattern, RadialGradient
    from ..elements.core import Element

    if isinstance(value, Element):
        if not isinstance(value, (LinearGradient, RadialGradient, Pattern)):
            raise ThemeError(f"{where}: a role paint is a gradient or a pattern, not <{value.tag}>")
        return RolePaint(value.tag, element=value)
    if not isinstance(value, Mapping):
        raise ThemeError(f"{where}: expected a color, a gradient or a pattern, got {value!r}")
    options = dict(value)
    kinds = [kind for kind in PAINT_KINDS if kind in options]
    if not kinds:
        raise child_role_error(where, " or ".join(PAINT_KINDS), '{gradient = "theme"}')
    if len(kinds) != 1:
        raise ThemeError(f"{where}: a paint table names one preset, like {{gradient = \"theme\"}} or "
                         f"{{pattern = \"dots\"}}; got keys {sorted(options)}")
    kind = kinds[0]
    name = options.pop(kind)
    if not isinstance(name, str):
        raise ThemeError(f"{where}.{kind}: expected a preset name, got {name!r}")
    importlib.import_module(PAINT_KINDS[kind])
    registry = KINDS[kind]
    preset = registry.find(name)
    if preset is None:
        raise ThemeError(f"{where}: unknown {kind} {name!r}{suggest(name, registry.list())}")
    options = {key: _option_value(f"{where}.{key}", item) for key, item in options.items()}
    _options(where, preset, f"{kind} {name!r}", options, 0)
    return RolePaint(kind, name, MappingProxyType(options))


def child_role_error(where: str, wanted: str, example: str) -> ThemeError:
    """The error for a table under a reserved role key (*where* ends with it) that holds no *wanted* key: it reads
    like a child role, which those keys cannot name.

    Examples
    --------
    >>> from vecscript.model.theme._specs import child_role_error
    >>> message = str(child_role_error("roles.box.fill", "gradient or pattern", '{gradient = "theme"}'))
    >>> message.split(";")[0]
    'roles.box.fill: this table has no gradient or pattern key, so it looks like a child role'
    >>> message.split(". ")[-1]
    "The reserved keys are 'effect', 'path-effect', 'path_effect', 'fill', 'stroke'; give the child role another name"
    """
    key = where.rpartition(".")[2]
    return ThemeError(f"{where}: this table has no {wanted} key, so it looks like a child role; but {key!r} is a "
                      f"reserved role key whose table holds its own options, like {example}. The reserved keys are "
                      f"{', '.join(map(repr, RESERVED_ROLE_KEYS))}; give the child role another name")


def paint_id(role: str, prop: str) -> str:
    """The id of the definition a role's gradient or pattern *prop* is written as: ``role-card-fill``."""
    return f"{ROLE_CLASS_PREFIX}{role.replace('.', '-')}-{prop}"
