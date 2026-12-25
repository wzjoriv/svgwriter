"""
The ``extrude`` and ``text`` primitives: outlines and words pushed along z.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._presets import SHAPES3D
from .._kept import remade
from .._units import positive_lengths, world_length
from . import Mesh

if TYPE_CHECKING:
    from ....types import ArrayLike, Geometry, LengthLike
    from ..materials import Material

__all__ = ["extrude", "text"]


@SHAPES3D.register
@remade
def extrude(outline: Geometry | ArrayLike, depth: LengthLike = 1.0, *, center: bool = False,
            segments: int | None = None, tolerance: LengthLike | None = None, material: Material | str | None = None,
            name: str | None = None) -> Mesh:
    """A solid made by pushing a flat outline back and front along z: a letter, a logo, a keycap in plan.

    Parameters
    ----------
    outline : shape, PathData, str or array_like
        The outline. Points ``(N, 2)`` are one closed outline in the world's xy plane, y up; a shape, path
        data or a path string is read as drawn on the page, y down, so it stands upright facing the front,
        and may have several pieces and holes (a ring, the letters of a word), its curves cut into
        straight pieces.
    depth : float or length, optional
        Thickness along z, centered on ``z = 0``. Defaults to 1.
    center : bool, optional
        Move the outline so its box is centered on the origin in x and y, as the other primitives are.
        Defaults to False: an outline you draw keeps its x and y.
    segments : int, optional
        Straight pieces each curve becomes. Defaults to None: 8, unless *tolerance* is given.
    tolerance : float or length, optional
        Largest distance between a curve and its straight pieces, in world units, so big curves get more
        pieces than small ones. Defaults to None (*segments* decides).
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        For each piece, a polygon facing the front (+z), one facing the back and a quad per edge of its
        outline and of its holes.

    Raises
    ------
    ValueError
        If the depth is not positive, the outline has fewer than three distinct corners or encloses no area,
        *segments* is below 1, *tolerance* is not positive, or both are given.

    See Also
    --------
    prism : A regular polygon extruded along y.
    text : Words as a solid.

    Notes
    -----
    A contour inside an odd number of others is a hole (the even-odd rule), whatever its direction. Each
    hole is joined to its piece by a cut of no width, so a front or back is one polygon however many holes
    it has.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> wedge = scene3d.extrude([(0, 0), (2, 0), (0, 1)], depth=0.5)
    >>> wedge.face_sizes.tolist(), wedge.vertices[:, 2].max().item()
    ([3, 3, 4, 4, 4], 0.25)
    >>> key = scene3d.extrude(svg.rect(0, 0, 1, 1, rx=0.2), depth=0.3)
    >>> key.vertices[:, 1].min().item(), key.vertices[:, 1].max().item()
    (-1.0, 0.0)

    A frame: a square with a square hole has a front, a back and eight walls:

    >>> frame = scene3d.extrude("M0 0 H4 V4 H0 Z M1 1 H3 V3 H1 Z", depth=0.5)
    >>> len(frame.faces)
    10

    A big disc made smooth by a tolerance, centered on the origin:

    >>> disc = scene3d.extrude(svg.circle(5, 5, 4), 0.2, center=True, tolerance=0.01)
    >>> len(scene3d.extrude(svg.circle(5, 5, 4), 0.2).faces), len(disc.faces), [round(v, 6) for v in disc.bbox.center]
    (18, 48, [0.0, 0.0, 0.0])
    """
    from .._outlines import nest, outline_contours, solid

    depth, = positive_lengths(depth)
    contours = outline_contours(outline, segments=segments, tolerance=_tolerance(tolerance))
    if sum(len(contour) for contour in contours) < 3:
        raise ValueError(f"an outline to extrude has at least 3 distinct corners, got {sum(map(len, contours))}")
    pieces = nest(contours)
    if not pieces:
        raise ValueError("the outline to extrude encloses no area")
    vertices, faces = solid(pieces, depth)
    return Mesh(_centered(vertices) if center else vertices, faces, material=material, name=name)


@SHAPES3D.register
@remade
def text(content: str, depth: LengthLike = 0.2, *, size: LengthLike = 1.0, center: bool = True,
         segments: int | None = None, tolerance: LengthLike | None = None, material: Material | str | None = None,
         name: str | None = None, **properties: Any) -> Mesh:
    """Words as a solid: the outlines of the text's letters pushed back and front along z.

    Parameters
    ----------
    content : str
        The words, one line.
    depth : float or length, optional
        Thickness along z, centered on ``z = 0``. Defaults to 0.2.
    size : float or length, optional
        The font size in world units (about the height of a line). Defaults to 1.
    center : bool, optional
        Center the words' box on the origin in x and y. Defaults to True; False puts the start of the
        baseline on the origin, as for :class:`~svgwriter.Text` at ``(0, 0)``.
    segments, tolerance : optional
        How finely curves of the letters are cut, as for :func:`extrude`.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.
    **properties
        Font attributes of the text in Python spelling (``font_family``, ``font_weight``, ``font_style``,
        ``letter_spacing``...), as for :class:`~svgwriter.Text`.

    Returns
    -------
    Mesh
        The letters, reading along +x and standing up along +y, facing the front (+z).

    Raises
    ------
    ValueError
        If the depth or size is not positive, or the text draws nothing (empty or only spaces).

    See Also
    --------
    extrude : Any outline as a solid.
    Label3D : Flat text that faces the camera.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> word = scene3d.text("Hi", depth=0.25)
    >>> word.vertices[:, 2].max().item()
    0.125
    >>> [round(value, 6) for value in word.bbox.center]
    [0.0, 0.0, 0.0]
    """
    from ....model.elements import Text
    from .._outlines import nest, outline_contours, solid

    depth, size = positive_lengths(depth, size)
    outline = Text(content, font_size=float(size), **properties).outline()
    pieces = nest(outline_contours(outline, segments=segments, tolerance=_tolerance(tolerance)))
    if not pieces:
        raise ValueError(f"the text {content!r} draws nothing")
    vertices, faces = solid(pieces, depth)
    return Mesh(_centered(vertices) if center else vertices, faces, material=material, name=name)


def _centered(vertices: np.ndarray) -> np.ndarray:
    """*vertices* moved so their box is centered on the origin in x and y."""
    middle = (vertices.max(axis=0) + vertices.min(axis=0)) / 2
    return vertices - (middle[0], middle[1], 0.0) + 0.0


def _tolerance(value: LengthLike | None) -> float | None:
    return None if value is None else world_length(value, "tolerance")


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
