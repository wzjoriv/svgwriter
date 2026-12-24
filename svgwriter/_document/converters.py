"""
The built-in converters of ``svg.registry.converter``: Python objects in and out of documents.

Registered in the order ``doc.add`` tries them (after yours): maps (geographic data with a CRS, street graphs),
graphs, numpy arrays, matplotlib figures, PIL images, skia pictures and paths, shapely (and other
``__geo_interface__``) geometries, then objects with an IPython ``_repr_*_`` method.
"""

from __future__ import annotations

import io
import sys
from typing import TYPE_CHECKING, Any, Literal

import numpy as np

from .._internal._backend import backend_instance, lazy_backend, require
from .._internal._platform import missing
from .._internal._presets import CONVERTERS, Converter
from ._constants import EFFECT_DPI, RASTER_REPRS, SVGCANVAS_FEATURE

if TYPE_CHECKING:
    import skia as sk

    from ..document import Document
    from ..model.elements.core import Element
else:
    sk = lazy_backend(globals(), "the skia converter")

__all__ = [
    "GraphConverter",
    "IPythonConverter",
    "MapConverter",
    "MatplotlibConverter",
    "NumpyConverter",
    "PilConverter",
    "ShapelyConverter",
    "SkiaConverter",
]


def _parsed(text: str) -> Element:
    """The ``<svg>`` root of SVG *text*, added as a ``<g>`` holding it."""
    from ..formats.io.parser import parse

    return parse(text)


def _picture(document: Document) -> Any:
    width, height = _size(document)
    recorder = sk.PictureRecorder()
    document.draw_on(recorder.beginRecording(sk.Rect.MakeWH(width, height)))
    return recorder.finishRecordingAsPicture()


def _size(document: Document) -> tuple[float, float]:
    from ..ops._render import document_size

    return document_size(document)


@CONVERTERS.register
class MapConverter(Converter):
    """Geographic data in: osmnx street graphs and geopandas objects with a ``crs``, drawn as a
    :class:`svgwriter.geo.Map` (projected, north up, in themed layers, credited)."""

    name = "map"

    def reads(self, item: object) -> bool:
        from ..library.geo import is_geographic

        return is_geographic(item)

    def read(self, item: Any) -> Element:
        from ..library.geo import Map

        return Map(item)


@CONVERTERS.register
class GraphConverter(Converter):
    """networkx, python-igraph and rustworkx graphs in, drawn by :func:`svgwriter.graphs.draw`."""

    name = "graph"

    def reads(self, item: object) -> bool:
        from ..library.graphs import is_graph

        return is_graph(item)

    def read(self, item: Any) -> Element:
        from ..library.graphs import draw

        return draw(item)


@CONVERTERS.register
class NumpyConverter(Converter):
    """RGBA arrays out (:meth:`Document.rasterize <svgwriter.Document.rasterize>` options), pixel arrays in."""

    name = "numpy"

    def to(self, document: Document, **options: Any) -> np.ndarray:
        return document.rasterize(**options)

    def reads(self, item: object) -> bool:
        return isinstance(item, np.ndarray)

    def read(self, item: Any) -> Element:
        from ..model.elements.structure import Image

        return Image(item)


@CONVERTERS.register
class MatplotlibConverter(Converter):
    """A new ``matplotlib.figure.Figure`` out (the drawing as vector artists), draws onto axes and figures as
    native artists (``extent=``, ``keep_aspect=``, ``zorder=``, ``fallback=``, ``dpi=``); figures (``savefig``) in."""

    name = "matplotlib"

    def to(self, document: Document, *, keep_aspect: bool = True, zorder: float = 3,
           fallback: Literal["image", "drop"] = "image", dpi: float = EFFECT_DPI) -> Any:
        from ._matplotlib import figure_of

        return figure_of(document, keep_aspect=keep_aspect, zorder=zorder, fallback=fallback, dpi=dpi)

    def draws_on(self, target: object) -> bool:
        from ._matplotlib import is_target

        return is_target(target)

    def draw_on(self, document: Document, target: Any, *, extent: tuple[float, float, float, float] | None = None,
                keep_aspect: bool = True, zorder: float = 3, fallback: Literal["image", "drop"] = "image",
                dpi: float = EFFECT_DPI) -> list[Any]:
        from ._matplotlib import draw_matplotlib

        return draw_matplotlib(document, target, extent=extent, keep_aspect=keep_aspect, zorder=zorder,
                               fallback=fallback, dpi=dpi)

    def reads(self, item: object) -> bool:
        return hasattr(item, "savefig")

    def read(self, item: Any) -> Element:
        buffer = io.BytesIO()
        item.savefig(buffer, format="svg")
        return _parsed(buffer.getvalue().decode("utf-8"))


