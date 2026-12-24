"""File formats, found by name or file extension; ``doc.save``, ``doc.export`` and ``Document.open`` go through them.

Built in, out: SVG, SVGZ, PNG, JPEG, WebP, BMP, GIF, PPM, TIFF, PDF (vector, via skia), TikZ,
EPS, EMF, DXF, HPGL, G-code, Excalidraw, draw.io, GeoJSON, WKT, HTML, ICO and ICNS, plus video (MP4, WebM, MOV) when
ffmpeg or PyAV is installed. In: SVG, SVGZ, icon sprites, raster images (PNG,
JPEG, WebP, GIF, BMP, PNM), PDF, TikZ and EPS (their vector paths), DXF, HPGL, G-code,
Excalidraw, draw.io, GeoJSON, WKT, HTML, ICO and ICNS, text and Markdown, plus Graphviz DOT, Mermaid, PlantUML and D2
when their command-line tools are installed; with the ``office`` extra, PPTX (editable shapes,
in and out), DOCX (in and out) and XLSX (picture, out). Add a format by subclassing
:class:`~svgwriter.formats.Format`; ``svg.formats`` lists them.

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

    # Import to register formats
    from . import (  # noqa: F401
        _diagram,
        _drawio,
        _geo,
        _html,
        _metafile,
        _office,
        _plotter,
        _raster,
        _scene,
        _svg,
        _text,
        _vector,
        _video,
    )


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
