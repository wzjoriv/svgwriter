"""
Terrain on ``vs.geo.Map``: contour lines and hill shading from an elevation grid, projected onto the map.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import numpy as np

from ..._internal._roles import themed_role
from ._constants import (
    CONTOUR_LABEL_ROLE,
    CONTOUR_MAJOR_ROLE,
    CONTOUR_ROLE,
    HILLSHADE_LIGHT_ROLE,
    HILLSHADE_SHADOW_ROLE,
    LONLAT,
)
from ._crs import crs_text, is_lonlat, transformer
from ._render import path_data
from ._terrain import Grid, Origin, contour_levels, contour_lines, shade

if TYPE_CHECKING:
    from ...model.elements.structure import Group, Layer
    from ...types import ArrayLike, CRSLike
    from ._projection import Projection

__all__ = ["TerrainMixin"]

_METERS_PER_DEGREE = 111_320.0
_MAX_PIXELS = 2400
_LATTICE = 16


class TerrainMixin:
    """Contours and hill shading of a map; mixed into :class:`~vecscript.geo.Map`."""

    if TYPE_CHECKING:
        projection: Projection
        _roles: list[str]

        def _layer(self, name: str, rank_role: str | None = None) -> Layer: ...

    def contours(self, elevation: ArrayLike, bounds: Sequence[float], *, crs: CRSLike | None = None, levels: int | Sequence[float] = 10,
                 major: int = 5, labels: bool = True, unit: str = "m", origin: Origin = "upper") -> Layer:
        """Contour lines of an elevation grid, every *major*-th one bolder and labelled, in the "Contours" layer.

        Parameters
        ----------
        elevation : array_like of shape (rows, columns)
            Heights on a regular grid (NaN where unknown), such as a digital elevation model.
        bounds : (float, float, float, float)
            ``(minx, miny, maxx, maxy)`` the grid spans, its first and last columns and rows on the edges, in `crs`.
        crs : str, int or pyproj.CRS, optional
            The CRS of *bounds*. Defaults to None (lon / lat).
        levels : int or sequence of float, optional
            About this many levels at a round interval, or the levels themselves. Defaults to 10.
        major : int, optional
            Every this many intervals a line is major (``map.contour.major``, labelled); 0 makes none major.
            Defaults to 5.
        labels : bool, optional
            Write the height on the longest line of each major level, along it. Defaults to True.
        unit : str, optional
            Written after the heights. Defaults to ``"m"``.
        origin : {"upper", "lower"}, optional
            Whether row 0 is the north edge (images, most elevation files) or the south one. Defaults to
            ``"upper"``.

        Returns
        -------
        Layer
            The "Contours" layer.

        Raises
        ------
        ValueError
            If the grid is not 2D or its bounds have no area.
        ImportError
            If contourpy is not installed.

        Examples
        --------
        >>> import numpy as np
        >>> import vecscript as vs
        >>> rows, columns = np.mgrid[-1:1:40j, -1:1:40j]
        >>> hill = 120 * np.exp(-3 * (rows ** 2 + columns ** 2))
        >>> m = vs.geo.Map(bounds=(14.0, 51.0, 14.02, 51.01), width=200)
        >>> layer = m.contours(hill, (14.0, 51.0, 14.02, 51.01), levels=6)
        >>> layer.label, len(layer) > 0
        ('Contours', True)
        """
        grid = Grid(elevation, bounds, origin)
        found, step = contour_levels(grid.values, levels)
        projection = self.projection
        to_page = _page_of(projection, crs_text(crs) or LONLAT)
        layer = self._layer("Contours")
        texts = []
        for level in found:
            lines = [np.column_stack(to_page(line[:, 0], line[:, 1])) for line in contour_lines(grid, float(level))]
            d = path_data(lines, False)
            if not d:
                continue
            is_major = bool(step and major and abs(level / (step * major) - round(level / (step * major))) < 1e-6)
            from ...model.elements.shapes import Path

            path = themed_role(Path(d, fill="none"), CONTOUR_MAJOR_ROLE if is_major else CONTOUR_ROLE, ("fill",))
            path.label = f"{level:g} {unit}".strip()
            layer.add(path)
            if labels and is_major:
                texts.append(_label(max(lines, key=len), f"{level:g} {unit}".strip()))
        for text in texts:
            if text is not None:
                layer.add(text)
        if CONTOUR_ROLE not in self._roles:
            self._roles.append(CONTOUR_ROLE)
        return layer

    def hillshade(self, elevation: ArrayLike, bounds: Sequence[float], *, crs: CRSLike | None = None, azimuth: float = 315.0,
                  altitude: float = 45.0, exaggeration: float = 1.0, strength: float = 0.6,
                  resolution: float = 2.0, origin: Origin = "upper") -> Group:
        """Hill shading of an elevation grid: slopes facing away from the light darkened, in the "Relief" layer.

        The shading is resampled onto the map's projection, so it lines up with every other layer; flat ground
        stays clear, so the land colors show through. The shadows and the lit slopes are an image each, with the
        roles ``map.hillshade.shadow`` and ``map.hillshade.light``; on a dark background the theme keeps the lit
        slopes faint, so the relief reads as shadow and does not wash the map out.

        Parameters
        ----------
        elevation : array_like of shape (rows, columns)
            Heights on a regular grid, in meters.
        bounds : (float, float, float, float)
            ``(minx, miny, maxx, maxy)`` the grid spans, in `crs`.
        crs : str, int or pyproj.CRS, optional
            The CRS of *bounds*. Defaults to None (lon / lat).
        azimuth : float, optional
            Where the light comes from, in degrees clockwise from north. Defaults to 315 (north-west).
        altitude : float, optional
            The light's height above the horizon, in degrees. Defaults to 45.
        exaggeration : float, optional
            Heights are multiplied by this, to bring out gentle relief. Defaults to 1.
        strength : float, optional
            Opacity of the darkest shade, 0 to 1. Defaults to 0.6.
        resolution : float, optional
            Pixels per user unit of the image. Defaults to 2.
        origin : {"upper", "lower"}, optional
            Whether row 0 is the north edge or the south one. Defaults to ``"upper"``.

        Returns
        -------
        Group
            The shading: the "Shadows" image and the "Highlights" image, each as wide and high as the map.

        Raises
        ------
        ValueError
            If the grid is not 2D or its bounds have no area.

        Examples
        --------
        >>> import numpy as np
        >>> import vecscript as vs
        >>> rows, columns = np.mgrid[-1:1:40j, -1:1:40j]
        >>> hill = 120 * np.exp(-3 * (rows ** 2 + columns ** 2))
        >>> m = vs.geo.Map(bounds=(14.0, 51.0, 14.02, 51.01), width=100)
        >>> [image.label for image in m.hillshade(hill, (14.0, 51.0, 14.02, 51.01))]
        ['Shadows', 'Highlights']
        """
        from ...model.elements.structure import Group, Image

        source = crs_text(crs) or LONLAT
        grid = Grid(elevation, bounds, origin)
        light = shade(grid.values, _cell(grid, source), azimuth, altitude, exaggeration)
        projection = self.projection
        scale = min(float(resolution), _MAX_PIXELS / max(projection.width, projection.height))
        columns, rows = max(int(round(projection.width * scale)), 1), max(int(round(projection.height * scale)), 1)
        u, v = np.meshgrid((np.arange(columns) + 0.5) * projection.width / columns,
                           (np.arange(rows) + 0.5) * projection.height / rows)
        x, y = _source_points(projection, source, u.ravel(), v.ravel())
        sampled = grid.sample(x, y, light).reshape(rows, columns)
        flat = math.sin(math.radians(altitude))
        dark = np.clip((flat - sampled) / max(flat, 1e-9), 0.0, 1.0)
        bright = np.clip((sampled - flat) / max(1.0 - flat, 1e-9), 0.0, 1.0)
        shading = Group()
        shading.label = "Hill shading"
        for label, role, tone, alpha in (("Shadows", HILLSHADE_SHADOW_ROLE, 0.0, dark),
                                         ("Highlights", HILLSHADE_LIGHT_ROLE, 1.0, bright * 0.5)):
            pixels = np.full((rows, columns, 4), tone)
            pixels[..., 3] = np.nan_to_num(alpha * strength)
            image = themed_role(Image(pixels, x=0, y=0, width=projection.width, height=projection.height), role)
            image.label = label
            shading.add(image)
        self._layer("Relief").add(shading)
        return shading


def _page_of(projection: Projection, source: str) -> Any:
    to_map = transformer(source, projection.crs)
    return lambda x, y: projection.to_page(*to_map(x, y))


def _source_points(projection: Projection, source: str, u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Page points in the grid's CRS: projected exactly on a coarse lattice, interpolated in between."""
    lattice_u = np.linspace(0.0, projection.width, max(int(projection.width // _LATTICE), 1) + 1)
    lattice_v = np.linspace(0.0, projection.height, max(int(projection.height // _LATTICE), 1) + 1)
    grid_u, grid_v = np.meshgrid(lattice_u, lattice_v)
    x, y = transformer(projection.crs, source)(*projection.from_page(grid_u.ravel(), grid_v.ravel()))
    box = (0.0, 0.0, projection.width, projection.height)
    flipped = projection.height - v
    return (Grid(x.reshape(grid_u.shape), box, "upper").sample(u, flipped),
            Grid(y.reshape(grid_u.shape), box, "upper").sample(u, flipped))


def _cell(grid: Grid, crs: str) -> tuple[float, float]:
    """A grid cell's width and height in meters (degrees converted at the grid's middle latitude)."""
    rows, columns = grid.values.shape
    minx, miny, maxx, maxy = grid.bounds
    width, height = (maxx - minx) / (columns - 1), (maxy - miny) / (rows - 1)
    if is_lonlat(crs):
        middle = math.radians((miny + maxy) / 2)
        return width * _METERS_PER_DEGREE * math.cos(middle), height * _METERS_PER_DEGREE
    return width, height


def _label(line: np.ndarray, text: str) -> Any:
    """A height label at the middle of a contour line, turned along it and kept upright."""
    from ...model.elements.text import Text

    if len(line) < 3:
        return None
    middle = len(line) // 2
    before, after = line[max(middle - 1, 0)], line[min(middle + 1, len(line) - 1)]
    angle = math.degrees(math.atan2(after[1] - before[1], after[0] - before[0]))
    angle = (angle + 90.0) % 180.0 - 90.0
    x, y = (round(float(value), 2) for value in line[middle])
    label = themed_role(Text(text, x=x, y=y, text_anchor="middle", dominant_baseline="central"), CONTOUR_LABEL_ROLE)
    if abs(angle) > 1e-6:
        label.rotate(angle, about=(x, y))
    return label
