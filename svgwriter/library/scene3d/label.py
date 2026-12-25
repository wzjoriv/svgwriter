"""
:class:`Label3D`: flat text placed in a world, painted in order with the faces around it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import LABEL_COLOR, LABEL_ORDER, LABEL_SIZE
from ._kept import remade
from ._units import world_length
from .world import Node

if TYPE_CHECKING:
    from ...types import ColorLike, LengthLike
    from .camera import Camera
    from .mesh import Mesh

__all__ = ["Label3D"]


class Label3D(Node):
    """Flat text in the world: a name on a part, a value over a bar, a caption beside a planet.

    The label is the outline of its letters, centered on its node's origin and painted with the faces
    around it, so what stands in front of it hides it. It turns to face the camera wherever it looks
    from (``face_camera``), or lies in its node's xy plane, readable from the front (+z), like a sign;
    ``on_top`` paints it over everything else in the view.

    Parameters
    ----------
    text : str
        The words, one line.
    size : float or length, optional
        The font size in world units, or a length (``"4mm"``) in any unit. Defaults to 0.25.
    color : color, optional
        The text color: any color, or a palette name of the theme (followed like a material's).
        Defaults to ``"foreground"``, the theme's text color.
    segments, tolerance : optional
        How finely curves of the letters are cut, as for :func:`~svgwriter.scene3d.extrude`: *segments*
        straight pieces per curve (8 by default), or as many as keep within *tolerance* of the curve.
    face_camera : bool, optional
        Turn to face the camera (keeping the node's position and scale). Defaults to True.
    on_top : bool, optional
        Paint over every face of the view, even those in front of it. Defaults to False.
    name : str, optional
        A name to find the node by. Defaults to None.
    visible : bool, optional
        Whether the label is drawn. Defaults to True.
    **properties
        Font attributes in Python spelling (``font_family``, ``font_weight``...), as for :class:`~svgwriter.Text`.

    Raises
    ------
    ValueError
        If the size is not positive or the text draws nothing (empty or only spaces).

    See Also
    --------
    text : Words as a solid.
    View3D.project : A world point on the page, for 2D labels and callouts over the view.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> world = scene3d.World()
    >>> _ = world.add(scene3d.box())
    >>> tag = world.add(scene3d.Label3D("box", size=0.3)).translate(0, 0.8, 0)
    >>> tag.text, tag.position
    ('box', Point3D(x=0.0, y=0.8, z=0.0))
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20, distance=5)
    >>> view = scene3d.View3D(world, camera, width=200, height=150)
    >>> len(view.faces)   # the box's three faces and one path per letter
    6

    A label always in view, even behind the box:

    >>> hidden = scene3d.Label3D("back", on_top=True)
    >>> hidden.on_top
    True
    """

    _REMADE = ("_mesh", "_size", "_curves")

    @remade
    def __init__(self, text: str, *, size: LengthLike = LABEL_SIZE, color: ColorLike = LABEL_COLOR,
                 face_camera: bool = True, on_top: bool = False, segments: int | None = None,
                 tolerance: LengthLike | None = None, name: str | None = None, visible: bool = True,
                 **properties: Any) -> None:
        from ...model.elements import Text
        from ._outlines import caps, nest, outline_contours
        from .materials import Flat
        from .mesh import Mesh

        height = world_length(size, "label size")
        if not height > 0:
            raise ValueError(f"a label's size is positive, got {size}")
        super().__init__(name=name, visible=visible)
        fine = None if tolerance is None else world_length(tolerance, "tolerance")
        pieces = nest(outline_contours(Text(str(text), font_size=height, **properties).outline(), segments=segments,
                                       tolerance=fine))
        if not pieces:
            raise ValueError(f"the label {text!r} draws nothing")
        flat = np.concatenate([contour for outer, holes in pieces for contour in (outer, *holes)])
        faces: list[list[int]] = []
        start = 0
        for outer, holes in pieces:
            rings = []
            for contour in (outer, *holes):
                rings.append(np.arange(start, start + len(contour)))
                start += len(contour)
            faces.append(caps(flat, rings[0], rings[1:]))
        middle = (flat.max(axis=0) + flat.min(axis=0)) / 2
        vertices = np.column_stack([flat - middle, np.zeros(len(flat))]) + 0.0
        self._text = str(text)
        self._size = height
        self._font = dict(properties)
        self._curves = {key: value for key, value in (("segments", segments), ("tolerance", fine)) if value is not None}
        self._mesh: Mesh = Mesh(vertices, faces, material=Flat(color, double_sided=True, render_order=LABEL_ORDER))
        self.face_camera = bool(face_camera)
        self.on_top = bool(on_top)

    def __repr__(self) -> str:
        return f"<Label3D {self._text!r}>"

    @property
    def text(self) -> str:
        """The words.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> label3_d = scene3d.Label3D("Mars")
        >>> label3_d.text
        'Mars'
        """
        return self._text

    @property
    def size(self) -> float:
        """The font size in world units.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> label3_d = scene3d.Label3D("Mars", size=0.5)
        >>> label3_d.size
        0.5
        """
        return self._current()._size

    @property
    def color(self) -> ColorLike:
        """The text color, as given.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> label3_d = scene3d.Label3D("Mars", color="tomato")
        >>> label3_d.color
        'tomato'
        """
        return self._mesh.material.color

    @property
    def font(self) -> dict[str, Any]:
        """The font attributes, as given.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> label3_d = scene3d.Label3D("Mars", font_weight="bold")
        >>> label3_d.font
        {'font_weight': 'bold'}
        """
        return dict(self._font)

    @property
    def curves(self) -> dict[str, float]:
        """How finely the letters' curves were cut: ``segments`` or ``tolerance`` as given, empty for the default.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> label3_d = scene3d.Label3D("Mars", tolerance=0.001)
        >>> label3_d.curves, scene3d.Label3D("Mars").curves
        ({'tolerance': 0.001}, {})
        """
        return dict(self._current()._curves)

    @property
    def vertices(self) -> np.ndarray:
        """Corners of the letters ``(N, 3)`` in the label's own xy plane (read-only).

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> label3_d = scene3d.Label3D("I")
        >>> label3_d.vertices[:, 2].max().item()
        0.0
        """
        return self._current()._mesh.vertices

    def _drawn(self, matrix: np.ndarray, camera: Camera | None) -> tuple[Mesh, np.ndarray]:
        """The letters and their ``(4, 4)`` world matrix: *matrix*, turned to face *camera* when the label does."""
        letters = self._current()._mesh
        if not self.face_camera or camera is None:
            return letters, matrix
        turn = np.asarray(camera.world_matrix)[:3, :3]
        turn = turn / np.linalg.norm(turn, axis=0)
        facing = np.eye(4)
        facing[:3, :3] = turn * np.linalg.norm(matrix[:3, :3], axis=0)
        facing[:3, 3] = matrix[:3, 3]
        return letters, facing


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
