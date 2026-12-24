"""
Exporting, saving and loading documents through the registered formats.
"""

from __future__ import annotations

import os
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ...errors import UnknownNameError
from .._format import FORMATS, Format

if TYPE_CHECKING:
    from ...document import Document

__all__ = ["export", "load", "save"]


def export(document: Document | Sequence[Document], format: str, *, seconds: float | None = None,
           **options: Any) -> bytes | str:
    """Convert *document* to *format* (a name or extension); returns ``bytes`` or ``str``.

    Parameters
    ----------
    document : Document or sequence of Document
        The document to convert, or several documents for a multi-page format
        (``"pdf"``: one page each; ``"pptx"``: one slide each).
    format : str
        A registered format name or an extension such as ``".pdf"``.
    seconds : float, optional
        Export the SMIL animation frame at this many seconds (see
        :meth:`Document.snapshot`) instead of the document as written. Defaults to
        None, which keeps animations (formats without animation draw the
        document as written and report the animations dropped).
    **options
        Passed to the exporter function (see each format in ``svg.formats``).

    Returns
    -------
    bytes or str
        The file contents; text formats return ``str``.

    Raises
    ------
    ValueError
        If no format writes *format*, the sequence is empty, or several
        documents are given to a single-page format.

    See Also
    --------
    save : Write the result to a file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(4, 4)
    >>> doc.export("png")[:4] == bytes.fromhex("89504e47")
    True
    >>> deck = svg.Document.export_all([doc, svg.Document(8, 2)], "pdf")
    >>> len(svg.formats.reader("pdf").read(deck, page=None))
    2
    """
    exporter = FORMATS.writer(format)
    return exporter.write(_frames(exporter, document, seconds), **{**exporter.options_for(format), **options})


def _frames(exporter: Format, document: Document | Sequence[Document], seconds: float | None) -> Any:
    """The document (or list of documents) to hand to *exporter*, at *seconds* when given."""
    if isinstance(document, Sequence):
        if not document:
            raise ValueError("no documents to export")
        if not exporter.multipage:
            several = ", ".join(sorted(name for name in FORMATS.writers() if FORMATS.get(name).multipage))
            raise ValueError(f"the {exporter.name} format holds one document; save or export each on its own, "
                             f"or several to one file of a multi-page format: {several}")
        return [page.snapshot(seconds) if seconds is not None else page for page in document]
    return document.snapshot(seconds) if seconds is not None else document


def save(document: Document | Sequence[Document], path: str | os.PathLike[str], format: str | None = None, *,
         seconds: float | None = None, **options: Any) -> Path:
    """Write *document* to *path*, choosing the format from *format* or the file extension.

    Parameters
    ----------
    document : Document or sequence of Document
        The document to write, or several for a multi-page format (one PDF
        page or PowerPoint slide each).
    path : str or path-like
        Destination file.
    format : str, optional
        Format name overriding the extension. Defaults to None.
    seconds : float, optional
        Save the SMIL animation frame at this many seconds instead of the
        animated document. Defaults to None.
    **options
        Passed to the format's ``write``.

    Returns
    -------
    pathlib.Path
        The file that was written.

    Raises
    ------
    ValueError
        If no format writes it, or several documents are given to a
        single-page format.

    See Also
    --------
    export : Get the contents without writing a file.
    load : Read a document back.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> import svgwriter as svg
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     target = svg.Document(4, 4).save(Path(folder) / "a.svg")
    ...     target.read_text(encoding="utf-8").startswith("<?xml")
    True
    """
    exporter = FORMATS.writer(format or path)
    implied = exporter.options_for(format or path)
    data = exporter.write(_frames(exporter, document, seconds), **{**implied, **options})
    target = Path(path)
    if isinstance(data, bytes):
        target.write_bytes(data)
    else:
        target.write_text(data, encoding="utf-8", newline="\n")
    return target


