"""
Cutting-machine SVG: a document rebuilt as the plain, physically sized file Cricut Design Space, Silhouette
Studio and Brother CanvasWorkspace import, its art grouped with the cut line of each piece.
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

from ._lines import MachineLines, lines_only, machine_lines

if TYPE_CHECKING:
    from ....document import Document

__all__ = ["MachineLines", "cutter_svg", "lines_only", "machine_lines", "wants_cutter"]


def wants_cutter(options: dict[str, Any]) -> bool:
    """Whether SVG write *options* (fields of ``SerializeOptions`` or a ready ``options=``) ask for a cutter file.

    Parameters
    ----------
    options : dict
        The keyword options of a write.

    Returns
    -------
    bool
        True when ``cutter`` is set.

    Examples
    --------
    >>> from svgwriter.formats.export._cutter import wants_cutter
    >>> wants_cutter({"cutter": "cut-only"}), wants_cutter({"pretty": False})
    (True, False)
    """
    settings = options.get("options")
    return (settings.cutter if settings is not None else options.get("cutter")) is not None


def cutter_svg(document: Document, **options: Any) -> str:
    """The SVG text of *document* as a cutting machine's file, written with the other *options*.

    Parameters
    ----------
    document : Document
        The drawing, its cut lines on layers with ``operation="cut"``.
    **options
        Fields of :class:`~svgwriter.formats.io.SerializeOptions` (``cutter`` among them), or ``options=``.

    Returns
    -------
    str
        The SVG source.

    See Also
    --------
    svgwriter.formats.export._cutter._build.cutter_root : What the file holds.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._cutter import cutter_svg
    >>> doc = svg.Document(96, 48)
    >>> _ = doc.layer("Cut", operation="cut").rect(8, 8, 32, 32)
    >>> 'width="1in" height="0.5in"' in cutter_svg(doc, cutter="cut-only")
    True
    """
    from ...io.options import SerializeOptions
    from ._build import cutter_root

    settings = options.get("options") or SerializeOptions(**options)
    written = copy.copy(settings)
    written.cutter = None
    with document._prepared():
        root = cutter_root(document, str(settings.cutter), fallback=settings.fallback, dpi=settings.dpi)
    return root.to_string(options=written)
