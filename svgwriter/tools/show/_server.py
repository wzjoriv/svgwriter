"""
The live tab's server: the preview page, fed pictures by ``show()`` and controls by ``explore``.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .._live import (
    DISCONNECTS,
    PAGE_SCRIPT,
    PAGE_STYLE,
    PAGE_TEMPLATE,
    VERSION_POLL_MS,
    controls_form,
    readouts,
)
from ..widgets import Control
from ._constants import DEBOUNCE_MS, HISTORY, MILLISECONDS, TITLE

__all__ = ["ShowServer"]

Changed = Callable[[str, Any], None]


class _Server(ThreadingHTTPServer):
    """Refuses a port another process listens on: Windows lets a reused address bind it twice."""

    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


class ShowServer:
    """Serve the live page at ``http://127.0.0.1:<port>`` with the pictures pushed to it, newest selected.

    The page asks for ``/version`` a few times a second and fetches ``/state`` when it changes, so a tab
    left open by an earlier run picks up a new process on the same port. Each :meth:`push` adds a picture to
    the history strip; while a panel of controls is up, its redraws replace the newest picture instead.

    Parameters
    ----------
    port : int
        The local port; 0 picks a free one.

    Raises
    ------
    OSError
        If the port is taken.
    """

    def __init__(self, port: int) -> None:
        self.version = time.time_ns() // MILLISECONDS
        self.views: list[dict[str, str]] = []
        self.controls: dict[str, Control] = {}
        self.values: dict[str, Any] = {}
        self.error = ""
        self.fetched = -1
        self.seen = threading.Event()
        self._count = 0
        self._changed: Changed | None = None
        self._quiet = False
        self._lock = threading.RLock()
        self.server = _Server(("127.0.0.1", port), self._handler())
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        """Where the page is served."""
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}/"

    def start(self) -> None:
        """Serve from a daemon thread, which ends with the program."""
        self._thread = threading.Thread(target=self.server.serve_forever, name="svgwriter-show", daemon=True)
        self._thread.start()

    def close(self) -> None:
        """Stop serving."""
        if self._thread is not None:
            self.server.shutdown()
        self.server.server_close()

    def push(self, svg: str, *, replace: bool = False) -> None:
        """Show *svg* as the newest picture, added to the history or (*replace*) in place of the newest."""
        with self._lock:
            if replace and self.views:
                self.views[-1] = {**self.views[-1], "svg": svg}
            else:
                self._count += 1
                self.views = [*self.views, {"name": str(self._count), "svg": svg}][-HISTORY:]
            if not self._quiet:
                self.version += 1

    def panel(self, controls: Mapping[str, Control], values: Mapping[str, Any], changed: Changed | None) -> None:
        """Put up *controls* starting at *values*, reporting edits to *changed*; no controls take the panel down."""
        with self._lock:
            self.controls, self.values, self._changed = dict(controls), dict(values), changed
            self.error = ""
            self.version += 1

    def sync(self, values: Mapping[str, Any]) -> None:
        """Move the panel's inputs to *values*, set from code."""
        with self._lock:
            self.values.update(values)
            self.version += 1

    def fail(self, message: str | None) -> None:
        """Show *message* under the picture, or clear it."""
        with self._lock:
            self.error = message or ""

    def submit(self, raw: Mapping[str, Any]) -> tuple[int, dict[str, Any]]:
        """Apply values posted by the page's form; answers with the HTTP status and the JSON state."""
        with self._lock:
            for name, sent in raw.items():
                control = self.controls.get(name)
                if control is None:
                    return 400, {"error": f"no control {name!r}"}
                try:
                    self.values[name] = control.from_form(sent)
                except (TypeError, ValueError) as error:
                    return 400, {"error": f"{control.label or name}: {error}"}
            start = time.perf_counter()
            self._quiet = True
            try:
                if self._changed is not None:
                    for name, sent in raw.items():
                        self._changed(name, sent)
            finally:
                self._quiet = False
            return 200, self.state(ms=round((time.perf_counter() - start) * MILLISECONDS))

    def state(self, *, form: bool = False, ms: int = 0) -> dict[str, Any]:
        """What the page shows, as JSON; with *form* the controls as well."""
        with self._lock:
            answer: dict[str, Any] = {"version": self.version, "views": list(self.views), "error": self.error,
                                      "ms": ms, "follow": True, "readouts": readouts(self.controls, self.values)}
            if form:
                answer["form"] = controls_form(self.controls, self.values)
            return answer

    def page(self) -> str:
        """The whole page, with the current state inside it."""
        state = {**self.state(form=True), "debounce": DEBOUNCE_MS, "poll": VERSION_POLL_MS}
        return PAGE_TEMPLATE.format(
            title=TITLE, style=PAGE_STYLE, layout="auto", fit="contain", backdrop="checker", backdrop_style="",
            build_hidden=" hidden", panel_hidden="" if self.controls else " hidden", form=state["form"],
            state=json.dumps(state).replace("</", "<\\/"), script=PAGE_SCRIPT)

    def _fetched(self, version: int) -> None:
        self.fetched = max(self.fetched, version)
        self.seen.set()

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        live = self

        class Handler(BaseHTTPRequestHandler):
            def handle(self) -> None:
                try:
                    super().handle()
                except DISCONNECTS:
                    self.close_connection = True

            def finish(self) -> None:
                try:
                    super().finish()
                except DISCONNECTS:
                    pass

            def _send(self, status: int, kind: str, text: str) -> None:
                data = text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                if self.path == "/version":
                    live.seen.set()
                    self._send(200, "text/plain", str(live.version))
                elif self.path == "/state":
                    answer = live.state(form=True)
                    live._fetched(answer["version"])
                    self._send(200, "application/json", json.dumps(answer))
                else:
                    with live._lock:
                        version, page = live.version, live.page()
                    live._fetched(version)
                    self._send(200, "text/html; charset=utf-8", page)

            def do_POST(self) -> None:
                if self.path != "/values":
                    self._send(404, "text/plain", "not found")
                    return
                try:
                    raw = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                except ValueError as error:
                    self._send(400, "application/json", json.dumps({"error": f"not JSON: {error}"}))
                    return
                if not isinstance(raw, dict):
                    self._send(400, "application/json", json.dumps({"error": "expected a JSON object"}))
                    return
                status, answer = live.submit(raw)
                self._send(status, "application/json", json.dumps(answer))

            def log_message(self, format: str, *args: object) -> None:
                pass

        return Handler

