"""
Constants for ``svgwriter.tools.show``: the live tab's port, timings, history and fallbacks.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BLANK",
    "DEBOUNCE_MS",
    "EXIT_SECONDS",
    "GAP",
    "HISTORY",
    "LIVE_PANELS",
    "MILLISECONDS",
    "PORT",
    "PORT_TRIES",
    "RECONNECT_SECONDS",
    "ROW_WIDTH",
    "TEMP_PREFIX",
    "TITLE",
    "TK_HINT",
    "WAIT_STEP",
]

PORT: Final = 8765
"""The live tab's port: fixed, so a script run again finds the tab its last run left open."""
PORT_TRIES: Final = 20
"""Ports tried after :data:`PORT` when other scripts hold it; each process gets its own tab."""
RECONNECT_SECONDS: Final = 1.0
"""How long a new process waits for a tab left open by an earlier run before opening one."""
EXIT_SECONDS: Final = 5.0
"""How long a finishing script waits for its tab to fetch the last picture."""
WAIT_STEP: Final = 0.05
HISTORY: Final = 30
"""Pictures kept in the tab's history strip."""
LIVE_PANELS: Final = 8
"""Newest pictures that keep their controls working; older ones stay as pictures, their controls dropped."""
GAP: Final = 16
"""Space between pictures shown side by side, in user units."""
ROW_WIDTH: Final = 960
"""Widest row of pictures ``show()`` makes before wrapping the rest into more rows, in user units."""
MILLISECONDS: Final = 1000
DEBOUNCE_MS: Final = 80
"""How long the page waits after the last edit of a control before sending it."""
BLANK: Final = '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>'
"""The picture an ``explore`` whose first drawing failed starts with, under its error."""
TITLE: Final = "svgwriter"
TEMP_PREFIX: Final = "svgwriter-show-"
TK_HINT: Final = ("show(window=True) needs Tk, which this Python does not have; install it (python3-tk on "
                  "Debian/Ubuntu, python3-tkinter on Fedora, python-tk on Homebrew, tk on conda) or leave out "
                  "window=True to see the picture in the browser")
