"""
The live page shared by ``svgwriter preview`` and ``show()``: its HTML, style, script and control form.
"""

from __future__ import annotations

from ._constants import DISCONNECTS, VERSION_POLL_MS
from ._form import controls_form, readouts
from ._page import page_style, render_page
from ._server import ExclusiveServer

__all__ = ["DISCONNECTS", "ExclusiveServer", "VERSION_POLL_MS", "controls_form", "page_style", "readouts", "render_page"]
