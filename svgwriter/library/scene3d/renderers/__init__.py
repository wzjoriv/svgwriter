"""
Renderers: how a :class:`~svgwriter.scene3d.View3D` turns its world into SVG.

Built in: ``"vector"`` (one path per visible face, sorted back to front: sharp and editable) and
``"raster"`` (a depth-buffered picture of the faces as one image, with labels drawn on top as paths, in numpy).
When their libraries are installed (the ``pysvgwriter[3d]`` extra brings both where they publish packages),
``"opengl"`` (the same picture, the depth buffer on the graphics card) and ``"open3d"`` (the nearest faces found by
Open3D's ray casting) join them.
``View3D(renderer=None)`` picks vector up to ``max_vector_faces`` faces and raster above. Add your own with
``@svg.registry.renderer3d``: a function taking a :class:`RenderJob` and returning a :class:`RenderResult`.
The module is their catalog too: ``list()``, ``get(name)`` and ``swatches()``.

Examples
--------
>>> from svgwriter import scene3d
>>> {"raster", "vector"} <= set(scene3d.renderers.list())
True
"""

from __future__ import annotations

import builtins
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ...._internal._presets import RENDERERS3D
from .._constants import RASTER_DPI, SEAM_WIDTH

if TYPE_CHECKING:
    from ....model.elements import Group
    from ....model.elements.core import Element
    from ....types import HiddenFaces, Visibility3D
    from ..camera import Camera
    from ..ground import Ground
    from ..view import View3D
    from ..world import Node

__all__ = ["RenderJob", "RenderResult", "get", "list", "swatches"]


@dataclass(frozen=True)
class RenderJob:
    """What a view asks its renderer to draw: the world, the camera, the size and the view's options.

    Parameters
    ----------
    world : Node
        The node to draw, with everything below it.
    camera : Camera
        Where to look from.
    width, height : float
        Size of the view in user units; y grows down, as on the page.
    visibility : {"exact", "sort"}
        How the vector renderer orders faces (others may ignore it).
    hidden : {"drop", "keep"}
        Whether faces wholly covered are left out of the vector output.
    seam : float
        Width of the same-color stroke around opaque vector faces.
    light : numpy.ndarray or None
        Unit direction towards the light in world coordinates; None for the key light that moves with the camera.
    ground : Ground or None
        The ground that catches shadows, or None.
    dpi : float
        Pixels per inch of pictures a renderer makes (96 user units to the inch).

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> job = scene3d.renderers.RenderJob(scene3d.box(), scene3d.PerspectiveCamera(), 80, 60)
    >>> job.pixels
    (160, 120)
    """

    world: Node
    camera: Camera
    width: float
    height: float
    visibility: Visibility3D = "exact"
    hidden: HiddenFaces = "drop"
    seam: float = SEAM_WIDTH
    light: Any = None
    ground: Ground | None = None
    dpi: float = RASTER_DPI

    @property
    def pixels(self) -> tuple[int, int]:
        """Columns and rows of a picture of the whole view at :attr:`dpi`, each at least 1.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.renderers.RenderJob(scene3d.box(), scene3d.PerspectiveCamera(), 100, 50, dpi=96).pixels
        (100, 50)
        """
        from ...._internal._constants import PX_PER_INCH

        scale = self.dpi / PX_PER_INCH
        return max(1, round(self.width * scale)), max(1, round(self.height * scale))


@dataclass
class RenderResult:
    """What a renderer gives back: the view's children, attributes for the view's group and its ground shadow.

    Parameters
    ----------
    children : list of Element
        What the view shows, painted in order over its background.
    attributes : dict, optional
        Attributes set on the view's group unless the view was given them (``{"stroke-width": 0.75}``).
        Defaults to none.
    shadow : Group, optional
        The shadows on the ground among *children*, reported by :attr:`View3D.shadow
        <svgwriter.scene3d.View3D.shadow>`. Defaults to None.
    repaint : callable, optional
        ``repaint(view)`` paints the view again in place under the theme in effect, for views whose
        materials name palette colors. Defaults to None, which runs the renderer again.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> @svg.registry.renderer3d(name="outline")
    ... def outline(job):
    ...     return scene3d.renderers.RenderResult([svg.rect(0, 0, job.width, job.height, fill="none", stroke="black")])
    >>> view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera(), renderer="outline")
    >>> view.renderer, view[0].tag
    ('outline', 'rect')
    >>> _ = svg.registry.renderer3d.unregister("outline")
    """

    children: builtins.list[Element]
    attributes: dict[str, Any] = field(default_factory=dict)
    shadow: Group | None = None
    repaint: Callable[[View3D], None] | None = None


def _installed(package: str) -> bool:
    """Whether *package* can be imported, without importing it."""
    import importlib.util

    return importlib.util.find_spec(package) is not None


def _vector(job: RenderJob) -> RenderResult:
    """Faces as SVG paths, back to front: sharp, editable and exact for any scene (``renderer="vector"``)."""
    from ._vector import render_vector

    return render_vector(job)


def _raster(job: RenderJob) -> RenderResult:
    """Faces as one depth-buffered picture at the view's dpi, labels on top as paths (``renderer="raster"``)."""
    from ._raster import render_raster

    return render_raster(job)


def _opengl(job: RenderJob) -> RenderResult:
    """The raster renderer's picture with the depth buffer on the graphics card (``renderer="opengl"``, the
    ``[3d]`` extra)."""
    from ._opengl import render_opengl

    return render_opengl(job)


def _open3d(job: RenderJob) -> RenderResult:
    """The raster renderer's picture with the nearest faces found by Open3D's ray casting (``renderer="open3d"``,
    the ``[3d]`` extra, where Open3D installs)."""
    from ._open3d import render_open3d

    return render_open3d(job)


RENDERERS3D.register(_vector, name="vector")
RENDERERS3D.register(_raster, name="raster")
if _installed("moderngl"):
    RENDERERS3D.register(_opengl, name="opengl")
if _installed("open3d"):
    RENDERERS3D.register(_open3d, name="open3d")


from ...._internal._presets import browsing as _browsing  # noqa: E402

get: Callable[[str], Callable[[RenderJob], RenderResult]]
list, get, swatches = _browsing(RENDERERS3D, __name__, "scene3d.renderers")  # noqa: A001


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())


def _preview(name: str) -> Element:
    """A floor, a box and a ball drawn by the renderer *name*, for the ``svg.registry.renderer3d`` catalog."""
    from .._previews import renderer_preview

    return renderer_preview(name)
