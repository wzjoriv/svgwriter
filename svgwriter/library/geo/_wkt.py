"""
Well-known text (WKT) to GeoJSON mappings and back, without shapely.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ._constants import WKT_NAMES, WKT_PRECISION, WKT_TOKEN_RE

__all__ = ["from_wkt", "to_wkt"]

_DIMENSIONS = frozenset({"Z", "M", "ZM"})


def _tokens(text: str) -> list[str]:
    tokens: list[str] = []
    position = 0
    text = text.strip()
    while position < len(text):
        match = WKT_TOKEN_RE.match(text, position)
        if match is None or match.end() == position:
            raise ValueError(f"WKT: unexpected {text[position:position + 12]!r}")
        tokens.append(next(group for group in match.groups() if group is not None))
        position = match.end()
    return tokens


class _Reader:
    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens
        self.index = 0

    def peek(self) -> str | None:
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def take(self, expected: str | None = None) -> str:
        token = self.peek()
        if token is None or (expected is not None and token != expected):
            raise ValueError(f"WKT: expected {expected or 'more'}, found {token or 'the end'}")
        self.index += 1
        return token

    def position(self) -> list[float]:
        numbers = []
        while self.peek() not in (",", ")", None):
            numbers.append(float(self.take()))
        if len(numbers) < 2:
            raise ValueError("WKT: a position needs x and y")
        return numbers[:2]

    def listed(self, item: Any) -> list[Any]:
        self.take("(")
        values = [item()]
        while self.peek() == ",":
            self.take()
            values.append(item())
        self.take(")")
        return values

    def point_item(self) -> list[float]:
        """A MULTIPOINT member, with or without its own parentheses."""
        if self.peek() == "(":
            self.take()
            position = self.position()
            self.take(")")
            return position
        return self.position()

    def geometry(self) -> dict[str, Any]:
        keyword = self.take().upper()
        if keyword == "SRID":
            self.take("=")
            self.take()
            self.take(";")
            keyword = self.take().upper()
        kind = WKT_NAMES.get(keyword)
        if kind is None:
            raise ValueError(f"WKT: unknown geometry {keyword!r}")
        if (token := self.peek()) is not None and token.upper() in _DIMENSIONS:
            self.take()
        if (token := self.peek()) is not None and token.upper() == "EMPTY":
            self.take()
            return {"type": kind, "geometries": []} if kind == "GeometryCollection" else {"type": kind,
                                                                                        "coordinates": []}
        if kind == "GeometryCollection":
            return {"type": kind, "geometries": self.listed(self.geometry)}
        coordinates: Any
        if kind == "Point":
            coordinates = self.listed(self.position)[0]
        elif kind == "MultiPoint":
            coordinates = self.listed(self.point_item)
        elif kind in ("LineString", "LinearRing"):
            coordinates = self.listed(self.position)
        elif kind in ("Polygon", "MultiLineString"):
            coordinates = self.listed(lambda: self.listed(self.position))
        else:
            coordinates = self.listed(lambda: self.listed(lambda: self.listed(self.position)))
        if kind == "LinearRing":
            kind = "LineString"
        return {"type": kind, "coordinates": coordinates}


def from_wkt(text: str) -> dict[str, Any]:
    """The GeoJSON geometry *text* (WKT, optionally EWKT with ``SRID=n;``) describes.

    Parameters
    ----------
    text : str
        One WKT geometry.

    Returns
    -------
    dict
        The GeoJSON geometry, for :func:`draw`.

    Raises
    ------
    ValueError
        If *text* is not WKT.

    Notes
    -----
    Z and M values are dropped and a LINEARRING reads as a LineString.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.geo.from_wkt("POINT (1 2)")
    {'type': 'Point', 'coordinates': [1.0, 2.0]}
    """
    reader = _Reader(_tokens(text))
    geometry = reader.geometry()
    if reader.peek() is not None:
        raise ValueError(f"WKT: unexpected {reader.peek()!r} after the geometry")
    return geometry


def _number(value: float) -> str:
    return f"{float(value):.{WKT_PRECISION}g}"


def _positions(positions: Any) -> str:
    return "(" + ", ".join(" ".join(_number(v) for v in position[:2]) for position in positions) + ")"


def _nested(coordinates: Any, depth: int) -> str:
    if depth == 1:
        return _positions(coordinates)
    return "(" + ", ".join(_nested(part, depth - 1) for part in coordinates) + ")"


_DEPTHS = {"Point": 0, "MultiPoint": 1, "LineString": 1, "MultiLineString": 2, "Polygon": 2, "MultiPolygon": 3}


def to_wkt(geometry: Mapping[str, Any]) -> str:
    """WKT of a GeoJSON geometry (as :func:`geometry` returns), without shapely.

    Parameters
    ----------
    geometry : Mapping
        A GeoJSON geometry.

    Returns
    -------
    str
        Its WKT, coordinates to 15 significant digits.

    Raises
    ------
    ValueError
        If its type is not a GeoJSON geometry type.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.geo.to_wkt({"type": "LineString", "coordinates": [[0, 0], [1, 2.5]]})
    'LINESTRING (0 0, 1 2.5)'
    """
    kind = str(geometry.get("type"))
    keyword = kind.upper()
    if kind == "GeometryCollection":
        parts = geometry.get("geometries") or []
        return f"{keyword} EMPTY" if not parts else f"{keyword} (" + ", ".join(map(to_wkt, parts)) + ")"
    if kind not in _DEPTHS:
        raise ValueError(f"WKT: no geometry type {kind!r}")
    coordinates = geometry.get("coordinates")
    if not coordinates:
        return f"{keyword} EMPTY"
    if kind == "Point":
        return f"{keyword} ({_number(coordinates[0])} {_number(coordinates[1])})"
    return f"{keyword} {_nested(coordinates, _DEPTHS[kind])}"
