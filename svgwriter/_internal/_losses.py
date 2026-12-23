"""
What an export could not keep, gathered while one format writes and reported once as an ``ExportLossWarning``.
"""

from __future__ import annotations

import contextlib
import functools
import os
import sys
import warnings
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from ._constants import ANIMATION_TAGS, HOVER_STYLE, SCRUB_STOP
from ._errors import ExportLossWarning

__all__ = ["count_animations", "outside_stacklevel", "count_hovers", "count_links", "expecting", "lost", "reported", "reporting",
           "unexpressed_events"]

_PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _Losses:
    """The losses of one export by phrase, in the order first met: count, plural phrase, details."""

    def __init__(self, label: str) -> None:
        self.label = label
        self.entries: dict[str, list[Any]] = {}

    def add(self, singular: str, plural: str, count: int, details: Iterable[str]) -> None:
        entry = self.entries.setdefault(singular, [0, plural, {}])
        entry[0] += count
        entry[2].update(dict.fromkeys(details))

    def message(self) -> str:
        parts = []
        for singular, (count, plural, details) in self.entries.items():
            listed = f": {', '.join(details)}" if details else ""
            parts.append(f"{count} {singular if count == 1 else plural}{listed}")
        return f"{self.label}: {'; '.join(parts)}"


_ACTIVE: ContextVar[_Losses | None] = ContextVar("svgwriter_export_losses", default=None)
_EXPECTED: ContextVar[tuple[tuple[str, ...], ...]] = ContextVar("svgwriter_expected_losses", default=())


@contextmanager
def expecting(names: Iterable[str]) -> Generator[None, None, None]:
    """Leave out of the warnings, while the block runs, the losses whose description starts with one of *names*.

    Matching is by whole words, ignoring case: ``"animations"`` covers "animations dropped (...)" and
    "animations started by an event ...", ``"hover"`` the hover interactions, ``"links"`` the links.
    """
    token = _EXPECTED.set((*_EXPECTED.get(), *(tuple(name.lower().split()) for name in names)))
    try:
        yield
    finally:
        _EXPECTED.reset(token)


def _is_expected(*phrases: str) -> bool:
    expected = _EXPECTED.get()
    if not expected:
        return False
    words = [tuple(phrase.lower().split()) for phrase in phrases]
    return any(phrase[:len(name)] == name for name in expected for phrase in words)


def lost(singular: str, plural: str | None = None, count: int = 1, details: Iterable[str] = ()) -> None:
    """Note that *count* things (*singular* / *plural* describe them and what happened) did not survive.

    Inside :func:`reporting` it joins the export's single warning; elsewhere it warns on its own.
    """
    if count <= 0 or _is_expected(singular, plural or singular):
        return
    losses = _ACTIVE.get()
    if losses is None:
        alone = _Losses("export")
        alone.add(singular, plural or singular, count, details)
        _warn(alone)
        return
    losses.add(singular, plural or singular, count, details)


@contextmanager
def reporting(label: str) -> Generator[None, None, None]:
    """Gather :func:`lost` notes until the block ends, then warn once; nested blocks join the outermost."""
    if _ACTIVE.get() is not None:
        yield
        return
    losses = _Losses(label)
    token = _ACTIVE.set(losses)
    try:
        yield
    finally:
        _ACTIVE.reset(token)
    if losses.entries:
        _warn(losses)


def reported(write: Callable[..., Any], label: str, interactive: bool, animated: bool = False,
             links: bool = False) -> Callable[..., Any]:
    """Wrap a format's ``write`` so it reports its losses once.

    Hover interactions count as lost when not *interactive*, SMIL animations when not *animated* (an
    ``animate=`` option, as raster formats take, decides when given) and hyperlinks when the format keeps
    no *links*. Formats that are *interactive* also report animations started by an event SVG can't
    express (they stay at rest).

    *write* is a plain function, a method or a ``staticmethod``; the document is its last positional argument.
    A write nested in another (a picture of the drawing inside an Excel workbook) adds only the losses it
    notes itself: the outermost write counts the document's hovers, animations and links once.
    """
    if isinstance(write, staticmethod):
        return staticmethod(reported(write.__func__, label, interactive, animated, links))

    @functools.wraps(write)
    def wrapper(*args: Any, **options: Any) -> Any:
        document = args[-1]
        nested = _ACTIVE.get() is not None
        with reporting(label):
            result = write(*args, **options)
            if nested:
                return result
            if not interactive:
                hovers = count_hovers(document)
                lost("hover interaction dropped (resting state)", "hover interactions dropped (resting state)",
                     hovers)
            else:
                events = unexpressed_events(document)
                lost("animation started by an event SVG can't express (resting state)",
                     "animations started by an event SVG can't express (resting state)", len(events),
                     sorted(set(events)))
            if not (animated if options.get("animate") is None else options["animate"]):
                lost("animation dropped (the drawing as written; seconds= picks a frame)",
                     "animations dropped (the drawing as written; seconds= picks a frame)", count_animations(document))
            if not links:
                lost("link dropped", "links dropped", count_links(document))
        return result

    return wrapper


def count_hovers(document: Any) -> int:
    """How many elements of *document* (or a list of documents) have a hover style."""
    documents = document if isinstance(document, (list, tuple)) else [document]
    root = (getattr(page, "root", None) for page in documents)
    return sum(1 for top in root if top is not None for element in top.iter() if element.__dict__.get(HOVER_STYLE))


def _elements(document: Any) -> Generator[Any, None, None]:
    """Every element of *document* (or of each page of a list of documents)."""
    documents = document if isinstance(document, (list, tuple)) else [document]
    for page in documents:
        top = getattr(page, "root", None)
        if top is not None:
            yield from top.iter()


def count_animations(document: Any) -> int:
    """How many SMIL animation elements *document* (or a list of documents) holds, not counting the stops of scrubs."""
    return sum(1 for element in _elements(document)
               if getattr(element, "tag", None) in ANIMATION_TAGS and SCRUB_STOP not in element.attributes)


def count_links(document: Any) -> int:
    """How many ``<a>`` elements with a target *document* (or a list of documents) holds."""
    return sum(1 for element in _elements(document)
               if getattr(element, "tag", None) == "a" and (element.get("href") or element.get("xlink:href")))
def unexpressed_events(document: Any) -> list[str]:
    """The event name of every animation in *document* (or a list of documents) started by an event that has no
    SVG token (``svg.registry.event(name)`` without ``svg_event=``)."""
    from ..model.elements import EventStart

    documents = document if isinstance(document, (list, tuple)) else [document]
    names = []
    for page in documents:
        top = getattr(page, "root", None)
        for element in top.iter() if top is not None else ():
            begin = element.attributes.get("begin")
            if isinstance(begin, EventStart) and begin.svg_event is None:
                names.append(begin.event)
    return names


def _warn(losses: _Losses) -> None:
    warnings.warn(losses.message(), ExportLossWarning, stacklevel=outside_stacklevel())


def outside_stacklevel() -> int:
    """The ``stacklevel`` of the first caller outside svgwriter, so the warning points at the user's line."""
    frame = sys._getframe(2)
    level = 2
    while frame is not None and (frame.f_code.co_filename.startswith(_PACKAGE_DIR)
                                 or frame.f_code.co_filename == contextlib.__file__):
        frame = frame.f_back  # type: ignore[assignment]
        level += 1
    return level
