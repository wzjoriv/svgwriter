# Document

The document, its shortcuts and its export entry points.

```{eval-rst}
.. autoclass:: vecscript.Document
   :members:
   :inherited-members: ElementFactory
   :special-members: __getitem__, __iter__, __len__, __iadd__
   :exclude-members: copy

   ``doc.copy()`` is the same as :meth:`clone`.
```

## Guides

Guide lines for lining things up in an editor (`doc.guides`, `doc.guide`); they are never drawn.

```{eval-rst}
.. autoclass:: vecscript.Guide
   :members:
```

## Named sizes

`Document(size="a4")`, `Scene.size` and project files take a name or a `PageSize` from `vs.sizes`; `vecscript sizes`
lists the names. Paper and card sizes are in millimeters or inches, so the `viewBox` counts in those units;
screen sizes are pixels. Append `-landscape` or `-portrait` to any name to turn it.

```{eval-rst}
.. autoclass:: vecscript.PageSize
   :members:
.. autodata:: vecscript.sizes
   :no-value:
```
