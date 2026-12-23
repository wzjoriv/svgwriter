"""Mockups: devices and windows drawn around content, for app screens, screenshots and code.

Devices: ``svg.mockups.Phone(content)`` puts the content on a phone's screen, with a camera, a status bar and a
home indicator, in five shapes (``shape="island"``, ``"notch"``, ``"punch_hole"``, ``"foldable"``, ``"flip"``);
``Tablet`` and ``Laptop`` do the same on a tablet and on a laptop's lid. Windows: ``Browser(content,
address=..., tabs=[...])`` puts it in a browser under its tabs and address, ``Window`` in a desktop app window,
``Editor(code, tabs=[...], files=[...])`` shows code in a code editor and ``Terminal(session)`` commands and
their output. Each fits the content to its screen and clips it; ``mockup.screen`` is a placement target,
``mockup.content`` the content and ``mockup.parts`` the named pieces of the frame, whose edits survive every
redraw. Setting a parameter (``phone.status = "10:10"``) draws the mockup again. Every mockup is a
:class:`Mockup`, a layout, and a component (``mockups.phone``, ...) tagged ``"device"`` or ``"window"``
(:func:`list`), so saved files reopen them. The colors are the theme's ``mockup.*`` and ``code.*`` roles, and
``color_scheme="dark"`` draws a dark mockup with its content in the dark theme.

Examples
--------
>>> import svgwriter as svg
>>> svg.mockups.list(tag="device")
['mockups.laptop', 'mockups.phone', 'mockups.tablet']
>>> doc = svg.Document(420, 820)
>>> phone = doc.add(svg.mockups.Phone(svg.rect(0, 0, 360, 760, fill="#dbeafe"))).translate(16, 16)
>>> note = doc.add(svg.text("Inbox", font_size=20)).place(phone.screen.center, at="center")
"""

from __future__ import annotations

import builtins
from typing import Final

from ..._internal._component import COMPONENTS as _COMPONENTS
from ..._internal._namespace import public_dir as _public_dir
from ._browser import Browser
from ._devices import Laptop, Tablet
from ._editor import Editor
from ._mockup import Mockup
from ._phone import Phone
from ._terminal import Terminal
from ._window import Window

__all__ = ["Browser", "Editor", "Laptop", "Mockup", "Phone", "Tablet", "Terminal", "Window", "list"]

_COMPONENTS.seal()

_RENAMED: Final = {
    "DeviceFrame": "use svg.mockups.Mockup", "phone": "use svg.mockups.Phone(content, ...)",
    "tablet": "use svg.mockups.Tablet(content, ...)", "laptop": "use svg.mockups.Laptop(content, ...)",
    "browser": "use svg.mockups.Browser(content, address=..., ...)", "window": "use svg.mockups.Window(content, ...)",
    "editor": "use svg.mockups.Editor(code, ...)", "terminal": "use svg.mockups.Terminal(session, ...)"}
"""The names of the former ``svg.frames``, with what replaced them, for the error naming the new one."""


def list(tag: str | None = None) -> builtins.list[str]:  # noqa: A001
    """The names of the mockups, built-in and registered (category ``"mockups"``), alphabetically.

    Parameters
    ----------
    tag : str, optional
        Only the mockups with this tag: ``"device"`` (phone, tablet, laptop) or ``"window"`` (browser, window,
        editor, terminal). Defaults to None, all of them.

    Returns
    -------
    list of str
        The component names (``"mockups.phone"``); ``svg.components.get(name)`` gives the class.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.mockups.list("window")
    ['mockups.browser', 'mockups.editor', 'mockups.terminal', 'mockups.window']
    """
    from ..components import list as listed

    return listed("mockups", tag=tag)


def __getattr__(name: str) -> object:
    if name in _RENAMED:
        raise AttributeError(f"svg.mockups has no {name!r} (the former svg.frames.{name}); {_RENAMED[name]}",
                             name=name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}", name=name)


__dir__ = _public_dir(globals())
