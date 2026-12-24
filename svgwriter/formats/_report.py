"""
Reporting what a format's writer could not keep.
"""

from __future__ import annotations

from collections.abc import Iterable

from .._internal._losses import lost

__all__ = ["report_loss"]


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
