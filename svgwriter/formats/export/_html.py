"""
HTML pages holding the drawing as inline SVG, with optional event handlers that live in the page only.
"""

from __future__ import annotations

import html
import json
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from ..._internal._pictured import scrub_script
from .._constants import HTML_RE, PRIORITY_MARKUP
from .._format import Format
from .._sniff import text_head
from ._constants import PAGE, SCRIPT, SVG_RE, SVG_READ_OPTIONS
from ._model3d import check_view3d, marked_models

if TYPE_CHECKING:
    from ...document import Document
    from ...types import View3DExport

__all__ = ["html_page", "read_html"]


def html_page(document: Document, *, title: str | None = None, background: str = "white", css: str = "",
              handlers: Mapping[str, Mapping[str, str]] | None = None, view3d: View3DExport = "picture") -> str:
    """A standalone HTML page showing the drawing as inline SVG.

    The SVG itself stays static: event handlers are attached by a small
    script in the page, by element id, so the same drawing still exports
    cleanly to every other format. A drawing with a scrub
    (:func:`svgwriter.library.interactions.scrub`) also gets the script that
    lets its knob be dragged. Each :class:`~svgwriter.Model3D` is a model the reader turns by dragging and
    zooms with the wheel, drawn with WebGL by a script in the page (no download); where the browser has no
    WebGL the drawing shows instead.

    Parameters
    ----------
    document : Document
        The drawing.
    title : str, optional
        Page title. Defaults to None, which uses the document's ``<title>`` or "svgwriter".
    background : str, optional
        CSS page background. Defaults to "white".
    css : str, optional
        Extra CSS for the page (it can style SVG elements by id or class). Defaults to "".
    handlers : mapping, optional
        ``{element_id: {event: javascript}}``; the code runs with ``event``
        and ``this`` bound to the element, for example
        ``{"logo": {"click": "this.style.opacity = 0.5"}}``. Defaults to None.
    view3d : {"picture", "model"}, optional
        How each :class:`~svgwriter.scene3d.View3D` that is not a Model3D shows: as its drawing, or as a model
        to turn, as a Model3D does. Defaults to ``"picture"``.

    Returns
    -------
    str
        The HTML text.

    Raises
    ------
    ValueError
        If a handler names an id that is not in the document, or `view3d` is not a known way.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(0, 0, 40, 20, id="box", fill="teal")
    >>> page = doc.export("html", handlers={"box": {"click": "this.style.fill = 'red'"}})
    >>> page.startswith("<!doctype html>"), "addEventListener" in page
    (True, True)
    """
    check_view3d(view3d)
    events = {key: dict(value) for key, value in (handlers or {}).items()}
    missing = [key for key in events if document.root.get_element_by_id(key) is None]
    if missing:
        raise ValueError(f"handlers name ids not in the document: {', '.join(missing)}")
    heading = title
    if heading is None:
        found = document.root.find("title")
        heading = found.text_content if found is not None and found.text_content else "svgwriter"
    script = SCRIPT.format(handlers=json.dumps(events).replace("</", "<\\/")) if events else ""
    with marked_models(document, view3d) as viewer:
        markup = document.to_string(xml_declaration=False)
    return PAGE.format(title=html.escape(heading), background=background, css=css, svg=markup,
                       script=script + scrub_script(markup) + viewer)


def read_html(data: bytes, **options: Any) -> Document:
    """The first inline ``<svg>`` of an HTML page as a document.

    Parameters
    ----------
    data : bytes
        The page (UTF-8).
    **options
        Passed to :meth:`~svgwriter.Document.from_string` (``strictness``, ``plain``, ``theme``), as for SVG.

    Returns
    -------
    Document
        The drawing; page scripts and styles are not kept.

    Raises
    ------
    ValueError
        If the page has no inline ``<svg>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.circle(5, 5, 4)
    >>> [e.tag for e in read_html(doc.export("html").encode())]
    ['circle']
    """
    from ...document import Document

    markup = _inline_svg(data.decode("utf-8", "replace"))
    if markup is None:
        raise ValueError("the page has no inline <svg>")
    if "xmlns=" not in markup.split(">", 1)[0]:
        markup = markup.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return Document.from_string(markup, "svg", **options)


def _inline_svg(page: str) -> str | None:
    """The first outermost ``<svg>`` element of *page*, nested ``<svg>`` elements included, or None."""
    depth, start = 0, None
    for tag in SVG_RE.finditer(page):
        closing, empty = tag.group(1), tag.group(2)
        if start is None:
            if closing:
                continue
            start = tag.start()
        if empty:
            if depth == 0:
                return page[start:tag.end()]
            continue
        depth += -1 if closing else 1
        if depth == 0:
            return page[start:tag.end()]
    return None


class HtmlFormat(Format, name="html", mime="text/html", mimes=("application/xhtml+xml",), extensions=(".html", ".htm"),
                 binary=False, interactive=True, animated=True, links=True, priority=PRIORITY_MARKUP,
                 read_options=SVG_READ_OPTIONS):
    def write(self, document: Document, *, title: str | None = None, background: str = "white", css: str = "",
              handlers: Mapping[str, Mapping[str, str]] | None = None, view3d: View3DExport = "picture") -> str:
        """A standalone HTML page showing the drawing as inline SVG."""
        return html_page(document, title=title, background=background, css=css, handlers=handlers, view3d=view3d)

    def read(self, data: bytes, **options: Any) -> Document:
        """The first inline ``<svg>`` of an HTML page as a document."""
        return read_html(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """A ``<!doctype html>`` or ``<html>`` start."""
        text = text_head(data)
        return text is not None and HTML_RE.match(text) is not None
