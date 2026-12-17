# Registries

Everything svgwriter looks up by name lives in a registry under `svg.registry.<kind>`. Each one takes the
built-in entries and yours alike; the [extending guide](../guides/extending.md) walks through writing
entries and shipping them in a package.

| Kind | Add one with | An entry is | Shows up in |
| --- | --- | --- | --- |
| `animation` | `@svg.registry.animation` (`per_frame=True` for a per-frame animation) | `f(motion, *, option=...) -> Motion`, or `f(element, seconds, *, option=...)` | `el.animate.<name>()` |
| `callout` | `@svg.registry.callout` | `outline(box, tail, radius)` returning a path | `svg.Callout(shape=name)`, `svg.paths.callout(shape=name)` |
| `component` | `@svg.component`, or subclassing a component | an element class or function saved with its arguments | `svg.components.<name>`, reopened files |
| `converter` | `@svg.registry.converter` | an `svg.Converter` subclass | `doc.add(obj)`, `Document.from_object`, `doc.to(name)`, `doc.draw_on(target)` |
| `effect` | `@svg.registry.effect` | `f(element, *, option=...)` styling any element | `el.effect.<name>()`, `svg.effects` |
| `event` | `svg.registry.event(name, svg="mousedown")` | an `svg.registry.Event` | `el.animate.on(name)` |
| `filter` | `@svg.registry.filter` | a function returning an `svg.Filter` | `svg.filters.<name>()`, `filter=` |
| `font` | `svg.registry.font(path, name=None)` | font families from files, folders or bytes | `font_family=`, `svg.fonts` |
| `format` | subclassing `svg.Format` | a file format | `doc.save("x.ext")`, `Document.open`, `svg.formats` |
| `gradient` | `@svg.registry.gradient` | a function returning a gradient | `svg.gradients.<name>()`, `fill=` |
| `interaction` | `@svg.registry.interaction` | `f(element, *, option=...)` responding to the pointer | `el.interact.<name>()`, `svg.interactions` |
| `interpolator` | `@svg.registry.interpolator(kind=..., attribute=...)` | `f(a, b, t) -> value` | `svg.interpolate`, `el.animate.tween`, morphs |
| `marker` | `@svg.registry.marker` | a function returning an `svg.Marker` | `svg.markers.<name>()`, `marker_end=` |
| `path_effect` | `@svg.registry.path_effect` (`fills=True` for outlines to fill) | `f(data, *, option=...) -> PathData` | `el.path_effect(name)`, `svg.path_effects` |
| `pattern` | `@svg.registry.pattern` | a function returning an `svg.Pattern` | `svg.patterns.<name>()`, `fill=` |
| `project_preset` | `svg.registry.project_preset(preset)` | an `svg.project.Preset` starter folder | `svgwriter new --preset`, `svg.project.presets` |
| `renderer` | `@svg.registry.renderer` | `f(document, seconds)` returning PNG bytes or an RGBA array | `svgwriter animate --renderer`, `svg.renderers` |
| `shape` | `@svg.registry.shape` (`role=` for its theme role) | a function returning an element | `svg.registry.shape.get(name)`, `svgwriter shapes` |
| `size` | `svg.registry.size(name, width, height)` | a page size | `Document(size=name)`, `svg.sizes` |
| `theme` | `svg.registry.theme(theme)` | an `svg.Theme` | `Document(theme=name)`, `svg.themes` |

The colour registries live under `svg.colors`:

| Registry | Add one with | An entry is | Shows up in |
| --- | --- | --- | --- |
| `svg.colors.spaces` | `svg.colors.spaces(name, to_xyz=, from_xyz=, channels=)` | an `svg.colors.Space` | every `space=` |
| `svg.colors.profiles` | `svg.colors.profiles.add(name, profile)` | an ICC profile (path, bytes or `lcms2.Profile`), loaded on first use | every `profile=` and `icc=` |

## The shared API

Every registry is a `Registry`: `name=` and `replace=` on registering, then `list()`, `get(name)` and
`unregister(name)`. An unknown name raises `svg.errors.UnknownNameError` with the closest names.

```{eval-rst}
.. autoclass:: svgwriter.Registry
   :members: register, list, get, find, unregister

.. autoclass:: svgwriter.Catalogue
   :members: list, get, find

.. automodule:: svgwriter.library.registry
   :members:

.. autoclass:: svgwriter.model.color._registry.SpaceRegistry
   :members: __call__, add

.. autoclass:: svgwriter.model.color._registry.ProfileRegistry
   :members: add

.. autoclass:: svgwriter.library.colors.Space
```
