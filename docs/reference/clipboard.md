# Clipboard

Copy drawings to the system clipboard and paste what other applications copied: `svg.clipboard.copy`,
`svg.clipboard.paste` and `svg.clipboard.clear`. The guide is {doc}`../guides/clipboard`; new formats
register in `svg.registry.clipboard_format` ({doc}`registry`).

```{eval-rst}
.. autosummary::

   svgwriter.tools.clipboard.copy
   svgwriter.tools.clipboard.paste
   svgwriter.tools.clipboard.clear
   svgwriter.tools.clipboard.Clip
   svgwriter.tools.clipboard.ClipboardFormat
```

```{eval-rst}
.. automodule:: svgwriter.tools.clipboard
   :members: copy, paste, clear, Clip, ClipItem, ClipboardFormat

.. autoclass:: svgwriter.tools.clipboard._format.ClipboardFormats
   :members: __call__
```
