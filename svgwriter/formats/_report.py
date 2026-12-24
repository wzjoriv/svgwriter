"""
Reporting what a format's writer could not keep.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager

from .._internal._losses import expecting, lost

__all__ = ["expect_losses", "report_loss"]


@contextmanager
def expect_losses(*names: str) -> Iterator[None]:
    """Leave the losses named by *names* out of the export warnings while the block runs.

    A loss known by design (a PNG has no hover states) then no longer warns, while anything else an
    export drops still does. It is the Python form of a project's ``expected_losses`` format option.

    Parameters
    ----------
    *names : str
        The start of a loss's description, matched by whole words and ignoring case: ``"animations"`` covers
        "animations dropped" and "animations started by an event ...", ``"hover"`` the hover interactions,
        ``"links"`` the links.

    Yields
    ------
    None
        The block runs with the losses expected; nested blocks add theirs.

    Raises
    ------
    TypeError
        If a name is not a string.

    See Also
    --------
    report_loss : How a format's writer reports what it could not keep.

    Examples
    --------
    >>> import warnings
    >>> import svgwriter as svg
    >>> card = svg.Document(60, 40)
    >>> _ = card.rect(0, 0, 60, 40, fill="teal").interact.hover(fill="gold")
    >>> with warnings.catch_warnings(record=True) as caught, svg.formats.expect_losses("hover"):
    ...     warnings.simplefilter("always")
    ...     _ = card.export("png")
    >>> caught
    []
    """
    for name in names:
        if not isinstance(name, str):
            raise TypeError(f"expect_losses takes each name as an argument, e.g. expect_losses('hover', 'links'); "
                            f"got {type(name).__name__}")
    with expecting(names):
        yield


def report_loss(what: str, plural: str | None = None, *, count: int = 1, details: Iterable[str] = ()) -> None:
    """Note, from a format's ``write``, that *count* things did not survive the export.

    Every note of one export joins its single :class:`~svgwriter.errors.ExportLossWarning`, grouped and
    counted, after the losses svgwriter finds itself (animations, hover styles, links), as the built-in
    formats report theirs.

    Parameters
    ----------
    what : str
        The thing and what happened to it, for one (``"ellipse dropped"``).
    plural : str, optional
        The same for several (``"ellipses dropped"``). Defaults to None, which is *what*.
    count : int, optional
        How many. Defaults to 1; 0 notes nothing.
    details : iterable of str, optional
        Short notes listed after the count (``["<ellipse id='eye'>"]``), each once. Defaults to none.

    Examples
    --------
    >>> import warnings
    >>> import svgwriter as svg
    >>> class Dots(svg.formats.Format, name="dots", extensions=(".dots",), binary=False):
    ...     def write(self, document, **options):
    ...         svg.formats.report_loss("shape dropped", "shapes dropped", count=len(document))
    ...         return ""
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 5, 5)
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     _ = doc.export("dots")
    >>> str(caught[0].message)
    'dots: 1 shape dropped'
    >>> _ = svg.registry.format.unregister("dots")
    """
    lost(what, plural, count, details)
