"""
Ready-made path effects: ``el.path_effect("roughen")``, ``"dash"``, ``"smooth"``, ``"stamp"``, ``"taper"``, ``"wiggle"``,
``"zigzag"``, ``"scallop"``, ``"sketch"``, ``"dotted"`` and ``"round_corners"``; add your own with ``@svg.registry.path_effect``.

Each turns an outline into new path data, so every format draws the result as it looks here. The built-ins are
the functions of :mod:`svgwriter.ops` (``svg.ops.roughen`` and so on), and all but ``wiggle`` (``el.wiggle`` is the animation ``el.animate.wiggle``) are also element methods of
the same name, with the same parameters in the same order: ``el.dash(6, 4)``, ``el.path_effect("dash", 6, 4)`` and
``svg.ops.dash(el, 6, 4)`` draw the same dashes.

Examples
--------
>>> import svgwriter as svg
>>> line = svg.line(0, 0, 40, 0, stroke="black")
>>> str(line.dash(8, 4).d) == str(line.path_effect("dash", 8, 4).d) == str(svg.ops.dash(line, 8, 4))
True
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.pathdata import PathData

from ..._internal._presets import PATH_EFFECTS as _PATH_EFFECTS
from ..._internal._presets import browsing as _browsing
from ...ops import dash, dotted, roughen, round_corners, scallop, sketch, smooth, stamp, taper, wiggle, zigzag

__all__ = ["dash", "dotted", "get", "list", "round_corners", "roughen", "scallop", "sketch", "smooth", "stamp", "swatches", "taper",
           "wiggle", "zigzag"]


get: Callable[[str], Callable[..., PathData]]
list, get, swatches = _browsing(_PATH_EFFECTS, __name__)

from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
