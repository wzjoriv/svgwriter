"""
Catalogs of the registries without a module of their own: ``svg.animations``, ``svg.callouts``,
``svg.converters``, ``svg.events``, ``svg.interpolators`` and ``svg.shapes3d``.

Each is a read-only :class:`~svgwriter.Catalog` of ``svg.registry.<kind>``: ``list()``, ``get(name)``,
``swatches()`` and the entries as attributes.

Examples
--------
>>> import svgwriter as svg
>>> "fade_in" in svg.animations.list(), "click" in svg.events, svg.shapes3d.get("box") is svg.registry.shape3d.get("box")
(True, True, True)
"""

from __future__ import annotations

from typing import Any, Final

from .._internal import _presets
from .._internal._registry import Catalog
from .paths import OUTLINES

__all__ = ["animations", "callouts", "converters", "events", "interpolators", "shapes3d"]

animations: Final[Catalog[Any]] = Catalog(_presets.ANIMATIONS)
"""Keyframe and per-frame animations by name, as ``el.animate.<name>()`` takes them."""
callouts: Final[Catalog[Any]] = Catalog(OUTLINES)
"""Callout outlines by name, as ``svg.Callout(shape=)`` takes them."""
converters: Final[Catalog[Any]] = Catalog(_presets.CONVERTERS)
"""Converters between documents and Python objects, as ``doc.to_object(name)`` takes them."""
events: Final[Catalog[Any]] = Catalog(_presets.EVENTS)
"""Events that start animations, as ``el.animate.on(name)`` takes them."""
interpolators: Final[Catalog[Any]] = Catalog(_presets.INTERPOLATORS)
"""Interpolators by name, as ``svg.ops.interpolate`` and tweens use them."""
shapes3d: Final[Catalog[Any]] = Catalog(_presets.SHAPES3D)
"""3D meshes by name, as ``svg.scene3d.<name>()`` makes them."""


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
