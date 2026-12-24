"""
Map features as SVG elements in page coordinates: one element per feature, roads merged by class and width.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

import numpy as np

from ..._internal._roles import themed_role
from ._constants import (
    DATA_PREFIX,
    DEFAULT_RADIUS,
    LABEL_PROPERTY,
    ROAD_CASING_ROLE,
    ROAD_CLASSES,
    ROAD_ROLES,
    ROLE_RANKS,
)
from ._features import Feature
from ._osm import road_width

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.theme.theme import Theme

__all__ = ["Stroke", "feature_element", "path_data", "ranked", "road_elements", "road_role", "stroke_of"]

Stroke = tuple[np.ndarray, str, float]
"""A road line in page units, its role and its width in meters."""
_DIGITS = 2
_WIDTH_STEP = 0.25


def path_data(arrays: Iterable[np.ndarray], close: bool) -> str:
    """SVG path data of point arrays, one subpath each, rounded to hundredths of a unit."""
    pieces = []
    for array in arrays:
        points = np.round(array, _DIGITS).tolist()
        if len(points) < 2:
            continue
        pieces.append("M" + " L".join(f"{x} {y}" for x, y in points) + (" Z" if close else ""))
    return " ".join(pieces)


def feature_element(feature: Feature, roles: Callable[[str], str]) -> Element | None:
    """One element for a feature in page coordinates: a path for its areas or lines, a circle for a point.

    *roles* gives the role of each kind of part (``"area"``, ``"line"``, ``"point"``). Properties become
    ``data-*`` attributes and the ``name`` property the label.
    """
    from ...model.elements.shapes import Circle, Path
    from ...model.elements.structure import Group

    pieces: list[Element] = []
    for kind in ("area", "line"):
        arrays = [array for part in feature.parts if part.kind == kind for array in part.arrays]
        if arrays and (d := path_data(arrays, kind == "area")):
            pieces.append(themed_role(Path(d, fill_rule="evenodd") if kind == "area" else Path(d, fill="none"),
                                      roles(kind), ("fill",) if kind == "line" else ()))
    for part in feature.parts:
        if part.kind == "point":
            x, y = part.arrays[0][0]
            pieces.append(themed_role(Circle(round(float(x), _DIGITS), round(float(y), _DIGITS), DEFAULT_RADIUS),
                                      roles("point")))
    if not pieces:
        return None
    element = pieces[0] if len(pieces) == 1 else Group(*pieces)
    for key, value in feature.properties.items():
        element.attributes[DATA_PREFIX + str(key)] = value if isinstance(value, str) else _json(value)
    label = feature.properties.get(LABEL_PROPERTY)
    if label is not None:
        element.label = str(label)
    return element


def road_elements(strokes: list[Stroke], units_per_meter: float, theme: Theme) -> list[Element]:
    """Roads as few paths: per class and width, a casing path under a core path, each class over the smaller.

    A road is as wide as its real width (*units_per_meter* page units per meter), never thinner than its role's
    width in *theme*; the casing adds the theme's ``map.road_casing`` on each side, and paths and tracks get none.
    """
    from ...model.elements.shapes import Path

    casing = theme.dimension("map.road_casing")
    order = list(ROAD_ROLES.values())
    groups: dict[tuple[str, float], list[np.ndarray]] = {}
    for points, role, meters in strokes:
        least = _theme_width(theme, role)
        width = max(meters * units_per_meter, least)
        groups.setdefault((role, round(width / _WIDTH_STEP) * _WIDTH_STEP), []).append(points)
    keys = sorted(groups, key=lambda key: (order.index(key[0]) if key[0] in order else -1, key[1]))
    casings, cores = [], []
    for role, width in keys:
        d = path_data(groups[(role, width)], False)
        if not d:
            continue
        name = role.rsplit(".", 1)[-1]
        if role != ROAD_ROLES["path"]:
            under = themed_role(Path(d, fill="none", style={"stroke-width": _number(width + 2 * casing)}),
                                ROAD_CASING_ROLE, ("fill",))
            under.label = f"{name} roads, casing"
            casings.append(under)
        core = themed_role(Path(d, fill="none", style={"stroke-width": _number(width)}), role, ("fill",))
        core.label = f"{name} roads"
        cores.append(core)
    return [*casings, *cores]


def road_role(highway: str) -> str:
    """The role a road of *highway* class is drawn with."""
    return ROAD_ROLES[ROAD_CLASSES.get(highway, "minor")]


def ranked(elements: list[tuple[str, Any]]) -> list[Any]:
    """Elements ordered by their roles' drawing order (stable)."""
    return [element for _, element in sorted(elements, key=lambda pair: ROLE_RANKS.get(pair[0], len(ROLE_RANKS)))]


def stroke_of(points: np.ndarray, highway: str, width: object) -> Stroke:
    """A road line with its role and width in meters."""
    return points, road_role(highway), road_width(highway, width)


def _theme_width(theme: Any, role: str) -> float:
    value = theme.style(role).get("stroke-width")
    try:
        return float(str(value).removesuffix("px")) if value is not None else 1.0
    except ValueError:
        return 1.0


def _number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _json(value: Any) -> str:
    if hasattr(value, "item") and callable(value.item):
        value = value.item()
    try:
        return json.dumps(value)
    except TypeError:
        return json.dumps(str(value))
