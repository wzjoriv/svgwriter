"""
Reading and writing files: SVG text, other formats and Inkscape documents.

Sub-packages
------------
export
    Format registry by name or extension: vector, raster, plotter, office
    and exchange formats; a :class:`~svgwriter.formats.Format` subclass adds more.
io
    Serialization options, writers (string, file, stream, async) and the
    parser.
inkscape
    Inkscape-only settings: export hints and the namedview.

The catalog
-------------
The package looks formats up: ``list()``, ``get(name)``, ``find(name)``, ``writer(path)``,
``reader(path)``, ``writers()`` and ``readers()``; ``detect(data)`` finds the reader from the
content itself, ``get(mime=...)`` by MIME type, ``report_loss`` lets a writer say what it could not
keep, and ``expect_losses`` leaves the losses known by design out of the warnings. A :class:`~svgwriter.formats.Format` subclass registers
itself in the registry, ``svg.registry.format``, which also takes ``register(instance)`` and
``unregister(name)``.

Notes
-----
The top-level package re-exports ``svg.io`` and ``svg.formats``; files go in and out through ``doc.save``,
``doc.export`` and ``svg.Document.open``.

Examples
--------
>>> from svgwriter.formats.io import to_string
>>> import svgwriter as svg
>>> to_string(svg.Rect(0, 0, 4, 4)).splitlines()[1]
'<rect x="0" y="0" width="4" height="4"/>'
>>> svg.formats.writer("figure.pdf").name, "svg" in svg.formats.readers()
('pdf', True)
"""

from __future__ import annotations

from .._internal._presets import Converter
from ._format import FORMATS as _FORMATS
from ._format import Format, FormatRegistry
from ._report import expect_losses, report_loss

__all__ = ["Converter", "Format", "FormatRegistry", "detect", "expect_losses", "find", "get", "list", "reader",
           "readers", "report_loss", "writer", "writers"]

list = _FORMATS.list  # noqa: A001
get = _FORMATS.get
find = _FORMATS.find
writer = _FORMATS.writer
reader = _FORMATS.reader
detect = _FORMATS.detect
writers = _FORMATS.writers
readers = _FORMATS.readers


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
