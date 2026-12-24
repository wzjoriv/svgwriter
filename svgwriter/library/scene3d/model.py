"""
:class:`Model3D`: a 3D model on the page, drawn as shaded faces and kept as a model where the format holds one.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._component import component
from ._constants import (
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    MAX_VECTOR_FACES,
    PREVIEW_AZIMUTH,
    PREVIEW_ELEVATION,
    PREVIEW_FOV,
    RASTER_DPI,
    SEAM_WIDTH,
)
from .view import View3D

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ...model.attributes.protocols import TextSink
    from ...types import ColorLike, HiddenFaces, PathLike, Point3DLike, View3DExport, Visibility3D
    from .camera import Camera
    from .world import Node

__all__ = ["Model3D"]


def _swatch() -> Model3D:
    from .materials import Lambert
    from .mesh.primitives import torus

    return Model3D(torus(material=Lambert("accent")), width=200, height=200)


@component("scene3d.model", category="3d", preview=_swatch)
class Model3D(View3D):
    """A 3D model on the page: drawn as shaded faces, and a model that turns where the format holds one.

    The model draws as a :class:`~svgwriter.scene3d.View3D` does, by one of ``svg.registry.renderer3d``
    (vector faces in SVG, PDF and PNG, or one picture for big models). In
    PowerPoint and Word files written with ``view3d="model"`` it is a 3D model the reader can turn, with
    the drawing as its picture where the program shows none; an HTML page lets the reader turn it with
    the mouse, the drawing showing where the browser has no WebGL. A model read from a GLB file goes
    into those files as the very bytes it was read from, as long as it is unchanged.

    Parameters
    ----------
    source : path, bytes or Node
        A model file (any :func:`svgwriter.scene3d.load` reads: glTF, GLB, OBJ, STL, PLY, OFF), its bytes,
        or a node to show (a mesh, a group, a :class:`~svgwriter.scene3d.World`).
    camera : Camera, optional
        Where to look from. Defaults to None: a camera above and to the right of the model, framing it.
    width, height : float, optional
        Size of the drawing in user units. Default to 400 by 300.
    format : str, optional
        The file format of `source` (a name in ``svg.registry.mesh_format``). Defaults to None, found
        from the file.
    background : color, optional
        Paint behind the model. Defaults to None, the world's own background (none if it has none).
    visibility : {"exact", "sort"}, optional
        How faces are put in order, as for :class:`~svgwriter.scene3d.View3D`. Defaults to ``"exact"``.
    hidden : {"drop", "keep"}, optional
        Whether faces covered by others are left out. Defaults to ``"drop"``.
    seam : float, optional
        Width of the stroke that hides hairline gaps between faces. Defaults to 0.75.
    light : (float, float, float), optional
        Direction towards the light in world coordinates. Defaults to None, the key light.
    fit : bool, Node or list of Node, optional
        Move the camera so the model (``True``) or the given nodes fill the drawing. Defaults to None: True
        without a `camera`, False with one.
    renderer : str, optional
        The renderer that draws the model (``"vector"``, ``"raster"`` or any name in
        ``svg.registry.renderer3d``). Defaults to None: vector up to `max_vector_faces` faces, raster above.
    max_vector_faces : int, optional
        The most faces drawn as paths when `renderer` is None. Defaults to 20,000.
    dpi : float, optional
        Pixels per inch of a raster renderer's picture. Defaults to 192.
    **kwargs
        Presentation, core and other SVG attributes of the group in Python spelling.

    Raises
    ------
    FileNotFoundError
        If `source` names a file that is not there.
    ValueError
        If the file's format is unknown or the file is damaged, or for the reasons a View3D raises (a
        `renderer` that is not registered among them).

    See Also
    --------
    svgwriter.scene3d.load : Read a model file into nodes.
    svgwriter.scene3d.View3D : A world through a camera, drawn only.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> data = scene3d.box(material=scene3d.Lambert("tomato")).export("glb")
    >>> doc = svg.Document(240, 180)
    >>> crate = doc.add(svg.Model3D(data, width=240, height=180))
    >>> crate.tag, len(crate.faces), crate.world.source.format
    ('g', 6, 'glb')
    >>> title = doc.text("Crate").above(crate, gap=4)
    >>> crate  # doctest: +ELLIPSIS
    <Model3D g ...>

    Notes
    -----
    A saved SVG file keeps the model's nodes, the camera and the options, so opening it gives a Model3D
    again; the bytes of the file it was read from are not kept in the SVG.
    """

    def __init__(self, source: Node | PathLike | bytes, *, camera: Camera | None = None,
                 width: float = DEFAULT_WIDTH, height: float = DEFAULT_HEIGHT, format: str | None = None,
                 background: ColorLike | None = None, visibility: Visibility3D = "exact",
                 hidden: HiddenFaces = "drop", seam: float = SEAM_WIDTH, light: Point3DLike | None = None,
                 fit: bool | Node | Iterable[Node] | None = None, renderer: str | None = None,
                 max_vector_faces: int = MAX_VECTOR_FACES, dpi: float = RASTER_DPI, **kwargs: Any) -> None:
        from .camera import PerspectiveCamera
        from .world import Node

        world = source if isinstance(source, Node) else _read(source, format)
        if fit is None:
            fit = camera is None
        if camera is None:
            camera = PerspectiveCamera(fov=PREVIEW_FOV).orbit(azimuth=PREVIEW_AZIMUTH, elevation=PREVIEW_ELEVATION)
        super().__init__(world, camera, width=width, height=height, background=background, visibility=visibility,
                         hidden=hidden, seam=seam, fit=fit, light=light, renderer=renderer,
                         max_vector_faces=max_vector_faces, dpi=dpi, **kwargs)

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> Model3D:
        """Build a model from :meth:`to_params` data.

        Parameters
        ----------
        params : dict
            The saved parameters.

        Returns
        -------
        Model3D
            The model, drawn again from the saved nodes and camera.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter import scene3d
        >>> model = svg.Model3D(scene3d.cone(), width=80, height=60)
        >>> svg.Model3D.from_params(model.to_params()).to_string() == model.to_string()
        True
        """
        from ._saved import read_camera, read_material, read_node, read_value

        rest = dict(params)
        materials = [read_material(item) for item in rest.pop("materials")]
        world = read_node(rest.pop("world"), materials)
        camera = read_camera(rest.pop("camera"), world, materials)
        return cls(world, camera=camera, width=rest.pop("width"), height=rest.pop("height"),
                   background=read_value(rest.pop("background", None)), **rest)

    def save(self, target: PathLike | TextSink, **options: Any) -> None:
        """Write the model to a model file (by its extension: ``.glb``, ``.obj``...) or the drawing as SVG.

        Parameters
        ----------
        target : path or text stream
            A path ending in an extension of ``svg.registry.mesh_format`` writes the model there (see
            :meth:`Node.save <svgwriter.scene3d.Node.save>`); any other path or stream gets the SVG markup.
        **options
            Options of the model format (``ascii=True`` for STL and PLY), or serialization options for SVG.

        Examples
        --------
        >>> import tempfile, pathlib
        >>> import svgwriter as svg
        >>> from svgwriter import scene3d
        >>> model = svg.Model3D(scene3d.box(), width=80, height=60)
        >>> folder = pathlib.Path(tempfile.mkdtemp())
        >>> model.save(folder / "crate.stl")
        >>> model.save(folder / "crate.svg")
        >>> sorted(path.name for path in folder.iterdir())
        ['crate.stl', 'crate.svg']
        """
        from ._files import by_suffix

        if isinstance(target, (str, os.PathLike)) and by_suffix(Path(target).suffix.lower(), "read") is not None:
            self.world.save(target, **options)
            return
        super().save(target, **options)

    def __svgwriter_model3d__(self, view3d: View3DExport) -> dict[str, Any] | None:
        """The 3D model Office and HTML exports write in place of the drawing, whatever their ``view3d``.

        Parameters
        ----------
        view3d : {"picture", "model"}
            The export's ``view3d`` option (a Model3D is a model either way).

        Returns
        -------
        dict
            ``"glb"``: the model's GLB file, and ``"viewer"``: the camera, light and model for a page's viewer.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter import scene3d
        >>> svg.Model3D(scene3d.box()).__svgwriter_model3d__("picture")["glb"][:4]
        b'glTF'
        """
        from ._web import model_data

        return model_data(self)


def _read(source: PathLike | bytes, format: str | None) -> Node:
    """The nodes of the model file or bytes *source*."""
    from .formats import load

    return load(source, format)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
