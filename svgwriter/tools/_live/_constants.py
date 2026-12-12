"""
Constants of the live page shared by ``svgwriter preview`` and ``show()``: control sizing, polling and dropped connections.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "DISCONNECTS",
    "OPTION_CHARACTER",
    "OPTION_PADDING",
    "VERSION_POLL_MS",
]

OPTION_CHARACTER: Final = 1.15
OPTION_PADDING: Final = 18
VERSION_POLL_MS: Final = 700
DISCONNECTS: Final = (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)
