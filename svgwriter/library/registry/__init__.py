"""Registries of presets, one per kind, each preset found by name.

Every kind is a registry: animations, behaviors, shapes, patterns, filters, gradients, markers,
effects, interactions, path effects, interpolators and converters register by decorator (bare, or with ``name=``
and ``replace=``), sizes by a call (``svg.registry.size(name, width, height)``), events by a call
(``svg.registry.event(name, svg="mousedown")``) and fonts by a call with files or folders (``svg.registry.font(path)``); each has ``list()``, ``get(name)`` and ``unregister(name)``. A
taken name raises an error naming its owner, built-in presets included; ``replace=True`` replaces one on
purpose. Registered patterns, filters, gradients, markers and effects join their catalogues
(``svg.patterns``, ``svg.filters``, ``svg.gradients``, ``svg.markers``, ``svg.effects``) beside the
built-in ones. Packages add presets through the ``svgwriter.<kind>`` entry-point groups (see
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

from typing import Final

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

__all__ = [
    "KINDS",
    "AnimationPresets",
    "BehaviorPresets",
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
    "converter",
    "effect",
    "event",
    "filter",
    "font",
    "gradient",
    "interaction",
    "interpolator",
    "marker",
    "path_effect",
    "pattern",
    "shape",
    "size",
]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
