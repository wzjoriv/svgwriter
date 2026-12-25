"""
Materials: how the faces of a :class:`~svgwriter.scene3d.Mesh` are painted.

Built in: :class:`Flat` (one color, no light) and :class:`Lambert` (matte, brighter where faces turn to
the light), and finishes made of them: :func:`clay`, :func:`plastic`, :func:`paper`, :func:`chalk`,
:func:`rubber`, :func:`slate`, :func:`glass`, :func:`ghost` and :func:`silhouette`. Add your own with ``@svg.registry.material``; meshes take a material object or a registered
name (``material="flat"``). The module is their catalog too: ``list()``, ``get(name)`` and ``swatches()``.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._pictured import Pictured
from ...._internal._presets import MATERIALS
from ....model.color import Color
from ....model.theme.theme import THEMES, active_theme, note_theme_read
from .._changes import changed
from .._constants import AMBIENT, DEFAULT_COLOR

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from ....types import ColorLike

__all__ = ["Flat", "Lambert", "Material", "chalk", "clay", "get", "ghost", "glass", "list", "paper", "plastic", "rubber",
           "silhouette", "slate", "swatches"]

_UNKNOWN: ContextVar[set[str] | None] = ContextVar("svgwriter_scene3d_unknown_colors", default=None)


@contextmanager
def later_names() -> Generator[set[str], None, None]:
    """Paint names no color or palette knows yet with the default color, gathering them in the yielded set.

    A view is drawn before the document whose theme may define them is written; that document redraws it.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.materials import later_names
    >>> with later_names() as names:
    ...     _ = scene3d.Flat("brand").rgb
    >>> names
    {'brand'}
    """
    names: set[str] = set()
    token = _UNKNOWN.set(names)
    try:
        yield names
    finally:
        _UNKNOWN.reset(token)


class Material(Pictured):
    """What every material has: a color, an opacity and whether back faces show.

    Subclasses decide the color of each face from its normal (:meth:`shade`).

    Parameters
    ----------
    color : color, optional
        Base color: any color, or a palette name of the active theme (``"accent"``). Defaults to a
        medium blue.
    opacity : float, optional
        0 (invisible) to 1 (solid). Defaults to 1.
    double_sided : bool, optional
        Draw faces seen from behind too (for open surfaces such as planes). Defaults to False.
    render_order : int, optional
        Which of two coplanar faces shows when their meshes have the same render order: the higher value
        paints on top. Defaults to 0.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.Flat("tomato").rgb
    (1.0, 0.388..., 0.278...)
    """

    def __init__(self, color: ColorLike = DEFAULT_COLOR, *, opacity: float = 1.0, double_sided: bool = False,
                 render_order: int = 0) -> None:
        if not 0 <= opacity <= 1:
            raise ValueError(f"opacity is between 0 and 1, got {opacity}")
        self.color = color
        self.opacity: float = float(opacity)
        self.double_sided = double_sided
        self.render_order: int = int(render_order)

    def __setattr__(self, name: str, value: Any) -> None:
        object.__setattr__(self, name, value)
        changed(self)

    def __svgwriter__(self) -> Any:
        """A sphere and a box in this material (``doc.add(material)``, notebook display)."""
        from .._previews import material_preview

        return material_preview(self)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.color!r}, opacity={self.opacity}, double_sided={self.double_sided})"

    @property
    def rgb(self) -> tuple[float, float, float]:
        """The base color as red, green and blue from 0 to 1, palette names read from the active theme.

        A :class:`~svgwriter.scene3d.View3D` drawn with a palette name follows the theme of the document it is
        written in: a dark document redraws it with the dark palette, and a name only that document's theme
        has is read from it.

        Raises
        ------
        ValueError
            If the color is neither a color nor a palette name of the active theme.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter import scene3d
        >>> with svg.themes.default.dark:
        ...     scene3d.Flat("accent").rgb == svg.themes.default.dark.palette["accent"].rgb
        True
        """
        color = self.color
        if isinstance(color, str):
            palette = (active_theme() or THEMES.get("default")).palette
            if color in palette.keys():
                note_theme_read()
                color = palette[color]
            elif (waiting := _UNKNOWN.get()) is not None and color.isidentifier():
                try:
                    Color(color)
                except ValueError:
                    note_theme_read()
                    waiting.add(color)
                    color = DEFAULT_COLOR
        red, green, blue = (color if isinstance(color, Color) else Color(color)).rgb  # type: ignore[arg-type]
        return (float(red), float(green), float(blue))

    def shade(self, normals: np.ndarray, light: np.ndarray, colors: np.ndarray | None = None) -> np.ndarray:
        """Face colors ``(M, 3)`` from unit face normals ``(M, 3)`` and the unit direction towards the light.

        Parameters
        ----------
        normals : numpy.ndarray
            Unit normals of the faces, turned towards the camera.
        light : numpy.ndarray
            Unit vector towards the light, in the same frame.
        colors : numpy.ndarray, optional
            Base color of each face ``(M, 3)``, red, green and blue from 0 to 1, in place of the material's
            color (a mesh's :attr:`~svgwriter.scene3d.Mesh.face_colors`). Defaults to None, the material's color.

        Returns
        -------
        numpy.ndarray
            Red, green and blue from 0 to 1 for each face.

        Examples
        --------
        >>> import numpy as np
        >>> from svgwriter import scene3d
        >>> scene3d.Flat("red").shade(np.array([[0.0, 0.0, 1.0]]), np.array([0.0, 0.0, 1.0])).tolist()
        [[1.0, 0.0, 0.0]]
        """
        if colors is not None:
            return np.array(colors, dtype=float)
        return np.broadcast_to(np.asarray(self.rgb), (len(normals), 3)).copy()


class Flat(Material):
    """One color on every face, whatever the light: silhouettes, diagrams and flat-design looks.

    Parameters
    ----------
    color : color, optional
        The color, or a palette name of the active theme. Defaults to a medium blue.
    opacity : float, optional
        0 (invisible) to 1 (solid). Defaults to 1.
    double_sided : bool, optional
        Draw faces seen from behind too. Defaults to False.
    render_order : int, optional
        Which of two coplanar faces shows when their meshes have the same ``render_order``. Defaults to 0.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> view = scene3d.View3D(scene3d.box(material=scene3d.Flat("teal")), scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20))
    >>> {face.fill.hex for face in view.faces}
    {'#008080'}
    """


class Lambert(Material):
    """A matte surface: faces turned to the light are bright, faces turned away keep the ambient share.

    The light is a key light above, to the left of and in front of the camera, or the direction a view's
    ``light=`` gives in the world.

    Parameters
    ----------
    color : color, optional
        The fully lit color, or a palette name of the active theme. Defaults to a medium blue.
    ambient : float, optional
        Share of the color that faces in shadow keep, 0 to 1. Defaults to 0.35.
    opacity : float, optional
        0 (invisible) to 1 (solid). Defaults to 1.
    double_sided : bool, optional
        Draw faces seen from behind too. Defaults to False.
    render_order : int, optional
        Which of two coplanar faces shows when their meshes have the same ``render_order``. Defaults to 0.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> matte = scene3d.Lambert("white", ambient=0.5)
    >>> matte.shade(np.array([[0.0, 0.0, 1.0], [0.0, 0.0, -1.0]]), np.array([0.0, 0.0, 1.0])).tolist()
    [[1.0, 1.0, 1.0], [0.5, 0.5, 0.5]]
    """

    def __init__(self, color: ColorLike = DEFAULT_COLOR, *, ambient: float = AMBIENT, opacity: float = 1.0,
                 double_sided: bool = False, render_order: int = 0) -> None:
        if not 0 <= ambient <= 1:
            raise ValueError(f"ambient is between 0 and 1, got {ambient}")
        super().__init__(color, opacity=opacity, double_sided=double_sided, render_order=render_order)
        self.ambient: float = float(ambient)

    def shade(self, normals: np.ndarray, light: np.ndarray, colors: np.ndarray | None = None) -> np.ndarray:
        lit = np.clip(normals @ light, 0.0, 1.0)
        brightness = self.ambient + (1.0 - self.ambient) * lit
        base = np.asarray(self.rgb)[None, :] if colors is None else np.asarray(colors, dtype=float)
        return base * brightness[:, None]


MATERIALS.register(Flat, name="flat")
MATERIALS.register(Lambert, name="lambert")


def as_material(value: Material | str | None) -> Material:
    """*value* as a material: a registered name makes one with its defaults; None is a :class:`Lambert`.

    Examples
    --------
    >>> from svgwriter.library.scene3d.materials import as_material
    >>> type(as_material("flat")).__name__, type(as_material(None)).__name__
    ('Flat', 'Lambert')
    """
    if value is None:
        return Lambert()
    if isinstance(value, str):
        made = MATERIALS.get(value)()
        if not isinstance(made, Material):
            raise TypeError(f"material {value!r} made {made!r}, not a Material")
        return made
    if not isinstance(value, Material):
        raise TypeError(f"material is a Material or a registered name, got {value!r}")
    return value


from ...._internal._presets import browsing as _browsing  # noqa: E402
from ._finishes import chalk, clay, ghost, glass, paper, plastic, rubber, silhouette, slate  # noqa: E402

get: Callable[[str], Callable[..., Material]]
list, get, swatches = _browsing(MATERIALS, __name__, "scene3d.materials")  # noqa: A001


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
