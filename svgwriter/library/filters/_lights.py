"""
Lights placed on the element: a point light and a spot light, shading it with ``feDiffuseLighting``.

Positions are fractions of the element's bounding box (``primitiveUnits="objectBoundingBox"``), so the same
preset lights any element the same way; heights are in the same fractions, scaled by the box's diagonal.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.elements import (
    CompositeOperator,
    FeComposite,
    FeDiffuseLighting,
    FePointLight,
    FeSpotLight,
    Filter,
    StandardInput,
)
from ..registry import filter
from ._constants import LIGHT_AMBIENT, LIGHT_HEIGHT, SPOT_CONE, SPOT_FOCUS
from ._parts import region

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["point_light", "spot_light"]


def _shaded(light: FePointLight, color: ColorLike, ambient: float, kwargs: dict[str, Any]) -> Filter:
    """The element's colors times *light* falling on its flat surface, plus *ambient* of the colors unlit."""
    lit = FeDiffuseLighting(light, in_=StandardInput.SOURCE_ALPHA, surface_scale=0, diffuse_constant=1,
                            lighting_color=color)
    shaded = FeComposite(CompositeOperator.ARITHMETIC, in_=StandardInput.SOURCE_GRAPHIC, in2=lit, k1=1,
                         k2=ambient)
    inside = FeComposite(CompositeOperator.IN, in_=shaded, in2=StandardInput.SOURCE_ALPHA)
    kwargs.setdefault("primitive_units", "objectBoundingBox")
    return region(lit, shaded, inside, margin="0%", extent="100%", **kwargs)


@filter
def point_light(x: float = 0.25, y: float = 0.25, *, height: float = LIGHT_HEIGHT, color: ColorLike = "white",
                ambient: float = LIGHT_AMBIENT, **kwargs: Any) -> Filter:
    """A bare bulb above the element: brightest under the light, falling off with distance.

    Parameters
    ----------
    x, y : float, optional
        Where the light hangs, as fractions of the element's box (0, 0 is its top left). Default to 0.25.
    height : float, optional
        Height above the page, as a fraction of the box; lower lights fall off faster. Defaults to 0.4.
    color : Color or str, optional
        Light color. Defaults to ``"white"``.
    ambient : float, optional
        Share of the original colors kept everywhere, so the far side is not black. Defaults to 0.25.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The point light filter.

    See Also
    --------
    spot_light : A cone of light aimed at the middle.
    relief : Light from far away shading raised edges.

    Examples
    --------
    >>> import svgwriter as svg
    >>> point_light = svg.filters.point_light(0.5, 0.5)
    >>> light = point_light.children[0].children[0]
    >>> light.tag, light.get("z")
    ('fePointLight', 0.4)
    """
    return _shaded(FePointLight(x, y, height), color, ambient, kwargs)


@filter
def spot_light(x: float = 0.1, y: float = 0.1, *, height: float = LIGHT_HEIGHT, focus: float = SPOT_FOCUS,
               cone: float = SPOT_CONE, color: ColorLike = "white", ambient: float = LIGHT_AMBIENT,
               **kwargs: Any) -> Filter:
    """A stage spot: a cone of light from (*x*, *y*) aimed at the middle of the element.

    Parameters
    ----------
    x, y : float, optional
        Where the lamp is, as fractions of the element's box. Default to 0.1.
    height : float, optional
        Lamp height above the page, as a fraction of the box. Defaults to 0.4.
    focus : float, optional
        How tightly the light gathers at the center of the cone (the spot's specular exponent).
        Defaults to 4.
    cone : float, optional
        Half-angle of the cone in degrees; outside it there is no light. Defaults to 35.
    color : Color or str, optional
        Light color. Defaults to ``"white"``.
    ambient : float, optional
        Share of the original colors kept everywhere. Defaults to 0.25.
    **kwargs
        Forwarded to :class:`~svgwriter.Filter`.

    Returns
    -------
    Filter
        The spot light filter.

    Examples
    --------
    >>> import svgwriter as svg
    >>> spot_light = svg.filters.spot_light()
    >>> spot_light.children[0].children[0].get("pointsAtX")
    0.5
    """
    light = FeSpotLight(x, y, height, points_at_x=0.5, points_at_y=0.5, points_at_z=0, specular_exponent=focus,
                        limiting_cone_angle=cone)
    return _shaded(light, color, ambient, kwargs)