def load(path: str | os.PathLike[str], format: str | None = None, **options: Any) -> Document | list[Document]:
    """Read a document from *path* in the format *format* names, else the one its content and extension show.

    Parameters
    ----------
    path : str or path-like
        The file to read.
    format : str, optional
        Format name or extension, used as given. Defaults to None: see Notes.
    **options
        Passed to the format's ``read``.

    Returns
    -------
    Document or list of Document
        The parsed document; relative image links inside it resolve against
        *path*. Multi-page formats return a list, one document per page, when
        their page option is None (``page=None`` for PDF, ``slide=None`` for
        PowerPoint).

    Raises
    ------
    ValueError
        If no format reads it (an :class:`~svgwriter.UnknownNameError`).

    Warns
    -----
    UserWarning
        If the content belongs to another format than the extension says; the content wins.

    See Also
    --------
    save : Write a document.
    Document.open_all : Every page of a file as a list.
    svgwriter.formats.detect : The format of some bytes.

    Notes
    -----
    Without *format*, a file with no or an unknown extension is read in the format its content shows
    (``svg.formats.detect``). A known extension selects its format, unless the content carries another
    format's signature: then that format reads it, with a warning, since a renamed file is more likely
    than content that lies.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> import svgwriter as svg
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     target = svg.Document(4, 4).save(Path(folder) / "a.svg")
    ...     svg.Document.open(target).root.tag
    'svg'
    """
    importer, data = read_file(path, format)
    return _sourced(read_path(importer, path, data, **options), path)


def read_path(importer: Format, path: str | os.PathLike[str], data: bytes, **options: Any) -> Document | list[Document]:
    """The document *importer* reads from the file at *path*, whose contents *data* were read for detection.

    Plumbing for ``Document.open_all``, kept out of ``__all__`` like :func:`read_file`: a format that overrides
    ``open`` reads the file itself, the others read *data*.

    Examples
    --------
    >>> import svgwriter as svg
    >>> read_path(svg.formats.get("svg"), "a.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>").root.tag
    'svg'
    """
    if importer.opens_files:
        return importer.open(Path(path), **options)
    return importer.read(data, **options)


def read_file(path: str | os.PathLike[str], format: str | None = None) -> tuple[Format, bytes]:
    """The contents of *path* and the format that reads them, as :func:`load` chooses it.

    Plumbing for ``Document.open_all``, kept out of ``__all__`` like ``load_formats``.

    Parameters
    ----------
    path : str or path-like
        The file to read.
    format : str, optional
        Format name or extension, used as given. Defaults to None, which follows the content and
        the extension.

    Returns
    -------
    tuple of (Format, bytes)
        The reader and the file contents.

    Raises
    ------
    ValueError
        If no format reads it (an :class:`~svgwriter.UnknownNameError`).

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> import svgwriter as svg
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     target = svg.Document(4, 4).save(Path(folder) / "a.pdf")
    ...     read_file(target.rename(target.with_suffix("")))[0].name
    'pdf'
    """
    data = Path(path).read_bytes()
    if format is not None:
        return FORMATS.reader(format), data
    suffix = Path(path).suffix
    try:
        named = FORMATS.reader(os.fspath(path)) if suffix else None
    except UnknownNameError:
        named = None
    if named is None:
        found = FORMATS.detect(data)
        if found is None and suffix:
            FORMATS.reader(path)
        return found or FORMATS._identify(data), data
    if named.recognizes(data):
        return named, data
    plain = FORMATS.reader(suffix)
    if plain is not named and plain.recognizes(data):
        return plain, data
    found = FORMATS.detect(data)
    if found is None:
        return named, data
    warnings.warn(f"{os.fspath(path)!r} has a {named.name} extension but holds {found.name} data; reading it as "
                  f"{found.name} (pass format= to override)", UserWarning, stacklevel=3)
    return found, data


def _sourced(result: Document | list[Document], path: str | os.PathLike[str]) -> Document | list[Document]:
    """*result* with relative image links resolving against *path*."""
    for document in result if isinstance(result, list) else [result]:
        document.root._source_path = os.fspath(path)
    return result
