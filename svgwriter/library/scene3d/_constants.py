"""
Constants for ``svgwriter.library.scene3d``: camera defaults, the default light, seams and previews.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "AMBIENT",
    "DEFAULT_COLOR",
    "DEFAULT_DISTANCE",
    "DEFAULT_FOV",
    "DEFAULT_FAR",
    "DEFAULT_HEIGHT",
    "DEFAULT_NEAR",
    "DEFAULT_ORTHOGRAPHIC_HEIGHT",
    "DEFAULT_UP",
    "DEFAULT_WIDTH",
    "EPSILON",
    "KEY_LIGHT",
    "PREVIEW_AZIMUTH",
    "PREVIEW_ELEVATION",
    "PREVIEW_FOV",
    "PREVIEW_MARGIN",
    "PREVIEW_SIZE",
    "SAVED_COMPRESSION_LEVEL",
    "SAVED_INLINE_VALUES",
    "SEAM_WIDTH",
    "SPHERE_RINGS",
    "SPHERE_SEGMENTS",
]

DEFAULT_COLOR: Final = "#5b8def"
"""Material colour when none is given."""
AMBIENT: Final = 0.35
"""Share of a Lambert material's colour that shows on faces turned away from the light."""
KEY_LIGHT: Final = (-0.45, 0.65, 0.6)
"""Direction towards the built-in key light in camera space (upper left, in front), until lights arrive."""

DEFAULT_FOV: Final = 50.0
"""Vertical field of view of a perspective camera, in degrees."""
DEFAULT_NEAR: Final = 0.1
"""Near plane distance; faces with a corner nearer than this are dropped."""
DEFAULT_FAR: Final = 1000.0
"""Far plane distance; faces whose centre is farther than this are dropped."""
DEFAULT_DISTANCE: Final = 5.0
"""Camera distance from its target when none is given."""
DEFAULT_ORTHOGRAPHIC_HEIGHT: Final = 4.0
"""World units an orthographic camera shows from the bottom to the top of the view."""
DEFAULT_UP: Final = (0.0, 1.0, 0.0)
"""The world's up direction: y up."""

DEFAULT_WIDTH: Final = 400.0
"""View width in user units."""
DEFAULT_HEIGHT: Final = 300.0
"""View height in user units."""
SEAM_WIDTH: Final = 0.6
"""Width of the same-colour stroke around each opaque face that hides hairline seams between neighbours."""

SPHERE_SEGMENTS: Final = 32
"""Segments around a sphere's equator."""
SPHERE_RINGS: Final = 16
"""Rings from a sphere's south pole to its north pole."""

PREVIEW_SIZE: Final = 200.0
"""Width and height of a preview picture."""
PREVIEW_AZIMUTH: Final = 35.0
"""Camera azimuth of preview pictures, in degrees."""
PREVIEW_ELEVATION: Final = 25.0
"""Camera elevation of preview pictures, in degrees."""
PREVIEW_FOV: Final = 35.0
"""Field of view of preview pictures, in degrees."""
PREVIEW_MARGIN: Final = 1.15
"""How much room a preview leaves around the bounding sphere of what it shows."""

SAVED_INLINE_VALUES: Final = 64
"""Largest mesh array (in numbers) a saved view writes as a plain list; larger ones are compressed."""
SAVED_COMPRESSION_LEVEL: Final = 9
"""zlib level for the mesh arrays of a saved view."""

EPSILON: Final = 1e-12
"""Lengths below this count as zero."""
