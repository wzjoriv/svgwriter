"""Inkscape-only settings: export hints and the ``<sodipodi:namedview>`` view settings.

Files saved by Inkscape read and write back with their ``inkscape:`` and
``sodipodi:`` data intact. What other editors share works without this
package: layers are :class:`~svgwriter.Layer` (``doc.layer``, ``doc.layers``),
guides are :class:`~svgwriter.Guide` (``doc.guides``), connectors are
:class:`~svgwriter.Connector` (``doc.line(a, b)``), object names are
``el.label`` (``doc["Logo"]``), and editable stars and arcs are
:class:`~svgwriter.library.paths.Star` and :class:`~svgwriter.library.paths.Arc`.
"""

from __future__ import annotations

from ..._internal._editor import namedview
from ._hints import ExportHints, export_hints, set_export_hints

__all__ = ["ExportHints", "export_hints", "namedview", "set_export_hints"]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
