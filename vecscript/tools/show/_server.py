"""
The live tab's server: the preview page, fed pictures by ``show()`` and controls by ``explore``.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .._live import (
    DISCONNECTS,
    VERSION_POLL_MS,
    ExclusiveServer,
    controls_form,
    readouts,
    render_page,
)
from ..widgets import Control
from ._constants import DEBOUNCE_MS, HISTORY, LIVE_PANELS, MILLISECONDS, TITLE

__all__ = ["Panel", "ShowServer"]

Changed = Callable[[str, Any], None]


class Panel:
    """The controls of one picture: what they are, where they stand, who hears of edits, and any error to show."""

    def __init__(self, controls: Mapping[str, Control], values: Mapping[str, Any], changed: Changed | None) -> None:
        self.controls = dict(controls)
        self.values = dict(values)
        self.changed = changed
        self.error = ""


class ShowServer:
    """Serve the live page at ``http://127.0.0.1:<port>`` with the pictures pushed to it, newest selected.

    The page asks for ``/version`` a few times a second and fetches ``/state`` when it changes, so a tab
    left open by an earlier run picks up a new process on the same port. Each :meth:`push` adds a picture to
    the history strip. A picture may bring a :class:`Panel` of controls of its own: the page shows the panel
    of the picture selected, and an edit redraws that picture only. Only the newest
    :data:`LIVE_PANELS <vecscript.tools.show._constants.LIVE_PANELS>` panels stay live; older pictures remain as they were drawn.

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
        self.panels: dict[str, Panel] = {}
        self.fetched = -1
        self.seen = threading.Event()
        self._count = 0
        self._quiet = False
        self._lock = threading.RLock()
        self.server = ExclusiveServer(("127.0.0.1", port), self._handler())
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        """Where the page is served."""
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}/"

    def start(self) -> None:
        """Serve from a daemon thread, which ends with the program."""
        self._thread = threading.Thread(target=self.server.serve_forever, name="vecscript-show", daemon=True)
        self._thread.start()

    def close(self) -> None:
        """Stop serving."""
        if self._thread is not None:
            self.server.shutdown()
        self.server.server_close()

    def push(self, svg: str, *, key: str | None = None, panel: Panel | None = None) -> str:
        """Show *svg* as a new picture, or in place of the picture *key*; the key of the picture is returned.

        A *key* no longer in the history changes nothing. A new picture takes *panel* for its controls.
        """
        with self._lock:
            index = next((i for i, view in enumerate(self.views) if view["name"] == key), None)
            if key is not None and index is None:
                return key
            if index is not None:
                self.views[index] = {**self.views[index], "svg": svg}
            else:
                self._count += 1
                key = str(self._count)
                self.views = [*self.views, {"name": key, "svg": svg}][-HISTORY:]
                if panel is not None:
                    self.panels[key] = panel
                self._trim()
            if not self._quiet:
                self.version += 1
            assert key is not None
            return key

    def _trim(self) -> None:
        """Forget the panels of pictures that left the history, and the callbacks of those beyond the live few."""
        names = [view["name"] for view in self.views]
        for name in list(self.panels):
            if name not in names:
                del self.panels[name]
        paneled = [name for name in names if name in self.panels]
        for name in paneled[:-LIVE_PANELS]:
            del self.panels[name]

    def sync(self, key: str, values: Mapping[str, Any]) -> None:
        """Move the inputs of picture *key* to *values*, set from code."""
        with self._lock:
            panel = self.panels.get(key)
            if panel is not None:
                panel.values.update(values)
                self.version += 1

    def fail(self, key: str, message: str | None) -> None:
        """Show *message* under picture *key*, or clear it."""
        with self._lock:
            panel = self.panels.get(key)
            if panel is not None:
                panel.error = message or ""

    def submit(self, raw: Mapping[str, Any], view: str | None = None) -> tuple[int, dict[str, Any]]:
        """Apply values posted by the form of picture *view* (the newest with controls by default).

        Answers with the HTTP status and the JSON state of that picture alone.
        """
        with self._lock:
            key = view if view is not None else next(reversed(self.panels), None)
            panel = self.panels.get(key) if key is not None else None
            if panel is None:
                return 400, {"error": f"no controls for {key!r}"}
            for name, sent in raw.items():
                control = panel.controls.get(name)
                if control is None:
                    return 400, {"error": f"no control {name!r}"}
                try:
                    panel.values[name] = control.from_form(sent)
                except (TypeError, ValueError) as error:
                    return 400, {"error": f"{control.label or name}: {error}"}
            start = time.perf_counter()
            self._quiet = True
            try:
                if panel.changed is not None:
                    for name, sent in raw.items():
                        panel.changed(name, sent)
            finally:
                self._quiet = False
            return 200, self.state(ms=round((time.perf_counter() - start) * MILLISECONDS), only=key)

    def state(self, *, form: bool = False, ms: int = 0, only: str | None = None) -> dict[str, Any]:
        """What the page shows, as JSON; with *form* the controls of each picture as well.

        With *only*, just the picture of that key is listed (the answer to an edit).
        """
        with self._lock:
            views = []
            for view in self.views:
                if only is not None and view["name"] != only:
                    continue
                panel = self.panels.get(view["name"])
                shown = {**view, "error": panel.error if panel else "",
                         "readouts": readouts(panel.controls, panel.values) if panel else {}}
                if form:
                    shown["form"] = (controls_form(panel.controls, panel.values, f"v{view['name']}-")
                                     if panel else "")
                views.append(shown)
            return {"version": self.version, "views": views, "partial": only is not None, "error": "", "ms": ms,
                    "follow": True}

    def page(self) -> str:
        """The whole page, with the current state inside it."""
        state = {**self.state(form=True), "debounce": DEBOUNCE_MS, "poll": VERSION_POLL_MS}
        return render_page(
            title=TITLE, layout="auto", fit="contain", backdrop="checker", backdrop_style="",
            build_hidden=" hidden", panel_hidden=" hidden", state=json.dumps(state).replace("</", "<\\/"))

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
                url = urlsplit(self.path)
                query = parse_qs(url.query)
                if url.path != "/values":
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
                status, answer = live.submit(raw, query.get("view", [None])[0])
                self._send(status, "application/json", json.dumps(answer))

            def log_message(self, format: str, *args: object) -> None:
                pass

        return Handler

