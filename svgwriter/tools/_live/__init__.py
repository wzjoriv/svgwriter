"""
The live page shared by ``svgwriter preview`` and ``show()``: its HTML, style, script and control form.
"""

from __future__ import annotations

from ._constants import DISCONNECTS, PAGE_SCRIPT, PAGE_STYLE, PAGE_TEMPLATE, VERSION_POLL_MS
from ._form import controls_form, readouts
from ._server import ExclusiveServer

__all__ = ["DISCONNECTS", "PAGE_SCRIPT", "PAGE_STYLE", "PAGE_TEMPLATE", "ExclusiveServer", "VERSION_POLL_MS", "controls_form", "readouts"]
