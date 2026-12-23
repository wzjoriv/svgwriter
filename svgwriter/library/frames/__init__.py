"""Frames: devices and windows drawn around content, for mockups, screenshots and code.

Devices: ``svg.frames.phone(content)`` puts the content on a phone's screen, with a camera pill, a status bar
and a home indicator; ``tablet`` and ``laptop`` do the same on a tablet and on a laptop's lid. Windows:
``browser(content, url=..., tabs=[...])`` puts it in a browser under its tabs and address, ``window`` in a
desktop app window, ``editor(code, tabs=[...], files=[...])`` shows code in a code editor and
``terminal(session)`` commands and their output. Each fits or places the content on the screen, clips it and
returns a :class:`DeviceFrame` whose ``screen`` is a placement target. The colors are the theme's ``frame.*``
and ``code.*`` roles, and ``color_scheme="dark"`` draws a dark frame with its content in the dark theme. All
are components (``frames.phone``, ...), so saved files reopen them.

Examples
--------
>>> import svgwriter as svg
>>> sorted(svg.components.list("frames"))[:4]
['frames.browser', 'frames.editor', 'frames.laptop', 'frames.phone']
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
from ._devices import laptop, tablet
from ._editor import editor
from ._frame import DeviceFrame
from ._phone import phone
from ._terminal import terminal
from ._window import window

if TYPE_CHECKING:
    from ...model.elements import Element

__all__ = ["DeviceFrame", "browser", "editor", "laptop", "phone", "tablet", "terminal", "window"]

_CODE = 'def greet(name):\n    """Say hello."""\n    return f"Hi {name}!"\n\nprint(greet("frames"))'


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
tablet = _recorded("frames.tablet", category="frames", preview=lambda: tablet(_sample(410, 590), (410, 590)))(tablet)
laptop = _recorded("frames.laptop", category="frames", preview=lambda: laptop(_sample(640, 400), (640, 400)))(laptop)
window = _recorded("frames.window", category="frames",
                   preview=lambda: window(_sample(480, 300), title="Preview", shadow=1))(window)
editor = _recorded("frames.editor", category="frames",
                   preview=lambda: editor(_CODE, tabs=["greet.py", "notes.md"], files=["src/", "  greet.py"],
                                          highlight=3))(editor)
terminal = _recorded("frames.terminal", category="frames",
                     preview=lambda: terminal("$ python greet.py\nHi frames!\n$ ", title="shell"))(terminal)
_COMPONENTS.seal()

__dir__ = _public_dir(globals())
