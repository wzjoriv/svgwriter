"""Registries of presets, one per kind, each preset found by name.

Every kind is a registry: animations (keyframe and per-frame), shapes, patterns, filters, gradients, markers,
effects, interactions, path effects, interpolators, converters, renderers, 3D shapes (``shape3d``),
materials, 3D model file formats (``mesh_format``), map data providers (``map_provider``) and 3D renderers (``renderer3d``) register by decorator (bare, or with ``name=`` and ``replace=``), themes, project presets and formats by a call with
the instance (``vs.registry.theme(theme)``; a :class:`~vecscript.formats.Format` subclass registers itself), sizes by a call (``vs.registry.size(name, width, height)``), color spaces by a call
(``vs.registry.color_space(name, to_xyz=, from_xyz=, channels=)``), clipboard formats by a call
(``vs.registry.clipboard_format(mime, windows=, format=, wrap=)``), ICC profiles by a call
(``vs.registry.profile(name, path)``), colormaps by a call (``vs.registry.colormap(colormap, name="heat")``), icons by decorator
(``@vs.registry.icon(name="brand.logo")``), events by a call
(``vs.registry.event(name, svg_event="mousedown")``) and fonts by a call with files or folders (``vs.registry.font(path)``);
components (``vs.registry.component``) are element subclasses, which join when the class is defined; each has ``list()``, ``get(name)`` and ``unregister(name)``. A
taken name raises an error naming its owner, built-in presets included; ``replace=True`` replaces one on
purpose. Registered patterns, filters, gradients, markers and effects join their catalogs
(``vs.patterns``, ``vs.filters``, ``vs.gradients``, ``vs.markers``, ``vs.effects``) beside the
built-in ones, and registered themes, renderers and formats join ``vs.themes``, ``vs.renderers`` and
``vs.formats``; registered 3D renderers join ``vs.scene3d.renderers``; registered colormaps join ``vs.colors.colormaps`` and registered icons ``vs.icons``. Packages add presets through the ``vecscript.<kind>`` entry-point groups (see
:class:`~vecscript.registry.Registry`).

Example
-------
>>> import vecscript as vs
>>> @vs.registry.animation
... def lift(motion: vs.types.Motion, *, height: float = 8) -> vs.types.Motion:
...     return motion.translate(0, -height)
>>> _ = vs.rect(0, 0, 4, 4).animate.lift(height=2)
>>> "lift" in vs.registry.animation.list()
True
>>> _ = vs.registry.animation.unregister("lift")

The kinds come in four groups, listed by tag: ``"components"`` (things that reopen as themselves),
``"presets"`` (ready-made looks and pieces), ``"effects"`` (what changes and moves them) and ``"platform"``
(files, fonts, colors and rendering):

>>> vs.registry.list("components")
['component', 'icon']
"""

from __future__ import annotations

import builtins
from typing import TYPE_CHECKING, Any, Final

from ..._internal import _presets
from ..._internal._component import COMPONENTS as _COMPONENTS
from ..._internal._registry import Registry
from ...model.color import PROFILES as _PROFILES
from ...model.color import SPACES as _SPACES
from ...model.color.colormap import COLORMAP_REGISTRY as _COLORMAPS

animation: Final = _presets.ANIMATIONS
shape: Final = _presets.SHAPES
size: Final = _presets.SIZES
pattern: Final = _presets.PATTERNS
filter: Final = _presets.FILTERS  # noqa: A001
gradient: Final = _presets.GRADIENTS
marker: Final = _presets.MARKERS
effect: Final = _presets.EFFECTS
interaction: Final = _presets.INTERACTIONS
path_effect: Final = _presets.PATH_EFFECTS
interpolator: Final = _presets.INTERPOLATORS
font: Final = _presets.FONTS
event: Final = _presets.EVENTS
converter: Final = _presets.CONVERTERS
component: Final = _COMPONENTS
color_space: Final = _SPACES
profile: Final = _PROFILES
colormap: Final = _COLORMAPS
shape3d: Final = _presets.SHAPES3D
material: Final = _presets.MATERIALS
mesh_format: Final = _presets.MESH_FORMATS
map_provider: Final = _presets.MAP_PROVIDERS
renderer3d: Final = _presets.RENDERERS3D

