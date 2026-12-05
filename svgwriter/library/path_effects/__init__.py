"""
Ready-made path effects: ``el.path_effect("roughen")``, ``"dash"``, ``"stamp"`` and ``"taper"``; add your own with
``@svg.registry.path_effect``.

Each turns an outline into new path data, so every format draws the result as it looks here. The built-ins are
the functions of :mod:`svgwriter.ops` (``svg.ops.roughen`` and so on) and the element methods of the same name,
with the same parameters in the same order: ``el.dash(6, 4)``, ``el.path_effect("dash", 6, 4)`` and
``svg.ops.dash(el, 6, 4)`` draw the same dashes.

Examples
--------
>>> import svgwriter as svg
>>> line = svg.line(0, 0, 40, 0, stroke="black")
>>> str(line.dash(8, 4).d) == str(line.path_effect("dash", 8, 4).d) == str(svg.ops.dash(line, 8, 4))
True
"""

from __future__ import annotations

from ..._internal._presets import PATH_EFFECTS, browsing
from ...ops import dash, roughen, stamp, taper

__all__ = ["dash", "get", "list", "roughen", "stamp", "swatches", "taper"]

PATH_EFFECTS(roughen)
PATH_EFFECTS(dash)
PATH_EFFECTS(stamp, fills=True)
PATH_EFFECTS(taper, fills=True)


list, get, swatches = browsing(PATH_EFFECTS, __name__)

from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
