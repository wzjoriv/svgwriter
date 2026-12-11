# Document

The document, its shortcuts and its export entry points.

```{eval-rst}
.. autoclass:: svgwriter.Document
   :members:
   :inherited-members: ElementFactory
   :special-members: __getitem__, __iter__, __len__, __iadd__
   :exclude-members: copy

   ``doc.copy()`` is the same as :meth:`clone`.
```

## Guides

Guide lines for lining things up in an editor (`doc.guides`, `doc.guide`); they are never drawn.

```{eval-rst}
.. autoclass:: svgwriter.Guide
   :members:
```

## Named sizes

`Document(size="a4")`, `Scene.size` and project files take a name or a `PageSize` from `svg.sizes`; `svgwriter sizes`
lists the names. Paper and card sizes are in millimetres or inches, so the `viewBox` counts in those units;
screen sizes are pixels. Append `-landscape` or `-portrait` to any name to turn it.

```{eval-rst}
.. autoclass:: svgwriter.PageSize
   :members:
.. autodata:: svgwriter.sizes
   :no-value:
```
