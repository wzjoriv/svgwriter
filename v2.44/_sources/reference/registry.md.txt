# Registries

Everything svgwriter looks up by name lives in a registry under `svg.registry.<kind>`.
{doc}`../development/registries` lists every registry, what one entry is and where it shows up; the
{doc}`extending guides <../guides/extending/index>` walk through writing entries and shipping them in a package.

## The shared API

Every registry is a `Registry`: `name=` and `replace=` on registering, then `list()`, `get(name)` and
`unregister(name)`. An unknown name raises `svg.errors.UnknownNameError` with the closest names.

```{eval-rst}
.. autoclass:: svgwriter.registry.Registry
   :members: register, list, get, find, unregister

.. autoclass:: svgwriter.Catalog
   :members: list, get, find

.. automodule:: svgwriter.library.registry
   :members:

.. autoclass:: svgwriter.model.color._registry.SpaceRegistry
   :members: __call__, add

.. autoclass:: svgwriter.model.color._registry.ProfileRegistry
   :members: __call__, add
```
