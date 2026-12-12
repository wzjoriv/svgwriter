"""
The HTTP server under both live pages.
"""

from __future__ import annotations

import sys
from http.server import ThreadingHTTPServer

__all__ = ["ExclusiveServer"]


class ExclusiveServer(ThreadingHTTPServer):
    """Refuses a port another process listens on: Windows lets a reused address bind it twice."""

    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True
