"""Device frames: a phone or a browser window drawn around content, for mockups and screenshots.

``svg.frames.phone(content)`` puts the content on a phone's screen, with a camera pill, a status bar and a
home indicator; ``svg.frames.browser(content, url=..., tabs=[...])`` puts it in a browser window under its
tabs and address. Each fits the content to the screen, clips it to the rounded corners and returns a
:class:`DeviceFrame` whose ``screen`` is a placement target. The colors are the theme's ``frame.*`` roles,
and ``color_scheme="dark"`` draws a dark frame with its content in the dark theme. Both are components (``frames.phone``, ``frames.browser``), so saved
files reopen them.

Examples
--------
>>> import svgwriter as svg
>>> sorted(svg.components.list("frames"))
['frames.browser', 'frames.phone']
>>> doc = svg.Document(420, 820)
>>> phone = doc.add(svg.frames.phone(svg.rect(0, 0, 360, 760, fill="#dbeafe"))).translate(16, 16)
>>> note = doc.add(svg.text("Inbox", font_size=20)).place(phone.screen.center, at="center")
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._component import COMPONENTS as _COMPONENTS
from ..._internal._component import recorded as _recorded
from ..._internal._namespace import public_dir as _public_dir
from ._browser import browser
from ._frame import DeviceFrame
from ._phone import phone

if TYPE_CHECKING:
    from ...model.elements import Element

__all__ = ["DeviceFrame", "browser", "phone"]


def _sample(width: float, height: float) -> Element:
    """A page of colored bars, the content of the frames' previews."""
    from ...model.elements import Group, Rect

    page = Group(Rect(0, 0, width, height, fill="#eef2ff"))
    for index, (left, top, wide, tall) in enumerate(((0.08, 0.1, 0.84, 0.22), (0.08, 0.38, 0.4, 0.2),
                                                       (0.52, 0.38, 0.4, 0.2), (0.08, 0.64, 0.84, 0.06))):
        page.add(Rect(left * width, top * height, wide * width, tall * height, rx=min(width, height) * 0.03,
                      fill=("#6366f1", "#a5b4fc", "#c7d2fe", "#e0e7ff")[index]))
    return page


phone = _recorded("frames.phone", category="frames", preview=lambda: phone(_sample(360, 760)))(phone)
browser = _recorded("frames.browser", category="frames",
                    preview=lambda: browser(_sample(640, 400), (640, 400), url="https://example.org",
                                            tabs=["Home"]))(browser)
_COMPONENTS.seal()

__dir__ = _public_dir(globals())
