"""
The live tab of a script: one browser tab per process, fed by ``show()`` and ``explore``.
"""

from __future__ import annotations

import atexit
import os
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TextIO

from ..._internal import _platform
from ...document import Document
from ..widgets import Control
from ._constants import BLANK, EXIT_SECONDS, PORT, PORT_TRIES, RECONNECT_SECONDS, TEMP_PREFIX, WAIT_STEP
from ._server import Panel, ShowServer

__all__ = ["BrowserBackend", "LiveTab", "save_temporary", "tab"]

Changed = Callable[[str, Any], None]


def save_temporary(document: Document, announce: Callable[[str], None] = print) -> Path:
    """Write *document* to a new temporary SVG file and say where it is."""
    descriptor, name = tempfile.mkstemp(prefix=TEMP_PREFIX, suffix=".svg", dir=_platform.temp_dir())
    os.close(descriptor)
    path = Path(name)
    path.write_text(document.to_string(), encoding="utf-8")
    announce(f"svgwriter: no browser or display here; the picture is saved at {path}")
    return path


class LiveTab:
    """One browser tab, opened on the first picture and updated in place by later ones.

    The server starts on the first :meth:`show`, on *port* or the next free one, in a daemon thread. A tab
    left open on that port by an earlier run reconnects within a second; otherwise the default browser
    opens one. When the program ends the tab keeps its last picture; a program with controls up keeps
    serving them until Ctrl+C when run from a terminal.

    Parameters
    ----------
    port : int, optional
        The first port to try; 0 picks any free one. Defaults to 8765.
    opener : callable, optional
        Opens a URL and says whether it could. Defaults to the default web browser.
    announce : callable, optional
        Says things to the person running the script. Defaults to :func:`print`.
    reconnect : float, optional
        Seconds to wait for a tab of an earlier run before opening one. Defaults to 1.
    at_exit : bool, optional
        Wait at exit for the tab to fetch the last picture (and, from a terminal, serve controls until Ctrl+C). Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.show import LiveTab
    >>> opened = []
    >>> live = LiveTab(port=0, opener=lambda url: opened.append(url) or True, reconnect=0, at_exit=False)
    >>> live.show(svg.Document(10, 10))
    >>> len(opened), len(live.server.views)
    (1, 1)
    >>> live.close()
    """

    def __init__(self, *, port: int = PORT, opener: Callable[[str], Any] = _platform.open_browser,
                 announce: Callable[[str], None] = print, reconnect: float = RECONNECT_SECONDS,
                 at_exit: bool = True) -> None:
        self.port, self.opener, self.announce = port, opener, announce
        self.reconnect, self.at_exit = reconnect, at_exit
        self.server: ShowServer | None = None
        self.opened = False
        self._lock = threading.Lock()

    def _start(self) -> ShowServer:
        if self.server is not None:
            return self.server
        tried = [0] if self.port == 0 else range(self.port, self.port + PORT_TRIES)
        failure: OSError | None = None
        for port in tried:
            try:
                server = ShowServer(port)
            except OSError as error:
                failure = error
                continue
            server.start()
            self.server = server
            if self.at_exit:
                atexit.register(self._finish)
            return server
        raise failure or OSError("no free port")

    def _open(self, server: ShowServer) -> None:
        if self.opened:
            return
        self.opened = True
        if self.reconnect > 0 and server.seen.wait(self.reconnect):
            return
        if not self.opener(server.url):
            self.announce(f"svgwriter: showing at {server.url}")

    def show(self, document: Document) -> None:
        """Show *document* as the newest picture of the tab.

        Parameters
        ----------
        document : Document
            The picture.
        """
        with self._lock:
            server = self._start()
            server.push(document._repr_svg_())
            self._open(server)

    def backend(self) -> BrowserBackend:
        """A widget backend that puts an ``explore`` panel beside the picture in this tab.

        Returns
        -------
        BrowserBackend
            The backend.
        """
        return BrowserBackend(self)

    def close(self) -> None:
        """Stop serving."""
        if self.server is not None:
            self.server.close()
            self.server = None

    def _finish(self) -> None:
        server = self.server
        if server is None or not self.opened:
            return
        if server.panels and _interactive():
            self.announce(f"svgwriter: controls at {server.url}; press Ctrl+C to stop")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                return
        deadline = time.monotonic() + EXIT_SECONDS
        while server.fetched < server.version and time.monotonic() < deadline:
            time.sleep(WAIT_STEP)


def _interactive() -> bool:
    """Whether someone can press Ctrl+C: stdin is a terminal (not a test, a build or a pipe)."""
    stream = sys.stdin
    if stream is None or not stream.isatty():
        return False
    if sys.platform != "win32":
        return True
    return _windows_console(stream)


def _windows_console(stream: TextIO) -> bool:
    """Whether a Windows stream is a real console; the ``NUL`` device also reports ``isatty()``."""
    if sys.platform != "win32":
        return True
    import ctypes
    import msvcrt

    try:
        handle = msvcrt.get_osfhandle(stream.fileno())
    except (OSError, ValueError):
        return False
    mode = ctypes.c_uint32()
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))


class BrowserBackend:
    """An ``explore`` backend showing the controls as HTML inputs beside the picture in a :class:`LiveTab`.

    Parameters
    ----------
    live : LiveTab
        The tab.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools.show import LiveTab
    >>> live = LiveTab(port=0, opener=lambda url: True, reconnect=0, at_exit=False)
    >>> view = svg.explore(lambda r=5: svg.circle(r, r, r), backend=live.backend())
    >>> live.server.submit({"r": 7})[0], view.values
    (200, {'r': 7})
    >>> live.close()
    """

    debounced = True

    def __init__(self, live: LiveTab) -> None:
        self.live = live
        self._panel: Panel | None = None
        self._key: str | None = None

    def panel(self, controls: Mapping[str, Control], values: Mapping[str, Any], changed: Changed) -> None:
        with self.live._lock:
            self.live._start()
        self._panel, self._key = Panel(controls, values, changed), None

    def sync(self, values: Mapping[str, Any]) -> None:
        if self._key is None:
            if self._panel is not None:
                self._panel.values.update(values)
        elif self.live.server is not None:
            self.live.server.sync(self._key, values)

    def draw(self, svg: str) -> None:
        server = self.live._start()
        self._key = server.push(svg, key=self._key, panel=self._panel if self._key is None else None)

    def fail(self, message: str | None) -> None:
        if self._key is None:
            if not message:
                return
            self.draw(BLANK)
        if self.live.server is not None and self._key is not None:
            self.live.server.fail(self._key, message)

    def show(self) -> None:
        with self.live._lock:
            self.live._open(self.live._start())


_TAB: LiveTab | None = None


def tab() -> LiveTab:
    """The process's live tab, made on first use."""
    global _TAB
    if _TAB is None:
        _TAB = LiveTab()
    return _TAB
