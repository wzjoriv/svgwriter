# Clipboard

Copy drawings to the system clipboard and paste what other applications copied: `vs.clipboard.copy`,
`vs.clipboard.paste` (`vs.clipboard.paste_async` in the browser) and `vs.clipboard.clear`. The guide is {doc}`../guides/clipboard`; new formats
register in `vs.registry.clipboard_format` ({doc}`registry`).

```{eval-rst}
.. autosummary::

   vecscript.tools.clipboard.copy
   vecscript.tools.clipboard.paste
   vecscript.tools.clipboard.paste_async
   vecscript.tools.clipboard.clear
   vecscript.tools.clipboard.Clip
   vecscript.tools.clipboard.ClipboardFormat
```

```{eval-rst}
.. autofunction:: vecscript.tools.clipboard.copy
.. autofunction:: vecscript.tools.clipboard.paste
.. autofunction:: vecscript.tools.clipboard.paste_async
.. autofunction:: vecscript.tools.clipboard.clear
.. autoclass:: vecscript.tools.clipboard.Clip
   :members:
.. autoclass:: vecscript.tools.clipboard.ClipItem
   :members:
.. autoclass:: vecscript.tools.clipboard.ClipboardFormat
   :members:
.. autoclass:: vecscript.tools.clipboard.ClipboardFormats
   :no-index:
   :members: __call__, ranked
```