if TYPE_CHECKING:
    from ...formats import FormatRegistry
    from ...model.theme.theme import THEMES as theme
    from ...motion.video._animation import RENDERERS as renderer
    from ...motion.video._backends import VIDEO_BACKENDS as video_backend
    from ...tools.clipboard import ClipboardFormats
    from ...tools.project import Preset
    from ..icons import ICONS as icon
    from ..paths import OUTLINES as callout

    format: FormatRegistry  # noqa: A001
    clipboard_format: ClipboardFormats
    project_preset: Registry[Preset]

_TAGS: Final = {
    "components": ("component", "icon"),
    "presets": ("callout", "colormap", "gradient", "marker", "material", "pattern", "project_preset", "shape",
                "shape3d", "size", "theme"),
    "effects": ("animation", "effect", "event", "filter", "interaction", "interpolator", "path_effect"),
    "platform": ("clipboard_format", "color_space", "converter", "font", "format", "map_provider", "mesh_format", "profile",
                 "renderer", "renderer3d", "video_backend"),
}
"""The kinds of registry by tag."""


def list(tag: str | None = None) -> builtins.list[str]:  # noqa: A001
    """The kinds of registry, alphabetically: each is ``vs.registry.<kind>``.

    Parameters
    ----------
    tag : str, optional
        Only the kinds with this tag: ``"components"``, ``"presets"``, ``"effects"`` or ``"platform"``.
        Defaults to None, every kind.

    Returns
    -------
    list of str
        The kind names.

    Raises
    ------
    UnknownNameError
        If *tag* is not one of the four.

    Examples
    --------
    >>> import vecscript as vs
    >>> vs.registry.list("effects")[:3]
    ['animation', 'effect', 'event']
    >>> len(vs.registry.gradient.list()) > 0
    True
    """
    if tag is None:
        return sorted(kind for kinds in _TAGS.values() for kind in kinds)
    if tag not in _TAGS:
        from ..._internal._errors import UnknownNameError

        raise UnknownNameError(f"unknown registry tag {tag!r}; the tags are {', '.join(map(repr, _TAGS))}")
    return sorted(_TAGS[tag])


_LAZY: Final = {
    "format": ("vecscript.formats._format", "FORMATS"),
    "theme": ("vecscript.model.theme.theme", "THEMES"),
    "renderer": ("vecscript.motion.video._animation", "RENDERERS"),
    "callout": ("vecscript.library.paths", "OUTLINES"),
    "icon": ("vecscript.library.icons", "ICONS"),
    "clipboard_format": ("vecscript.tools.clipboard._format", "CLIPBOARD_FORMATS"),
    "project_preset": ("vecscript.tools.project._presets", "PROJECT_PRESETS"),
    "video_backend": ("vecscript.motion.video._backends", "VIDEO_BACKENDS"),
}

__all__ = [
    "animation",
    "callout",
    "clipboard_format",
    "color_space",
    "component",
    "converter",
    "effect",
    "event",
    "filter",
    "font",
    "format",
    "gradient",
    "icon",
    "interaction",
    "interpolator",
    "list",
    "map_provider",
    "marker",
    "material",
    "mesh_format",
    "path_effect",
    "pattern",
    "profile",
    "project_preset",
    "colormap",
    "renderer",
    "renderer3d",
    "shape",
    "shape3d",
    "size",
    "theme",
    "video_backend",
]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

_MOVED = {"Event": "Event", "Space": "ColorSpaceDefinition"}
"""Entry classes that live in ``vs.types``, for the error naming their place."""


def __getattr__(name: str) -> Any:
    """The registries whose modules import later than this one (formats, themes, renderers, project presets)."""
    if name in _LAZY:
        import importlib

        module_name, attribute = _LAZY[name]
        return getattr(importlib.import_module(module_name), attribute)
    import difflib

    if name == "ramp":
        raise AttributeError("vs.registry.ramp is gone; use vs.registry.colormap", name=name)
    close = difflib.get_close_matches(name, __all__, n=1)
    hint = f"; it is vs.types.{_MOVED[name]}" if name in _MOVED else f"; did you mean {close[0]!r}?" if close else ""
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}{hint}")


__dir__ = _public_dir(globals(), _LAZY, hidden=("Registry",))
