"""
Preset registries, one per kind: animations, keyframe and per-frame (``element.animate``), shapes, sizes, patterns,
filters, gradients, markers, effects, interactions, path effects, interpolators, fonts, events
(``element.animate.on``) and converters (Python objects in and out of documents).
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Final

from .._constants import (
    BUILTIN_EVENT_BACKS,
    BUILTIN_EVENTS,
    CONVERTER_LIBRARY,
    INTERPOLATOR_LIBRARY,
    LAZY_GRADIENTS,
    LAZY_MARKERS,
    LAZY_PATTERNS,
    LAZY_SHAPES,
    MAP_PROVIDER_LIBRARY,
    MATERIAL_LIBRARY,
    MESH_FORMAT_LIBRARY,
    PATH_EFFECT_LIBRARY,
    RENDERER_3D_LIBRARY,
    SHAPE_3D_LIBRARY,
)
from .._registry import Registry
from ._animations import AnimationPresets, is_per_frame, takes_progress
from ._catalog import BROWSING, browsing, catalog, catalog_sheet
from ._converters import Converter, ConverterPresets
from ._definitions import DefinitionPresets, _types
from ._effects import EffectPresets
from ._events import Event, EventPresets
from ._fonts import FontPresets
from ._interactions import InteractionPresets, PathEffectPresets
from ._interpolators import InterpolatorPresets
from ._shapes import ShapePresets
from ._sizes import SizePresets

if TYPE_CHECKING:
    from ...model.elements import Filter, LinearGradient, Marker, Pattern, RadialGradient

__all__ = [
    "BROWSING",
    "ANIMATIONS",
    "CONVERTERS",
    "EVENTS",
    "Converter",
    "ConverterPresets",
    "Event",
    "EventPresets",
    "EFFECTS",
    "FILTERS",
    "FONTS",
    "GRADIENTS",
    "INTERACTIONS",
    "INTERPOLATORS",
    "InterpolatorPresets",
    "KINDS",
    "PATH_EFFECTS",
    "PathEffectPresets",
    "InteractionPresets",
    "MAP_PROVIDERS",
    "MARKERS",
    "MATERIALS",
    "MESH_FORMATS",
    "PATTERNS",
    "RENDERERS3D",
    "SHAPES",
    "SHAPES3D",
    "SIZES",
    "AnimationPresets",
    "DefinitionPresets",
    "EffectPresets",
    "FontPresets",
    "ShapePresets",
    "SizePresets",
    "browsing",
    "is_per_frame",
    "takes_progress",
    "catalog",
    "catalog_sheet",
]

ANIMATIONS: Final = AnimationPresets("animation", lambda: [importlib.import_module(f"vecscript.{name}")
                                                           for name in ("model.elements._motion", "motion.video.per_frame")])
SHAPES: Final = ShapePresets("shape", lambda: [importlib.import_module(name) for name in LAZY_SHAPES])
SIZES: Final = SizePresets("size")
PATTERNS: Final[DefinitionPresets[Pattern]] = DefinitionPresets(
    "pattern", _types("Pattern"), lambda: [importlib.import_module(name) for name in LAZY_PATTERNS])
FILTERS: Final[DefinitionPresets[Filter]] = DefinitionPresets("filter", _types("Filter"))
GRADIENTS: Final[DefinitionPresets[LinearGradient | RadialGradient | Pattern]] = DefinitionPresets(
    "gradient", _types("LinearGradient", "RadialGradient", "Pattern"), lambda: [importlib.import_module(name) for name in LAZY_GRADIENTS])
MARKERS: Final[DefinitionPresets[Marker]] = DefinitionPresets(
    "marker", _types("Marker"), lambda: [importlib.import_module(name) for name in LAZY_MARKERS])
EFFECTS: Final = EffectPresets("effect", FILTERS)
INTERACTIONS: Final = InteractionPresets("interaction")
PATH_EFFECTS: Final = PathEffectPresets("path_effect", lambda: importlib.import_module(PATH_EFFECT_LIBRARY))
INTERPOLATORS: Final = InterpolatorPresets("interpolator", lambda: importlib.import_module(INTERPOLATOR_LIBRARY))
FONTS: Final = FontPresets("font")
ANIMATIONS.renamed.update(move_by="translate", move_to="place", show="appear", hide="disappear", uncreate="erase",
                          wipe="wipe_in", apply="pipe")
EFFECTS.renamed.update(embossed="embossed_metal", spotlight="spotlight_sweep")
EVENTS: Final = EventPresets(
    "event", lambda: [EVENTS._add(name, Event(name, token, BUILTIN_EVENT_BACKS.get(name)))
                       for name, token in BUILTIN_EVENTS.items()])
CONVERTERS: Final = ConverterPresets("converter", lambda: importlib.import_module(CONVERTER_LIBRARY))
SHAPES3D: Final[Registry[Callable[..., Any]]] = Registry("shape3d", lambda: importlib.import_module(SHAPE_3D_LIBRARY))
"""Mesh primitives by name (``box``, ``sphere``, ``plane``): functions returning a 3D mesh."""
MATERIALS: Final[Registry[Callable[..., Any]]] = Registry("material", lambda: importlib.import_module(MATERIAL_LIBRARY))
"""3D materials by name (``flat``, ``lambert``): classes, or functions, returning a material."""
MESH_FORMATS: Final[Registry[type]] = Registry("mesh_format", lambda: importlib.import_module(MESH_FORMAT_LIBRARY))
"""3D model file formats by name (``glb``, ``obj``, ``stl``): :class:`~vecscript.scene3d.MeshFormat` subclasses."""
MAP_PROVIDERS: Final[Registry[type]] = Registry("map_provider", lambda: importlib.import_module(MAP_PROVIDER_LIBRARY))
"""Map data providers by name (``osm``): :class:`~vecscript.geo.MapProvider` subclasses."""
RENDERERS3D: Final[Registry[Callable[..., Any]]] = Registry("renderer3d", lambda: importlib.import_module(RENDERER_3D_LIBRARY))
"""3D renderers by name (``vector``, ``raster``): functions turning a view's render job into its children."""
KINDS: Final[dict[str, Registry[Any]]] = {
    "animation": ANIMATIONS, "shape": SHAPES, "size": SIZES, "pattern": PATTERNS,
    "filter": FILTERS, "gradient": GRADIENTS, "marker": MARKERS, "effect": EFFECTS,
    "interaction": INTERACTIONS, "path_effect": PATH_EFFECTS, "interpolator": INTERPOLATORS,
    "font": FONTS, "event": EVENTS, "converter": CONVERTERS, "shape3d": SHAPES3D, "material": MATERIALS,
    "mesh_format": MESH_FORMATS, "renderer3d": RENDERERS3D,
    "map_provider": MAP_PROVIDERS}
