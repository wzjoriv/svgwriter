"""
:class:`Ground`: the level a world stands on, which catches the shadows of what is over it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ._constants import SHADOW_BLUR, SHADOW_KINDS, SHADOW_OPACITY
from ._units import into, page_length, world_length

if TYPE_CHECKING:
    from ...types import ColorLike, GroundShadow, LengthLike

__all__ = ["Ground"]


@dataclass(frozen=True, init=False)
class Ground:
    """A level floor at height ``y`` that catches the shadows of what stands over it, for :attr:`World.ground`.

    The shadows are drawn in a view as one soft dark shape over the faces lying on the ground (a
    :func:`~svgwriter.scene3d.plane` floor at the same height) and under everything else; the ground
    itself is not drawn. The light is the view's: its ``light`` direction, or the key light that moves
    with the camera.

    Parameters
    ----------
    y : float or length, optional
        The ground's height, in the unit of the world it is for; a length (``"1cm"``) converts into it.
        Defaults to 0.
    shadow : {"planar", "contact"} or None, optional
        ``"planar"`` casts each mesh's outline along the light onto the ground; ``"contact"`` puts a
        soft round spot under each object of the world (its direct children), darker the closer it
        stands; None casts nothing. Defaults to ``"planar"``.
    opacity : float, optional
        Darkness of the shadows, 0 to 1. Defaults to 0.3.
    blur : float or length, optional
        Softness: the standard deviation of the blur in user units of the view (or a length such as ``"1mm"``);
        0 for sharp edges.
        Defaults to 2.
    color : color, optional
        Shadow color: any color or a palette name. Defaults to ``"shadow"``, the theme's shadow color.

    Raises
    ------
    ValueError
        If the shadow kind is unknown, the opacity is outside 0 to 1, or the blur is negative.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> world = scene3d.World(ground=scene3d.Ground(blur=0))
    >>> _ = world.add(scene3d.plane(4, 4))
    >>> _ = world.add(scene3d.box()).translate(0, 0.5, 0)
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=30, distance=6)
    >>> view = scene3d.View3D(world, camera, width=200, height=150)
    >>> view.shadow.tag, len(view.shadow), len(view.faces)
    ('g', 1, 4)
    """

    y: float = 0.0
    shadow: GroundShadow | None = "planar"
    opacity: float = SHADOW_OPACITY
    blur: float = SHADOW_BLUR
    color: ColorLike = "shadow"

    def __init__(self, y: LengthLike = 0.0, shadow: GroundShadow | None = "planar", opacity: float = SHADOW_OPACITY,
                 blur: LengthLike = SHADOW_BLUR, color: ColorLike = "shadow") -> None:
        kind = None if shadow is None else str(shadow).replace("-", "_")
        if kind is not None and kind not in SHADOW_KINDS:
            raise ValueError(f"shadow is one of {', '.join(map(repr, SHADOW_KINDS))} or None, got {shadow!r}")
        if not 0 <= opacity <= 1:
            raise ValueError(f"opacity is between 0 and 1, got {opacity}")
        softness = page_length(blur, "shadow blur")
        if not softness >= 0:
            raise ValueError(f"blur is 0 or more, got {softness}")
        object.__setattr__(self, "y", world_length(y, "ground height"))
        object.__setattr__(self, "shadow", kind)
        object.__setattr__(self, "opacity", float(opacity))
        object.__setattr__(self, "blur", softness)
        object.__setattr__(self, "color", color)
        if not isinstance(y, (int, float)):
            object.__setattr__(self, "_y_given", y)

    def _settled(self, unit: str) -> Ground:
        """This ground with a height given as a length converted into *unit*, the unit of the world it is for."""
        given = vars(self).get("_y_given")
        if given is None:
            return self
        with into(unit):
            return Ground(world_length(given, "ground height"), self.shadow, self.opacity, self.blur, self.color)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