@CONVERTERS.register
class PilConverter(Converter):
    """``PIL.Image`` out (RGBA, :meth:`Document.rasterize <svgwriter.Document.rasterize>` options) and in."""

    name = "pil"

    def to(self, document: Document, **options: Any) -> Any:
        try:
            from PIL import Image
        except ImportError as error:
            raise missing("pillow", "doc.to_object('pil')") from error
        pixels = document.rasterize(**options)
        return Image.fromarray(np.round(np.clip(pixels, 0, 1) * 255).astype(np.uint8), "RGBA")

    def reads(self, item: object) -> bool:
        module = sys.modules.get("PIL.Image")
        return module is not None and isinstance(item, module.Image)

    def read(self, item: Any) -> Element:
        from ..model.elements.structure import Image, Pixels

        buffer = io.BytesIO()
        item.save(buffer, format="png")
        return Image(Pixels.decode(buffer.getvalue()).rgba())


@CONVERTERS.register
class SkiaConverter(Converter):
    """``skia.Picture`` out (the document recorded at its size); draws onto a ``skia.Canvas``; ``skia.Picture``
    and ``skia.Path`` in."""

    name = "skia"

    def to(self, document: Document, **options: Any) -> Any:
        if options:
            raise TypeError(f"the skia converter takes no options, not {', '.join(map(repr, options))}")
        return _picture(document)

    def draws_on(self, target: object) -> bool:
        return backend_instance(target, "Canvas")

    def draw_on(self, document: Document, target: Any) -> None:
        from .._internal._render._rendering import view_matrix
        from ..ops._render import document_size, paint_tree

        with document._prepared():
            width, height = document_size(document)
            paint_tree(target, document.root, lambda text: text, width, height,
                       view=view_matrix(document, width, height), viewport=True)

    def reads(self, item: object) -> bool:
        return backend_instance(item, "Picture") or backend_instance(item, "Path")

    def read(self, item: Any) -> Element:
        if isinstance(item, sk.Path):
            from ..model.elements.shapes import Path
            from ..ops import from_skia

            return Path(from_skia(item))
        require(SVGCANVAS_FEATURE, "reading a skia picture")
        stream = sk.DynamicMemoryWStream()
        canvas = sk.SVGCanvas.Make(item.cullRect(), stream)
        canvas.drawPicture(item)
        del canvas
        return _parsed(bytes(stream.detachAsData()).decode("utf-8"))


@CONVERTERS.register
class ShapelyConverter(Converter):
    """A shapely geometry of every shape out (``flip=True``, ``scale=``, ``tolerance=``); geometries in.

    In, anything with ``__geo_interface__`` (shapely, geopandas) is drawn by :func:`svgwriter.geo.draw`
    with its defaults: north up, coordinates kept.
    """

    name = "shapely"

    def to(self, document: Document, **options: Any) -> Any:
        try:
            from shapely.geometry import shape
        except ImportError as error:
            raise missing("shapely", "doc.to_object('shapely')") from error
        from ..library.geo import geometry

        return shape(geometry(document, **options))

    def reads(self, item: object) -> bool:
        from ..library.geo import is_geometry

        return is_geometry(item)

    def read(self, item: Any) -> Element:
        from ..library.geo import draw

        return draw(item)


@CONVERTERS.register
class IPythonConverter(Converter):
    """Objects with ``_repr_svg_`` (parsed into elements), or only ``_repr_png_`` or ``_repr_jpeg_`` (an image)."""

    name = "ipython"

    def reads(self, item: object) -> bool:
        return any(hasattr(item, name) for name in ("_repr_svg_", *RASTER_REPRS))

    def read(self, item: Any) -> Element:
        if hasattr(item, "_repr_svg_"):
            text = item._repr_svg_()
            if text:
                return _parsed(str(text))
            if not any(hasattr(item, name) for name in RASTER_REPRS):
                raise TypeError(f"{type(item).__name__}._repr_svg_() returned no SVG")
        for name in RASTER_REPRS:
            data = getattr(item, name)() if hasattr(item, name) else None
            if data:
                from ..model.elements.structure import Image, Pixels

                pixels = Pixels.decode(data if isinstance(data, bytes) else bytes(data))
                return Image(pixels.rgba())
        raise TypeError(f"{type(item).__name__} offers no SVG, PNG or JPEG representation")


# Built-ins however this module is first imported: without this, importing it before the registry loads its
# built-ins would leave them registered as yours (tried newest first, ahead of the rest).
CONVERTERS.seal()
