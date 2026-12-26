"""
The furniture of ``vs.geo.Map``: scale bar, north arrow, legend and credit line, placed at the map's corners.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from ..._internal._roles import themed_role
from ._constants import (
    ATTRIBUTION_ROLE,
    LEGEND_CORNERS,
    LEGEND_NAMES,
    MARKER_ROLE,
    NORTH_ARROW_CORNERS,
    ROUTE_ROLE,
    SCALE_BAR_CORNERS,
)
from ._furniture import Legend, NorthArrow, ScaleBar, Units, nice_distance

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.elements.structure import Layer
    from ...model.elements.text import Text
    from ._projection import Projection

__all__ = ["FurnitureMixin"]

_LINES = ("map.waterway", "map.road.major", "map.road.secondary", "map.road.minor", "map.road.path", "map.railway",
          "map.contour", ROUTE_ROLE)
_BAR_SHARE = 0.25


class FurnitureMixin:
    """Scale bar, north arrow, legend and credits of a map; mixed into :class:`~vecscript.geo.Map`."""

    if TYPE_CHECKING:
        projection: Projection
        _roles: list[str]
        _routes: list[str]
        _extra_credit: str | bool | None

        @property
        def layers(self) -> dict[str, Layer]: ...

        def _layer(self, name: str, rank_role: str | None = None) -> Layer: ...
        def _credit(self) -> None: ...

    @property
    def attribution(self) -> str | None:
        """The credit line at the bottom right: the data's credits, then any text of your own.

        Setting text adds it after the data's credits; False removes the line, None keeps the data's credits only.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(0, 0), dist=100, attribution="Survey 2026")
        >>> m.attribution
        'Survey 2026'
        >>> m.attribution = False
        >>> m.attribution is None
        True
        """
        found = self.__dict__.get("_credit_text")
        return None if found is None else str(found.text_content)

    @attribution.setter
    def attribution(self, value: str | bool | None) -> None:
        self._extra_credit = value
        self._credit()

    def scale_bar(self, *, length: float | None = None, units: Units = "metric", at: str | None = None,
                  segments: int = 4) -> ScaleBar:
        """A scale bar for the map's middle, placed inside a corner.

        Parameters
        ----------
        length : float, optional
            The ground distance in meters. Defaults to None: the round distance near a quarter of the map's width.
        units : {"metric", "imperial"}, optional
            Label in meters and kilometers, or feet and miles. Defaults to ``"metric"``.
        at : str, optional
            The corner or side it sits in (``"bottom_left"``, ``"top_right"``, ...; see ``BBox.point``), the
            theme's ``map.margin`` in from the edges. Defaults to None: the first corner of bottom left, bottom
            right, top left and top right where it covers the least of the markers and the other furniture, then
            of the routes.
        segments : int, optional
            Alternating blocks along the bar. Defaults to 4.

        Returns
        -------
        ScaleBar
            The bar, in the "Furniture" layer.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=1000, width=400)
        >>> bar = m.scale_bar()
        >>> bar.distance, bar.unit, round(bar.size)
        (500.0, 'm', 100)
        """
        meters_per_unit = self.projection.meters_per_unit
        if length is None:
            distance, unit, meters = nice_distance(self.projection.width * _BAR_SHARE * meters_per_unit, units)
        else:
            meters = float(length)
            distance, unit = _in_unit(meters, units)
        bar = ScaleBar(distance, unit, size=meters / meters_per_unit, segments=segments)
        return self._place_furniture(bar, at, SCALE_BAR_CORNERS)

    def north_arrow(self, *, size: float = 22.0, at: str | None = None) -> NorthArrow:
        """A north arrow, turned to where north is on the map, placed inside a corner.

        Parameters
        ----------
        size : float, optional
            Height of the arrowhead in user units. Defaults to 22.
        at : str, optional
            Where it sits, as in :meth:`scale_bar`. Defaults to None: a free corner chosen the same way, trying
            top right, top left, bottom right and bottom left.

        Returns
        -------
        NorthArrow
            The arrow, in the "Furniture" layer.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.geo.Map(center=(8.69, 49.41), dist=1000).north_arrow().angle
        0.0
        """
        angle = round(self.projection.north_angle, 6) + 0.0
        return self._place_furniture(NorthArrow(size, angle=angle), at, NORTH_ARROW_CORNERS)

    def legend(self, *, names: Mapping[str, str | None] | None = None, at: str | None = None) -> Legend:
        """A key to what the map draws: each kind of feature drawn, then each named route.

        Parameters
        ----------
        names : mapping of str to str or None, optional
            Other names for roles (``{"map.building": "Houses"}``); None leaves a role out. Defaults to None.
        at : str, optional
            Where it sits, as in :meth:`scale_bar`. Defaults to None: a free corner chosen the same way, trying
            top left, bottom left, top right and bottom right.

        Returns
        -------
        Legend
            The key, in the "Furniture" layer.

        Raises
        ------
        ValueError
            If the map draws nothing a legend lists.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=500)
        >>> _ = m.route([(8.686, 49.408), (8.694, 49.411)], label="Walk")
        >>> [name.text_content for name in m.legend().parts.names]
        ['Walk']
        """
        renamed = dict(names or {})
        entries = []
        for role, name in LEGEND_NAMES.items():
            if role in self._roles and role not in (ROUTE_ROLE, MARKER_ROLE):
                shown = renamed.get(role, name)
                if shown is not None:
                    entries.append((shown, role, "line" if role in _LINES else "area"))
        entries.extend((label, ROUTE_ROLE, "line") for label in self._routes)
        if not entries:
            raise ValueError("the map draws nothing a legend lists yet: add data or named routes first")
        return self._place_furniture(Legend(entries), at, LEGEND_CORNERS)

    def _free_corner(self, element: Any, corners: tuple[str, ...]) -> str:
        """The first of *corners* where *element* covers the least of the markers and furniture, then of the routes."""
        from ...model.elements.core import Element

        layers = self.layers
        boxes = [child.bbox for name in ("Markers", "Furniture") if name in layers for child in layers[name].children
                 if child is not element and isinstance(child, Element)]
        lines = [np.asarray(line.points, dtype=float) for line in
                 (layers["Routes"].find_all("polyline") if "Routes" in layers else [])]
        route = np.concatenate(lines) if lines else np.empty((0, 2))

        def cover(corner: str) -> tuple[float, int]:
            x, y, width, height = self._align_furniture(element, corner).bbox
            area = sum(max(0.0, min(x + width, bx + bw) - max(x, bx)) * max(0.0, min(y + height, by + bh) - max(y, by))
                       for bx, by, bw, bh in boxes)
            inside = (route[:, 0] >= x) & (route[:, 0] <= x + width) & (route[:, 1] >= y) & (route[:, 1] <= y + height)
            return round(area, 6), int(inside.sum())

        return min(corners, key=cover)

    def _place_furniture(self, element: Any, at: str | None, corners: tuple[str, ...]) -> Any:
        self._layer("Furniture").add(element)
        return self._align_furniture(element, self._free_corner(element, corners) if at is None else at)

    def _align_furniture(self, element: Any, at: str) -> Any:
        from ...model.pathdata import BBox
        from ...model.theme.theme import theme_for

        margin = theme_for(cast("Element", self)).dimension("map.margin")
        dx = margin if "left" in at else -margin if "right" in at else 0.0
        dy = margin if "top" in at else -margin if "bottom" in at else 0.0
        credit = self.__dict__.get("_credit_text")
        if "bottom" in at and "right" in at and credit is not None and credit.parent is not None:
            dy -= credit.bbox.height
        element.align(BBox(0, 0, self.projection.width, self.projection.height), at, offset=(dx, dy))
        return element

    def _write_credit(self, text: str | None) -> None:
        """Show *text* as the credit line, or remove the line for None."""
        from ...model.elements.text import Text

        current: Text | None = self.__dict__.get("_credit_text")
        if text is None:
            if current is not None and current.parent is not None:
                current.parent.remove(current)
            self.__dict__["_credit_text"] = None
            return
        if current is None:
            current = themed_role(Text(text, x=0, y=0, text_anchor="end"), ATTRIBUTION_ROLE)
            self.__dict__["_credit_text"] = current
        else:
            current.text_content = text
        if current.parent is None:
            self._layer("Furniture").add(current)
        self._align_credit(current)

    def _align_credit(self, element: Element) -> None:
        from ...model.pathdata import BBox
        from ...model.theme.theme import theme_for

        margin = theme_for(cast("Element", self)).dimension("map.margin") / 2
        element.align(BBox(0, 0, self.projection.width, self.projection.height), "bottom_right", offset=(-margin, -margin))


def _in_unit(meters: float, units: Units) -> tuple[float, str]:
    """*meters* in the larger unit of *units* when it is at least one of them, else in the smaller."""
    large, size = ("km", 1000.0) if units == "metric" else ("mi", 1609.344)
    small, small_size = ("m", 1.0) if units == "metric" else ("ft", 0.3048)
    return (round(meters / size, 6), large) if meters >= size else (round(meters / small_size, 6), small)
