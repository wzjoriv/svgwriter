"""
Geometry files, out and in without shapely: GeoJSON (``.geojson``) and well-known text (``.wkt``).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from ..._constants import GEOJSON_RE, PRIORITY_DIAGRAM, WKT_RE
from ..._format import Format
from ..._sniff import text_head
from .._constants import GEO_MODULE

if TYPE_CHECKING:
    from ....document import Document

__all__: list[str] = []


def _document(geometry: Any, options: dict[str, Any]) -> Document:
    from ....document import Document
    from ....library.geo import draw

    document = Document()
    collection = isinstance(geometry, dict) and geometry.get("type") == "FeatureCollection"
    for item in (geometry.get("features") or []) if collection else [geometry]:
        document.add(draw(item, **options))
    return document.fit_to_content()


def _one(document: Document | list[Document]) -> Document:
    if isinstance(document, list):
        raise TypeError("geometry formats write one document, not a list")
    return document


def geojson(document: Document, *, indent: int | None = None, **options: Any) -> str:
    """A GeoJSON FeatureCollection: one Feature per top-level element, with its id and ``data-*`` properties.

    Parameters
    ----------
    document : Document
        The document to convert.
    indent : int, optional
        JSON indentation. Defaults to None (one line).
    **options
        ``flip``, ``scale`` and ``tolerance``, as :func:`svgwriter.geo.geometry`.

    Returns
    -------
    str
        The GeoJSON text.

    See Also
    --------
    read_geojson : Read GeoJSON.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 4, 4, id="field")
    >>> '"id": "field"' in doc.export("geojson")
    True
    """
    from ....library.geo import features

    return json.dumps(features(document, **options), indent=indent)


def read_geojson(data: bytes, **options: Any) -> Document:
    """A GeoJSON geometry, Feature or FeatureCollection drawn by :func:`svgwriter.geo.draw`.

    Each Feature of a collection becomes one top-level element, so writing the document back gives the
    features again.

    Parameters
    ----------
    data : bytes
        The GeoJSON, UTF-8 encoded.
    **options
        ``flip``, ``scale`` and ``radius``, as :func:`svgwriter.geo.draw`.

    Returns
    -------
    Document
        The drawing, fitted to its content.

    Examples
    --------
    >>> import svgwriter as svg
    >>> data = b'{"type": "Point", "coordinates": [3, 4]}'
    >>> svg.Document.from_string(data.decode())[0].tag
    'circle'
    """
    return _document(json.loads(data.decode("utf-8")), options)


def wkt(document: Document, **options: Any) -> str:
    """Well-known text of every shape as one geometry, as ``doc.to_object("shapely").wkt`` but without shapely.

    Parameters
    ----------
    document : Document
        The document to convert.
    **options
        ``flip``, ``scale`` and ``tolerance``, as :func:`svgwriter.geo.geometry`.

    Returns
    -------
    str
        The WKT text.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 4, 2)
    >>> doc.export("wkt", flip=False)
    'POLYGON ((0 0, 4 0, 4 2, 0 2, 0 0))'
    """
    from ....library.geo import geometry, to_wkt

    return to_wkt(geometry(document, **options))


def read_wkt(data: bytes, **options: Any) -> Document:
    """A WKT (or EWKT) geometry drawn by :func:`svgwriter.geo.draw`; Z and M values are dropped.

    Parameters
    ----------
    data : bytes
        The WKT text.
    **options
        ``flip``, ``scale`` and ``radius``, as :func:`svgwriter.geo.draw`.

    Returns
    -------
    Document
        The drawing, fitted to its content.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Document.from_string("LINESTRING (0 0, 10 5)")[0].tag
    'polyline'
    """
    from ....library.geo import from_wkt

    return _document(from_wkt(data.decode("utf-8")), options)


class GeoJsonFormat(Format, name="geojson", mime="application/geo+json", extensions=(".geojson",), binary=False, priority=PRIORITY_DIAGRAM,
                    write_options=(f"{__name__}:geojson", f"{GEO_MODULE}:features"), read_options=(f"{GEO_MODULE}:draw",)):
    def write(self, document: Document | list[Document], **options: Any) -> str:
        return geojson(_one(document), **options)

    def read(self, data: bytes, **options: Any) -> Document:
        return read_geojson(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """A JSON object whose ``"type"`` is a GeoJSON type (asked after Excalidraw)."""
        text = text_head(data)
        return text is not None and GEOJSON_RE.match(text) is not None


class WktFormat(Format, name="wkt", extensions=(".wkt",), binary=False, priority=PRIORITY_DIAGRAM,
                write_options=(f"{GEO_MODULE}:geometry",), read_options=(f"{GEO_MODULE}:draw",)):
    def write(self, document: Document | list[Document], **options: Any) -> str:
        return wkt(_one(document), **options)

    def read(self, data: bytes, **options: Any) -> Document:
        return read_wkt(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """Text starting with a WKT geometry keyword and its coordinates or ``EMPTY``."""
        text = text_head(data)
        return text is not None and WKT_RE.match(text) is not None
