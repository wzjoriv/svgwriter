# Geometry operations and rendering

Boolean operations, measurement, text outlines and rendering, backed by skia.

Font families are `svg.Typeface` (documented below), with its `Face` objects and `FaceMetrics` here,
registered by name in `svg.registry.font`; see [Typography](../guides/text.md#typography). `Document.embed_fonts`
writes the faces a document uses as `@font-face` rules.

```{eval-rst}
.. automodule:: svgwriter.ops
   :members:

.. autoclass:: svgwriter.Typeface
   :members:
```
