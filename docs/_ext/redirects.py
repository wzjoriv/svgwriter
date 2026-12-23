"""
Old page addresses keep working after a page is renamed, merged or split.

``redirects`` in ``conf.py`` maps an old page name to the pages its content went to, first the main one:
``{"guides/colors-and-images": ["guides/colors", "guides/images"]}``. The build writes a small page at the old
address that sends the reader on, keeping the ``#anchor``: to the listed page that has that anchor, else to the
first one. A target may end in ``#anchor``: the section a reader with no anchor lands on.

``moved_anchors`` does the same for a page that still exists but gave sections away:
``{"guides/documents": ["guides/show", "guides/python-objects"]}``. A link to one of the moved sections, such as
``documents.html#seeing-objects-in-notebooks``, opens the page that holds it now.
"""

from __future__ import annotations

import html
import json
import posixpath
from pathlib import Path
from typing import Any

from docutils import nodes


def _ids(app: Any, docname: str) -> list[str]:
    """Every id on page *docname*, from its doctree."""
    doctree = app.env.get_doctree(docname)
    return [node_id for node in doctree.findall(nodes.Element) for node_id in node.get("ids", [])]


def _anchor_map(app: Any, source: str, targets: list[str]) -> dict[str, str]:
    """``{anchor: relative URL of the page that has it}``, as seen from page *source*."""
    found: dict[str, str] = {}
    for target in (entry.partition("#")[0] for entry in targets):
        uri = app.builder.get_target_uri(target)
        relative = posixpath.relpath(uri, posixpath.dirname(app.builder.get_target_uri(source)) or ".")
        for anchor in _ids(app, target):
            found.setdefault(anchor, relative)
    return found


def _script(anchors: dict[str, str], fallback: str | None) -> str:
    """JavaScript that opens the page holding ``location.hash``; *fallback* when no page has it (None: stay)."""
    default = json.dumps(fallback) if fallback else '""'
    return (
        f"(function(){{var m={json.dumps(anchors, sort_keys=True)},"
        "h=location.hash,t=m[decodeURIComponent(h.slice(1))];"
        f"if(t)location.replace(t+h);else if({default})location.replace({default});}})();"
    )


def _check(app: Any, env: Any) -> None:
    for old, targets in {**app.config.redirects, **app.config.moved_anchors}.items():
        for target in (entry.partition("#")[0] for entry in targets):
            if target not in env.all_docs:
                raise ValueError(f"redirect for {old!r} names {target!r}, which is not a page")
    for old in app.config.redirects:
        if old in env.all_docs:
            raise ValueError(f"{old!r} is a page again; remove it from redirects in conf.py")


def _page_context(app: Any, pagename: str, templatename: str, context: dict[str, Any], doctree: Any) -> None:
    targets = app.config.moved_anchors.get(pagename)
    if not targets or app.builder.format != "html":
        return
    own = set(_ids(app, pagename))
    anchors = {anchor: url for anchor, url in _anchor_map(app, pagename, targets).items() if anchor not in own}
    context["metatags"] = context.get("metatags", "") + f"\n<script>{_script(anchors, None)}</script>"


def _write(app: Any, exception: Exception | None) -> None:
    if exception is not None or app.builder.format != "html" or not app.config.redirects:
        return
    for old, targets in app.config.redirects.items():
        anchors = _anchor_map(app, old, targets)
        uri = app.builder.get_target_uri(old)
        main, _, section = targets[0].partition("#")
        first = posixpath.relpath(app.builder.get_target_uri(main), posixpath.dirname(uri) or ".")
        first += f"#{section}" if section else ""
        page = (
            "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">\n"
            f"<title>Moved</title>\n<link rel=\"canonical\" href=\"{html.escape(first)}\">\n"
            f"<meta http-equiv=\"refresh\" content=\"1; url={html.escape(first)}\">\n"
            f"<script>{_script(anchors, first)}</script>\n"
            f"</head><body><p>This page moved to <a href=\"{html.escape(first)}\">{html.escape(first)}</a>.</p>"
            "</body></html>\n"
        )
        path = Path(app.outdir) / uri
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page, encoding="utf-8")


def setup(app: Any) -> dict[str, Any]:
    app.add_config_value("redirects", {}, "html")
    app.add_config_value("moved_anchors", {}, "html")
    app.connect("env-check-consistency", _check)
    app.connect("html-page-context", _page_context)
    app.connect("build-finished", _write)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
