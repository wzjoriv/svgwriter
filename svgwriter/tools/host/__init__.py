"""svgwriter inside other applications: the host-neutral half of every app extension.

An extension for a drawing application (the Inkscape extensions in ``plugins/inkscape`` today) is a thin
adapter: it reads the app's arguments, hands the drawing to these functions and gives the result back.
Running code on a drawing, saving through svgwriter and applying a theme live here, so every host
behaves the same and reports errors the same way (:class:`~svgwriter.errors.HostError`, whose message is
meant for the app's error dialog).

Examples
--------
>>> import svgwriter as svg
>>> from svgwriter.tools import host
>>> doc = host.load(b'<svg xmlns="http://www.w3.org/2000/svg"><rect id="box" width="4" height="4"/></svg>')
>>> host.run_code('doc["box"].label = "Box"', doc)
>>> doc["Box"].id
'box'
"""

from __future__ import annotations

from ._constants import PYTHON_VARIABLE
from ._core import (
    apply_theme,
    interpreter,
    load,
    parse_options,
    reported_warnings,
    run_code,
    save,
    selected,
    write,
)

__all__ = [
    "PYTHON_VARIABLE",
    "apply_theme",
    "interpreter",
    "load",
    "parse_options",
    "reported_warnings",
    "run_code",
    "save",
    "selected",
    "write",
]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
