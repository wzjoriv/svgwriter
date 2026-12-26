"""
``vs.geo.Map``: geographic data projected onto a page, in themed layers, with routes, markers and furniture.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import numpy as np

from ..._internal._roles import themed_role
from ...model.elements.structure import Layer
from ...model.theme.roles import as_role_name
from ._constants import (
    BACKGROUND_ROLE,
    LABEL_PROPERTY,
    LAYER_RANKS,
    LEGEND_NAMES,
    ROAD_ROLES,
    ROLE_LAYERS,
)
from ._crs import crs_text, transformer
from ._features import Feature, is_map_data
from ._map_data import Source, attribution_text, projection_for, source_of
from ._map_furniture import FurnitureMixin
from ._map_places import PlacesMixin
from ._map_terrain import TerrainMixin
from ._osm import feature_role, roads
from ._projection import Box, Projection
from ._render import feature_element, ranked, road_elements, stroke_of

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...types import CRSLike, PointLike, RoleLike

__all__ = ["Map"]


class Map(PlacesMixin, FurnitureMixin, TerrainMixin, Layer):
    """A map: geographic data projected onto a page, true to aspect, north up, in one layer per kind of feature.

    Give it the data to show: GeoDataFrames (buildings, water, parks, roads), street graphs from osmnx, shapely
    geometries or GeoJSON. Features with OpenStreetMap tags take their look from the theme's map roles (roads by
    class and at their real width, water, parks, buildings), so a map follows the document's theme; other data
    takes the ``geo.area``, ``geo.line`` and ``geo.point`` roles. Each kind of feature is a :class:`~vecscript.Layer`
    ("Water", "Roads", "Buildings", ...) stacked in map order whatever order the data comes in, and the layers
    export to Inkscape, PDF and the other layered formats.

    The region shown is `bounds`, or the square `dist` meters around `center`, or else the data given here.
    The map then fills `width` by `height` exactly; a page of another aspect shows more of the land around.

    Parameters
    ----------
    *data : object
        Geographic data drawn now: anything :meth:`add_layer` takes.
    width, height : float, optional
        The page size in user units. Defaults to None: given one, the other follows the region's aspect; given
        neither, the width is the theme's ``map.width`` (480).
    bounds : (float, float, float, float), optional
        ``(west, south, east, north)`` in degrees of longitude and latitude. Defaults to None.
    center : (float, float), optional
        ``(longitude, latitude)`` of the map's middle, with `dist`. Defaults to None.
    dist : float, optional
        Meters from `center` to each side. Defaults to None.
    crs : str, int or pyproj.CRS, optional
        The map's projection, such as ``"EPSG:32633"``. Defaults to None: the CRS of the first projected data,
        else a local projection centered on the region (no pyproj needed).
    padding : float, optional
        User units kept clear between the region and the page's edges. Defaults to 0.
    attribution : str or bool, optional
        Text credited at the bottom right after the credits the data needs (OpenStreetMap data credits
        "© OpenStreetMap contributors"); False shows no credit. Defaults to None (the data's credits only).
    background : bool, optional
        Paint the land color (``map.background``) under everything. Defaults to True.
    clip : bool, optional
        Cut everything off at the page's edges. Defaults to True.
    label : str, optional
        The map layer's name. Defaults to ``"Map"``.
    **attributes
        Attributes of the map's group.

    Raises
    ------
    ValueError
        If `bounds` is not four numbers, `center` and `dist` do not come together, or the region has no area.

    See Also
    --------
    place : A map of a named place from OpenStreetMap.
    vecscript.geo.draw : One geometry with its coordinates kept, unprojected.

    Notes
    -----
    Data that names no CRS (shapely geometries, GeoJSON, a GeoDataFrame without ``crs``) is taken as longitude
    and latitude; give ``crs=`` to :meth:`add_layer` otherwise. Projecting between two CRSs other than lon / lat and
    the local projection needs pyproj (``pip install 'vecscript[geo]'``).

    Examples
    --------
    >>> import vecscript as vs
    >>> lake = {"type": "Polygon", "coordinates": [[[8.6, 49.4], [8.62, 49.4], [8.61, 49.41], [8.6, 49.4]]]}
    >>> m = vs.geo.Map(lake, width=300)
    >>> list(m.layers), round(m.height)
    (['Background', 'Data'], 230)
    """

    def __init__(self, *data: object, width: float | None = None, height: float | None = None,
                 bounds: Sequence[float] | None = None, center: PointLike | None = None, dist: float | None = None,
                 crs: CRSLike | None = None, padding: float = 0.0, attribution: str | bool | None = None,
                 background: bool = True, clip: bool = True, label: str = "Map", **attributes: Any) -> None:
        super().__init__(label=label, **attributes)
        if (center is None) != (dist is None):
            raise ValueError("center and dist go together: the map shows the square dist meters around center")
        self._projection: Projection | None = None
        self._size = (width, height)
        self._region = (None if bounds is None else _box(bounds),
                        None if center is None else (float(center[0]), float(center[1])), dist)
        self._crs = crs_text(crs)
        self._padding = float(padding)
        self._options = (background, clip)
        self._credits: list[str] = []
        self._extra_credit = attribution
        self._roles: list[str] = []
        self._routes: list[str] = []
        self._graphs: list[tuple[Any, str]] = []
        sources = [source_of(item) for item in data]
        if sources or bounds is not None or center is not None:
            self._settle(sources)
        for source in sources:
            self._draw_source(source)

    @property
    def projection(self) -> Projection:
        """The map's CRS, the extent it shows in that CRS and its page size.

        Raises
        ------
        ValueError
            If the map has no region yet (no data, bounds or center given).

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=500, width=200)
        >>> m.projection.width, round(m.projection.extent[2] - m.projection.extent[0])
        (200.0, 1000)
        """
        if self.__dict__.get("_projection") is None:
            raise ValueError("the map has no region yet: give it data, bounds= or center= and dist=")
        assert self._projection is not None
        return self._projection

    @property
    def crs(self) -> str:
        """The map's CRS as text, ready for ``gdf.to_crs(m.crs)``.

        Examples
        --------
        >>> import vecscript as vs
        >>> site = vs.geo.Map(center=(8.69, 49.41), dist=500)
        >>> site.crs.split()[0]
        '+proj=aeqd'
        """
        return self.projection.crs

    @property
    def width(self) -> float:
        """The page width of the map in user units.

        Examples
        --------
        >>> import vecscript as vs
        >>> site = vs.geo.Map(center=(0, 0), dist=100, width=150)
        >>> site.width
        150.0
        """
        return self.projection.width

    @property
    def height(self) -> float:
        """The page height of the map in user units.

        Examples
        --------
        >>> import vecscript as vs
        >>> site = vs.geo.Map(center=(0, 0), dist=100, width=150)
        >>> site.height
        150.0
        """
        return self.projection.height

    @property
    def layers(self) -> dict[str, Layer]:
        """The map's layers by name, bottom first.

        Examples
        --------
        >>> import vecscript as vs
        >>> site = vs.geo.Map(center=(0, 0), dist=100)
        >>> list(site.layers)
        ['Background']
        """
        return {str(child.label): child for child in self.children if isinstance(child, Layer)}

    def add_layer(self, data: object, *, label: str | None = None, role: RoleLike | None = None, crs: CRSLike | None = None,
                  keep: Sequence[str] | bool = (LABEL_PROPERTY,)) -> Layer:
        """Draw geographic data into the map, projected, and return the layer it went into.

        ``m.add(data)`` is this with the defaults.

        Parameters
        ----------
        data : object
            A GeoDataFrame or GeoSeries, a street graph (networkx with ``graph["crs"]`` and node ``x``, ``y``, as
            osmnx makes), a shapely geometry, anything with ``__geo_interface__`` or a GeoJSON mapping.
        label : str, optional
            The layer's name; data of one name stacks in one layer. Defaults to None: the layer of its features'
            kind (``"Buildings"``, ``"Water"``, ``"Roads"``, ``"Data"`` for untagged features).
        role : str or Role, optional
            One theme role for every feature, instead of the roles their tags give. Defaults to None.
        crs : str, int or pyproj.CRS, optional
            The data's CRS when it names none. Defaults to None (its own, else lon / lat).
        keep : sequence of str or bool, optional
            The properties kept as ``data-*`` attributes besides the tags that set roles: these names, all (True)
            or none (False). Defaults to ``("name",)``; the ``name`` is also the element's label.

        Returns
        -------
        Layer
            The layer holding the drawn features.

        Raises
        ------
        TypeError
            If *data* is no geographic data.

        Examples
        --------
        >>> import vecscript as vs
        >>> m = vs.geo.Map(center=(8.69, 49.41), dist=300, width=200)
        >>> pond = {"type": "Feature", "properties": {"natural": "water", "name": "Pond"},
        ...         "geometry": {"type": "Point", "coordinates": [8.69, 49.41]}}
        >>> m.add_layer(pond, label="Ponds").label
        'Ponds'
        """
        source = source_of(data, crs=crs, label=label, role=as_role_name(role), keep=keep)
        if self.__dict__.get("_projection") is None:
            self._settle([source])
        return self._draw_source(source)

    def _add(self, child: Any) -> Any:
        from ...model.elements.core import Element

        if not isinstance(child, (str, Element)) and (is_map_data(child) or _street_graph(child)):
            return self.add_layer(child)
        return super()._add(child)

    def _settle(self, sources: list[Source]) -> None:
        """Fix the projection from the region options and *sources*, and paint the background."""
        from ...model.theme.theme import theme_for

        bounds, center, dist = self._region
        self._projection = projection_for(sources, crs=self._crs, bounds=bounds, center=center, dist=dist, size=self._size,
                                          padding=self._padding, theme=theme_for(self))
        background, clip = self._options
        projection = self._projection
        if background:
            from ...model.elements.shapes import Rect

            self._layer("Background").add(themed_role(Rect(0, 0, projection.width, projection.height), BACKGROUND_ROLE))
        if clip:
            from ...model.elements.shapes import Rect

            self.clip(Rect(0, 0, projection.width, projection.height))
        self._credit()

    def _draw_source(self, source: Source) -> Layer:
        """Project *source* onto the page and draw it; the layer it went into."""
        projection = self.projection
        to_map = transformer(source.crs, projection.crs)

        def to_page(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            return projection.to_page(*to_map(x, y))

        drawn: list[tuple[str, Element]] = []
        strokes = []
        if source.graph is not None:
            self._graphs.append((source.graph, source.crs))
            for road in roads(source.graph):
                u, v = to_page(road.points[:, 0], road.points[:, 1])
                strokes.append(stroke_of(np.column_stack([u, v]), road.highway, road.width))
        from ._features import project

        for feature in project(source.features, to_page):
            roles = _Roles(feature, source.role)
            if source.role is None and roles("line") in ROAD_ROLES.values() and _only_lines(feature):
                highway = str(feature.properties.get("highway"))
                strokes.extend(stroke_of(array, highway, feature.properties.get("width"))
                               for part in feature.parts for array in part.arrays)
                continue
            element = feature_element(feature, roles)
            if element is not None:
                drawn.append((roles.main, element))
        elements = ranked(drawn)
        self._note_roles([role for role, _ in drawn])
        first = drawn[0][0] if drawn else None
        if strokes:
            from ...model.theme.theme import theme_for

            elements.extend(road_elements(strokes, 1.0 / projection.meters_per_unit, theme_for(self)))
            self._note_roles([stroke[1] for stroke in strokes])
            first = first or ROAD_ROLES["minor"]
        kinds = sorted({ROLE_LAYERS.get(role, "Data") for role in [*(r for r, _ in drawn), *(s[1] for s in strokes)]},
                       key=lambda kind: LAYER_RANKS.get(kind, LAYER_RANKS["Data"]))
        name = source.label or (", ".join(kinds) if kinds else "Data")
        layer = self._layer(name, rank_role=_role_of_layer(kinds[0]) if kinds else first)
        for element in elements:
            layer.add(element)
        if source.credit is not None and source.credit not in self._credits:
            self._credits.append(source.credit)
            self._credit()
        return layer

    def _note_roles(self, roles: list[str]) -> None:
        for role in roles:
            if role in LEGEND_NAMES and role not in self._roles:
                self._roles.append(role)

    def _layer(self, name: str, rank_role: str | None = None) -> Layer:
        """The map's layer called *name*, added in map order when missing."""
        for child in self.children:
            if isinstance(child, Layer) and child.label == name:
                return child
        rank = LAYER_RANKS.get(name, LAYER_RANKS.get(ROLE_LAYERS.get(rank_role or "", "Data"), LAYER_RANKS["Data"]))
        layer = Layer(label=name)
        layer.attributes["data-rank"] = str(rank)
        index = 0
        for position, child in enumerate(self.children):
            if isinstance(child, Layer) and int(child.attributes.get("data-rank", LAYER_RANKS["Data"])) <= rank:
                index = position + 1
        self.insert(index, layer)
        return layer

    def _credit(self) -> None:
        """Write the credits at the bottom right, again after new data needs one."""
        text = attribution_text(self._credits, self._extra_credit)
        self._write_credit(text)


class _Roles:
    """The role of each kind of part of one feature."""

    def __init__(self, feature: Feature, role: str | None) -> None:
        self.role = role
        self.tags = feature.properties
        kinds = [part.kind for part in feature.parts]
        self.main = self(kinds[0]) if kinds else "geo.area"

    def __call__(self, kind: str) -> str:
        return self.role if self.role is not None else feature_role(self.tags, kind)


def _role_of_layer(kind: str) -> str | None:
    return next((role for role, layer in ROLE_LAYERS.items() if layer == kind), None)


def _only_lines(feature: Feature) -> bool:
    return all(part.kind == "line" for part in feature.parts)


def _box(bounds: Sequence[float]) -> Box:
    if len(bounds) != 4:
        raise ValueError(f"bounds are (west, south, east, north), four numbers, not {len(bounds)}")
    west, south, east, north = map(float, bounds)
    return west, south, east, north


def _street_graph(item: object) -> bool:
    from ._osm import is_street_graph

    return is_street_graph(item)
