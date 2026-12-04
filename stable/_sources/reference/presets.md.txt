# Preset libraries

Ready-made patterns, gradients, filters, markers and effects; see the [Presets guide](../guides/presets.md)
for pictures of each. `@svg.registry.pattern`, `filter`, `gradient`, `marker` and `effect` (documented
under [Composite shapes and effects](paths.md)) add your own to these catalogues' registries; `@svg.registry.interpolator` adds how two values blend.

```{eval-rst}
.. automodule:: svgwriter.library.patterns
   :members:

.. automodule:: svgwriter.library.gradients
   :members:

.. automodule:: svgwriter.library.filters
   :members:

.. automodule:: svgwriter.library.markers
   :members:

.. automodule:: svgwriter.library.colors
   :members:

.. automodule:: svgwriter.library.effects
   :members:

.. automodule:: svgwriter.library.interpolators
   :members:
```

## Registries

Every registry lives under `svg.registry.<kind>` (the preset kinds, `theme`, `format`, `renderer`,
`project_preset` and `command`) and is a `Registry`; see [Extending svgwriter](../guides/extending.md).
The catalogues `svg.themes`, `svg.renderers` and `svg.project.presets` are `Catalogue` views that look
entries up.

```{eval-rst}
.. autoclass:: svgwriter.Registry
   :members: register, list, get, unregister, find

.. autoclass:: svgwriter.Catalogue
   :members: list, get, find

```
