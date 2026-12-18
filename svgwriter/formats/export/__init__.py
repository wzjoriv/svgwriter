"""File formats, found by name or file extension; ``doc.save``, ``doc.export`` and ``Document.open`` go through them.

Built in, out: SVG, SVGZ, PNG, JPEG, WebP, BMP, GIF, PPM, TIFF, PDF (vector, via skia), TikZ,
EPS, DXF, HPGL, G-code, Excalidraw, GeoJSON, WKT, HTML, ICO and ICNS, plus video (MP4, WebM, MOV) when
ffmpeg is installed. In: SVG, SVGZ, raster images (PNG,
JPEG, WebP, GIF, BMP, PNM), PDF, TikZ and EPS (their vector paths), DXF, HPGL, G-code,
Excalidraw, GeoJSON, WKT, HTML, ICO and ICNS, text and Markdown, plus Graphviz DOT, Mermaid, PlantUML and D2
when their command-line tools are installed; with the ``office`` extra, PPTX (editable shapes,
in and out), DOCX (in and out) and XLSX (picture, out). Add a format by subclassing
:class:`~svgwriter.Format`; ``svg.formats`` lists them.

Example
-------
>>> import svgwriter as svg
>>> doc = svg.Document(20, 10)
>>> _ = doc.rect(0, 0, 20, 10, fill="teal")
>>> {"svg", "png", "pdf", "tikz", "dxf"} <= set(svg.formats.list())
True
>>> doc.export(".pdf")[:5]
b'%PDF-'
"""

from __future__ import annotations

from ._exchange import export as export  # plumbing behind Document.export/export_all, kept out of __all__
from ._exchange import load as load  # plumbing behind Document.open, kept out of __all__
from ._exchange import save as save  # plumbing behind Document.save/save_all, kept out of __all__
from ._exchange import read_file as read_file  # plumbing for Document.open_all, kept out of __all__
from ._units import dpi_scale as dpi_scale  # plumbing for Document.proof, kept out of __all__

__all__: list[str] = []


def load_formats() -> None:
    """Import the built-in formats, so they register; the format registry calls it before its first lookup.

    Plumbing for the ``FORMATS`` registry, kept out of ``__all__``; it has no underscore only because
    the registry calls it from outside this package.

    Examples
    --------
    >>> from svgwriter.formats.export import load_formats
    >>> load_formats()
    """
    from . import _diagram, _geo, _html, _office, _plotter, _raster, _scene, _svg, _text, _vector, _video  # noqa: F401


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
