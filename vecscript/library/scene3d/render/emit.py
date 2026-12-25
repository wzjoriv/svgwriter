"""
Faces to SVG: one ``<path>`` per visible face (one subpath per piece of it), filled with its shaded color.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ...._internal._numbers import format_number
from ...._internal._pictured import Pictured
from .._constants import SEAM_WIDTH

if TYPE_CHECKING:
    import numpy as np

    from ....model.elements import Path

__all__ = ["Face", "face_path"]


@dataclass(frozen=True, slots=True)
class Face(Pictured):
    """One visible face ready to paint: its pieces in viewport coordinates, a ``#rrggbb`` fill and an opacity.

    A face cut by other faces' planes keeps its pieces that paint together in one path, so the cuts
    leave no hairlines; *seam* is the width of the same-color stroke that covers the edges it shares
    with other faces (none when 0 or when the face is see-through).

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.emit import Face
    >>> Face((np.zeros((3, 2)),), "#ff0000", 1.0).fill
    '#ff0000'
    """

    polygons: tuple[np.ndarray, ...]
    fill: str
    opacity: float
    seam: float = SEAM_WIDTH

    def __vecscript__(self) -> Any:
        """The face as its path (``doc.add(face)``, notebook display)."""
        return face_path(self)


def face_path(face: Face, *, grouped: bool = False) -> Path:
    """The face as a closed path, a subpath per piece; opaque faces get the thin same-color seam stroke.

    With *grouped*, the stroke's width and joins are left to the group the path goes in (a view sets them once).

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.emit import Face, face_path
    >>> face_path(Face((np.array([[0, 0], [4, 0], [0, 3.5]]),), "#00ff00", 0.5)).d
    PathData('M0 0 L4 0 L0 3.5 Z')
    """
    from ....model.elements import Path

    d = " ".join("M" + " L".join(f"{format_number(float(x))} {format_number(float(y))}" for x, y in polygon) + " Z"
                 for polygon in face.polygons)
    if face.opacity < 1:
        return Path(d=d, fill=face.fill, fill_opacity=face.opacity)
    if face.seam <= 0:
        return Path(d=d, fill=face.fill)
    if grouped:
        return Path(d=d, fill=face.fill, stroke=face.fill)
    return Path(d=d, fill=face.fill, stroke=face.fill, stroke_width=face.seam, stroke_linejoin="round")
