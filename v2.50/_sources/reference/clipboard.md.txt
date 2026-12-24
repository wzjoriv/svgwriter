# Clipboard

Copy drawings to the system clipboard and paste what other applications copied: `svg.clipboard.copy`,
`svg.clipboard.paste` (`svg.clipboard.paste_async` in the browser) and `svg.clipboard.clear`. The guide is {doc}`../guides/clipboard`; new formats
register in `svg.registry.clipboard_format` ({doc}`registry`).

```{eval-rst}
.. autosummary::

   svgwriter.tools.clipboard.copy
   svgwriter.tools.clipboard.paste
   svgwriter.tools.clipboard.paste_async
   svgwriter.tools.clipboard.clear
   svgwriter.tools.clipboard.Clip
   svgwriter.tools.clipboard.ClipboardFormat
```

```{eval-rst}
.. autofunction:: svgwriter.tools.clipboard.copy
.. autofunction:: svgwriter.tools.clipboard.paste
.. autofunction:: svgwriter.tools.clipboard.paste_async
.. autofunction:: svgwriter.tools.clipboard.clear
.. autoclass:: svgwriter.tools.clipboard.Clip
   :members:
.. autoclass:: svgwriter.tools.clipboard.ClipItem
   :members:
.. autoclass:: svgwriter.tools.clipboard.ClipboardFormat
   :members:
.. autoclass:: svgwriter.tools.clipboard.ClipboardFormats
   :no-index:
   :members: __call__, ranked
```
