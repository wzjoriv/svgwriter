"""Basic shapes and ``<path>``.

Modules
-------
_base    ``Shape`` and length helpers
_basic   rect, circle, ellipse, line
_poly    polyline, polygon
_path    path
_nodes   path nodes (``path[i]``)
_connector  connector (a path joining two objects)
"""

from __future__ import annotations

from ._base import Shape
from ._circle import Circle
from ._connector import Connector, ConnectorKind
from ._ellipse import Ellipse
from ._line import Line
from ._nodes import PathNode
from ._path import Path
from ._poly import Polyline
from ._polygon import Polygon
from ._rect import Rect

__all__ = ["Circle", "Connector", "ConnectorKind", "Ellipse", "Line", "Path", "PathNode", "Polygon", "Polyline", "Rect", "Shape"]


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
