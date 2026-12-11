"""
Constants for ``svgwriter.formats.inkscape``: attribute names, defaults and conventions of Inkscape files.
"""

from __future__ import annotations

from typing import Final

__all__ = ["DOCUMENT_UNITS", "EXPORT_FILENAME", "EXPORT_XDPI", "EXPORT_YDPI"]

DOCUMENT_UNITS: Final = "inkscape:document-units"
EXPORT_XDPI: Final = "inkscape:export-xdpi"
EXPORT_YDPI: Final = "inkscape:export-ydpi"
EXPORT_FILENAME: Final = "inkscape:export-filename"
