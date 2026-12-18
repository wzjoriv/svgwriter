"""
CSS transforms in a read file (``style="transform: ..."`` and 3D functions in ``transform``) made real matrices.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.transform.matrix3d import Matrix3D

__all__ = ["read_css_transforms"]


def read_css_transforms(root: Element) -> None:
    """Give every element under *root* the transform its CSS ``transform`` property or 3D ``transform`` text means.

    The ``transform`` property in ``style`` wins over the attribute. A 3D transform becomes the element's
    :attr:`~svgwriter.model.elements.Transformable.matrix_3d`, so it is drawn as the same transform set from
    Python would be. A ``transform`` attribute that is neither SVG nor CSS is dropped, as viewers ignore it.

    Parameters
    ----------
    root : Element
        The tree just read.

    Examples
    --------
    >>> from svgwriter.formats.io import parse
    >>> root = parse('<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="4" '
    ...              'transform="rotateY(60)"/></svg>')
    >>> root.children[0].matrix.a
    0.5
    """
    from ..._internal._css_transform import parse_css_transform
    from ...model.elements import Transformable
    from ...model.transform.transform import Transform

    for element in root.iter():
        if not isinstance(element, Transformable):
            continue
        style = element.attributes.get("style")
        if style is not None and "transform" in str(style):
            declared = element.style
            if "transform" in declared:
                try:
                    matrix = parse_css_transform(str(declared["transform"]))
                except ValueError:
                    continue
                del declared["transform"]
                element.style = declared
                _apply(element, matrix)
                continue
        raw = element.attributes.get("transform")
        if not isinstance(raw, str):
            continue
        try:
            Transform.from_string(raw)
        except ValueError:
            element.attributes.pop("transform")
            try:
                _apply(element, parse_css_transform(raw))
            except ValueError:
                continue


def _apply(element: Element, matrix: Matrix3D) -> None:
    """Set *matrix* on *element*: as its 2D matrix when it is one, else as its 3D transform."""
    from ...model.transform.matrix3d import Matrix3D

    if matrix.is_affine and Matrix3D.from_matrix(flat := matrix.to_matrix()) == matrix:
        element.matrix = flat  # type: ignore[attr-defined]
    else:
        element.matrix_3d = matrix  # type: ignore[attr-defined]
