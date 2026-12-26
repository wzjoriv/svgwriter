# Geometry operations and rendering

Boolean operations, measurement, text outlines and rendering, backed by skia.

Font families are `vs.Typeface` (documented below), with its `Face` objects and `FaceMetrics` here,
registered by name in `vs.registry.font`; see [Typography](../guides/text.md#typography). `Document.embed_fonts`
writes the faces a document uses as `@font-face` rules.

```{eval-rst}
.. automodule:: vecscript.ops
   :members:

.. autoclass:: vecscript.Typeface
   :members:
```
