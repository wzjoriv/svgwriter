"""Registries of presets, one per kind, each preset found by name.

Every kind is a registry: animations, behaviors, shapes, patterns, filters, gradients, markers,
effects, interactions, path effects, interpolators, converters, renderers and command-line commands register by
decorator (bare, or with ``name=`` and ``replace=``), themes, project presets and formats by a call with
the instance (``svg.registry.theme(theme)``; a :class:`~svgwriter.Format` subclass registers itself), sizes by a call (``svg.registry.size(name, width, height)``), events by a call
(``svg.registry.event(name, svg="mousedown")``) and fonts by a call with files or folders (``svg.registry.font(path)``);
components (``svg.registry.component``) are element subclasses, which join when the class is defined; each has ``list()``, ``get(name)`` and ``unregister(name)``. A
taken name raises an error naming its owner, built-in presets included; ``replace=True`` replaces one on
purpose. Registered patterns, filters, gradients, markers and effects join their catalogues
(``svg.patterns``, ``svg.filters``, ``svg.gradients``, ``svg.markers``, ``svg.effects``) beside the
built-in ones, and registered themes, renderers and formats join ``svg.themes``, ``svg.renderers`` and
``svg.formats``. Packages add presets through the ``svgwriter.<kind>`` entry-point groups (see
:class:`~svgwriter.Registry`).

Example
-------
>>> import svgwriter as svg
>>> @svg.registry.animation
... def lift(motion: svg.Motion, *, height: float = 8) -> svg.Motion:
...     return motion.move_by(0, -height)
>>> _ = svg.rect(0, 0, 4, 4).animate.lift(height=2)
>>> "lift" in svg.registry.animation.list()
True
>>> _ = svg.registry.animation.unregister("lift")
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from ..._internal._commands import COMMANDS
from ..._internal._component import COMPONENTS, ComponentRegistry
from ..._internal._presets import (
    ANIMATIONS,
    BEHAVIORS,
    CONVERTERS,
    EFFECTS,
    EVENTS,
    FILTERS,
    FONTS,
    GRADIENTS,
    INTERACTIONS,
    INTERPOLATORS,
    KINDS,
    MARKERS,
    PATH_EFFECTS,
    PATTERNS,
    SHAPES,
    SIZES,
    AnimationPresets,
    BehaviorPresets,
    ConverterPresets,
    DefinitionPresets,
    EffectPresets,
    Event,
    EventPresets,
    FontPresets,
    InteractionPresets,
    InterpolatorPresets,
    PathEffectPresets,
    ShapePresets,
    SizePresets,
)

animation: Final = ANIMATIONS
behavior: Final = BEHAVIORS
shape: Final = SHAPES
size: Final = SIZES
pattern: Final = PATTERNS
filter: Final = FILTERS  # noqa: A001
gradient: Final = GRADIENTS
marker: Final = MARKERS
effect: Final = EFFECTS
interaction: Final = INTERACTIONS
path_effect: Final = PATH_EFFECTS
interpolator: Final = INTERPOLATORS
font: Final = FONTS
event: Final = EVENTS
converter: Final = CONVERTERS
command: Final = COMMANDS
component: Final = COMPONENTS

if TYPE_CHECKING:
    from ...formats import FormatRegistry
    from ...model.theme.theme import THEMES as theme
    from ...motion.video.animation import RENDERERS as renderer
    from ...tools.project import ProjectPresets

    format: FormatRegistry  # noqa: A001
    project_preset: ProjectPresets

_LAZY: Final = {
    "format": ("svgwriter.formats._format", "FORMATS"),
    "theme": ("svgwriter.model.theme.theme", "THEMES"),
    "renderer": ("svgwriter.motion.video.animation", "RENDERERS"),
    "project_preset": ("svgwriter.tools.project._presets", "PROJECT_PRESETS"),
}

__all__ = [
    "KINDS",
    "AnimationPresets",
    "BehaviorPresets",
    "ComponentRegistry",
    "ConverterPresets",
    "DefinitionPresets",
    "EffectPresets",
    "Event",
    "EventPresets",
    "FontPresets",
    "InteractionPresets",
    "InterpolatorPresets",
    "PathEffectPresets",
    "ShapePresets",
    "SizePresets",
    "animation",
    "behavior",
    "command",
    "component",
    "converter",
    "effect",
    "event",
    "filter",
    "font",
    "format",
    "gradient",
    "interaction",
    "interpolator",
    "marker",
    "path_effect",
    "pattern",
    "project_preset",
    "renderer",
    "shape",
    "size",
    "theme",
]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402


def __getattr__(name: str) -> Any:
    """The registries whose modules import later than this one (formats, themes, renderers, project presets)."""
    if name in _LAZY:
        import importlib

        module_name, attribute = _LAZY[name]
        return getattr(importlib.import_module(module_name), attribute)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__dir__ = _public_dir(globals(), _LAZY)
