import sys
from http.server import BaseHTTPRequestHandler

import pytest

from svgwriter.tools._live import ExclusiveServer
from svgwriter.tools.show._server import ShowServer


def test_both_servers_share_the_exclusive_bind() -> None:
    show = ShowServer(0)
    try:
        assert isinstance(show.server, ExclusiveServer)
    finally:
        show.server.server_close()


def test_exclusive_server_refuses_a_taken_port() -> None:
    first = ExclusiveServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    port = first.server_address[1]
    try:
        assert ExclusiveServer.allow_reuse_address == (sys.platform != "win32")
        with pytest.raises(OSError):
            ExclusiveServer(("127.0.0.1", port), BaseHTTPRequestHandler)
    finally:
        first.server_close()
