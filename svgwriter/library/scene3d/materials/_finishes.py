"""
Material finishes: ready-made :class:`Lambert` and :class:`Flat` materials for common surfaces.

Each is a function in ``svg.registry.material`` (``material="clay"`` on a mesh) that returns a plain
``Lambert`` or ``Flat``, so a view that uses one saves and reopens like any other. Every option of the
material it returns can be changed (``clay("olive", opacity=0.5)``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._presets import MATERIALS
from .._constants import FINISHES
from . import Flat, Lambert

if TYPE_CHECKING:
    from ....types import ColorLike

__all__ = ["chalk", "clay", "ghost", "glass", "paper", "plastic", "rubber", "silhouette", "slate"]


def _finish(name: str, color: ColorLike | None, options: dict[str, Any]) -> Lambert:
    settings = {**FINISHES[name], **options}
    if color is not None:
        settings["color"] = color
    return Lambert(settings.pop("color"), **settings)


@MATERIALS.register
def clay(color: ColorLike | None = None, **options: Any) -> Lambert:
    """Matte terracotta with soft shadows, for models and figurines.

    Parameters
    ----------
    color : color, optional
        The fully lit color, or a palette name. Defaults to None, a warm terracotta.
    **options
        :class:`Lambert` options that replace the finish's own (``ambient=``, ``opacity=``, ``double_sided=``,
        ``render_order=``).

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.clay().ambient, scene3d.materials.clay("olive").color
    (0.45, 'olive')
    """
    return _finish("clay", color, options)


@MATERIALS.register
def plastic(color: ColorLike | None = None, **options: Any) -> Lambert:
    """A bright color with deep shadows, for toys, product shots and highlights.

    Parameters
    ----------
    color : color, optional
        The fully lit color, or a palette name. Defaults to None, the theme's accent.
    **options
        :class:`Lambert` options that replace the finish's own.

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.plastic().color, scene3d.materials.plastic().ambient
    ('accent', 0.2)
    """
    return _finish("plastic", color, options)


@MATERIALS.register
def paper(color: ColorLike | None = None, **options: Any) -> Lambert:
    """Off-white with light shadows and both sides drawn, for sheets, cards and folded shapes.

    Parameters
    ----------
    color : color, optional
        The fully lit color, or a palette name. Defaults to None, a warm off-white.
    **options
        :class:`Lambert` options that replace the finish's own.

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.paper().double_sided
    True
    """
    return _finish("paper", color, options)


@MATERIALS.register
def chalk(color: ColorLike | None = None, **options: Any) -> Lambert:
    """Chalky white with gentle shading, for plaster casts and clean study models.

    Parameters
    ----------
    color : color, optional
        The fully lit color, or a palette name. Defaults to None, a cool white.
    **options
        :class:`Lambert` options that replace the finish's own.

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.chalk(ambient=0.8).ambient
    0.8
    """
    return _finish("chalk", color, options)


@MATERIALS.register
def rubber(color: ColorLike | None = None, **options: Any) -> Lambert:
    """Near-black and matte, for tires, grips and dark parts.

    Parameters
    ----------
    color : color, optional
        The fully lit color, or a palette name. Defaults to None, a dark gray.
    **options
        :class:`Lambert` options that replace the finish's own.

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.rubber().color
    '#33353a'
    """
    return _finish("rubber", color, options)


@MATERIALS.register
def slate(color: ColorLike | None = None, **options: Any) -> Lambert:
    """Blue-gray stone, for floors, plinths and neutral bases.

    Parameters
    ----------
    color : color, optional
        The fully lit color, or a palette name. Defaults to None, a blue-gray.
    **options
        :class:`Lambert` options that replace the finish's own.

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.slate().ambient
    0.4
    """
    return _finish("slate", color, options)


@MATERIALS.register
def glass(color: ColorLike | None = None, **options: Any) -> Lambert:
    """Pale blue and see-through with both sides drawn, for windows, tanks and covers.

    Parameters
    ----------
    color : color, optional
        The tint, or a palette name. Defaults to None, a pale blue.
    **options
        :class:`Lambert` options that replace the finish's own.

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.glass().opacity, scene3d.materials.glass(opacity=0.6).opacity
    (0.35, 0.6)
    """
    return _finish("glass", color, options)


@MATERIALS.register
def ghost(color: ColorLike | None = None, **options: Any) -> Lambert:
    """A faint, see-through version of a shape, for hidden parts, earlier states and context.

    Parameters
    ----------
    color : color, optional
        The tint, or a palette name. Defaults to None, the theme's muted color.
    **options
        :class:`Lambert` options that replace the finish's own.

    Returns
    -------
    Lambert
        The material.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.materials.ghost().color, scene3d.materials.ghost().opacity
    ('muted', 0.25)
    """
    return _finish("ghost", color, options)


@MATERIALS.register
def silhouette(color: ColorLike = "foreground", **options: Any) -> Flat:
    """One unlit color, the theme's text color unless given, for cut-out shapes and icons.

    Parameters
    ----------
    color : color, optional
        The color, or a palette name. Defaults to ``"foreground"``.
    **options
        :class:`Flat` options (``opacity=``, ``double_sided=``, ``render_order=``).

    Returns
    -------
    Flat
        The material.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> with svg.themes.dark:
    ...     scene3d.materials.silhouette().rgb == svg.themes.dark.palette["foreground"].rgb
    True
    """
    return Flat(color, **options)
