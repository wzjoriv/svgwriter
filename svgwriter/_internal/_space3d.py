"""
Reading the 3D state elements keep: their 4x4 transform, perspective and hidden backfaces.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ._constants import BACKFACE, MATRIX_3D

if TYPE_CHECKING:
    from ..model.transform.matrix3d import Matrix3D

__all__ = ["faces_away", "has_perspective", "matrix_3d_of", "own_homography"]

def matrix_3d_of(element: Any) -> Matrix3D | None:
    """The element's 3D transform, or None when it has only a 2D one.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._space3d import matrix_3d_of
    >>> matrix_3d_of(svg.rect(0, 0, 4, 4)) is None, matrix_3d_of(svg.rect(0, 0, 4, 4).rotate_y(30)) is None
    (True, False)
    """
    return getattr(element, "__dict__", {}).get(MATRIX_3D)


def has_perspective(element: Any) -> bool:
    """Whether the element's own transform projects with perspective (so its geometry is baked on output).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._space3d import has_perspective
    >>> has_perspective(svg.rect(0, 0, 4, 4).rotate_y(30)), has_perspective(svg.rect(0, 0, 4, 4).rotate_y(30).perspective(100))
    (False, True)
    """
    matrix = matrix_3d_of(element)
    return matrix is not None and not matrix.is_affine


def own_homography(element: Any) -> Any:
    """The element's own transform as a ``(3, 3)`` projective map of the plane (numpy array).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._space3d import own_homography
    >>> own_homography(svg.rect(0, 0, 1, 1).translate(2, 0)).tolist()
    [[1.0, 0.0, 2.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    """
    import numpy as np

    matrix = matrix_3d_of(element)
    if matrix is not None:
        return matrix.homography
    m = getattr(element, "matrix", None)
    if m is None:
        return np.eye(3)
    return np.array([[m.a, m.c, m.e], [m.b, m.d, m.f], [0.0, 0.0, 1.0]])


def faces_away(element: Any) -> bool:
    """Whether *element* hides its back (``backface_visible = False``) and its back faces the viewer.

    The accumulated 3D transform of the element and its ancestors decides, as in CSS: the back faces
    the viewer when the third diagonal entry of its inverse is negative.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._space3d import faces_away
    >>> card = svg.rect(0, 0, 4, 4).rotate_y(120)
    >>> card.backface_visible = False
    >>> faces_away(card), faces_away(svg.rect(0, 0, 4, 4).rotate_y(120))
    (True, False)
    """
    from ..model.transform.matrix import Matrix
    from ..model.transform.matrix3d import Matrix3D

    if getattr(element, "__dict__", {}).get(BACKFACE, True):
        return False
    total = Matrix3D()
    node = element
    while node is not None:
        own = matrix_3d_of(node)
        if own is not None:
            total = own @ total
        elif isinstance(getattr(node, "matrix", None), Matrix):
            total = Matrix3D.from_matrix(node.matrix) @ total
        node = node.parent
    try:
        return total.inverse().values[10] < 0
    except ValueError:
        return False
