"""
Faces to SVG: one ``<path>`` per visible face, filled with its shaded colour.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ...._internal._drawable import Drawable
from ...._internal._numbers import format_number
from .._constants import SEAM_WIDTH

if TYPE_CHECKING:
    import numpy as np

    from ....model.elements import Path

__all__ = ["Face", "face_path"]


@dataclass(frozen=True, slots=True)
class Face(Drawable):
    """One visible face ready to paint: viewport corners ``(K, 2)``, a ``#rrggbb`` fill and an opacity.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.render.emit import Face
    >>> Face(np.zeros((3, 2)), "#ff0000", 1.0).fill
    '#ff0000'
    """

    points: np.ndarray
    fill: str
    opacity: float

    def __svgwriter__(self) -> Any:
        """The face as its path (``doc.add(face)``, notebook display)."""
        return face_path(self)


def face_path(face: Face) -> Path:
    """The face as a closed path; opaque faces get a thin same-colour stroke that hides seams.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.render.emit import Face, face_path
    >>> face_path(Face(np.array([[0, 0], [4, 0], [0, 3.5]]), "#00ff00", 0.5)).d
    PathData('M0 0 L4 0 L0 3.5 Z')
    """
    from ....model.elements import Path

    corners = " L".join(f"{format_number(float(x))} {format_number(float(y))}" for x, y in face.points)
    if face.opacity < 1:
        return Path(d=f"M{corners} Z", fill=face.fill, fill_opacity=face.opacity)
    return Path(d=f"M{corners} Z", fill=face.fill, stroke=face.fill, stroke_width=SEAM_WIDTH,
                stroke_linejoin="round")
