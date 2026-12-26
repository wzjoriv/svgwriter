# Formats

`vs.formats` is the catalog of file formats: `list()`, `get(name)`, `find(name)`, `writer(path)`,
`reader(path)`, `writers()`, `readers()`, `detect(data)` and `identify(data)` are the methods of the
`FormatRegistry` below. Subclassing `Format` adds a format; see
[Formats, converters and renderers](../guides/extending/formats.md) and the [Export guide](../guides/export.md).

```{eval-rst}
.. autoclass:: vecscript.formats.Format
   :members:

.. autoclass:: vecscript.formats.FormatRegistry
   :members:
```
