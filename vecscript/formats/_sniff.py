"""
Content sniffing helpers shared by the :meth:`~vecscript.formats.Format.recognizes` methods.
"""

from __future__ import annotations

import io
import zipfile
import zlib

from .._internal._constants import GZIP_MAGIC
from ._constants import GZIP_WINDOW, SNIFF_SIZE, ZIP_MAGIC

__all__ = ["code_lines", "gunzip_head", "text_head", "zip_names"]


def text_head(data: bytes, size: int = SNIFF_SIZE) -> str | None:
    """The first *size* bytes as text without a byte-order mark, or None when they look binary.

    Parameters
    ----------
    data : bytes
        File contents.
    size : int, optional
        How many bytes to look at. Defaults to ``SNIFF_SIZE``.

    Returns
    -------
    str or None
        The decoded head (UTF-8, else Latin-1), or None if it holds NUL bytes.

    Examples
    --------
    >>> text_head(b"\\xef\\xbb\\xbfhello"), text_head(b"\\x00\\x01")
    ('hello', None)
    """
    head = data[:size]
    if b"\x00" in head:
        return None
    try:
        text = head.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        # A multi-byte character cut by the window still counts as UTF-8.
        text = head[:error.start].decode("utf-8-sig") if error.start > len(head) - 4 else head.decode("latin-1")
    return text


def code_lines(text: str, comments: tuple[str, ...] = ()) -> list[str]:
    """The stripped, non-blank lines of *text* that do not start with a comment marker.

    Parameters
    ----------
    text : str
        Source text.
    comments : tuple of str, optional
        Line-comment prefixes to skip. Defaults to none.

    Returns
    -------
    list of str
        The remaining lines, in order.

    Examples
    --------
    >>> code_lines("// note\\n\\n a -> b ", ("//",))
    ['a -> b']
    """
    lines = (line.strip() for line in text.splitlines())
    return [line for line in lines if line and not line.startswith(comments or ("\x00",))]


def gunzip_head(data: bytes, size: int = SNIFF_SIZE) -> bytes | None:
    """The first decompressed bytes of gzip *data*, or None when it is not gzip or is corrupt.

    Parameters
    ----------
    data : bytes
        File contents.
    size : int, optional
        At most this many decompressed bytes. Defaults to ``SNIFF_SIZE``.

    Returns
    -------
    bytes or None
        The decompressed head.

    Examples
    --------
    >>> import gzip
    >>> gunzip_head(gzip.compress(b"<svg/>")), gunzip_head(b"plain")
    (b'<svg/>', None)
    """
    if data[:2] != GZIP_MAGIC:
        return None
    try:
        return zlib.decompressobj(GZIP_WINDOW).decompress(data, size)
    except zlib.error:
        return None


def zip_names(data: bytes) -> frozenset[str]:
    """The member names of a ZIP archive, empty when *data* is not one.

    Parameters
    ----------
    data : bytes
        File contents.

    Returns
    -------
    frozenset of str
        Member names.

    Examples
    --------
    >>> zip_names(b"not a zip")
    frozenset()
    """
    if data[:4] != ZIP_MAGIC:
        return frozenset()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return frozenset(archive.namelist())
    except (zipfile.BadZipFile, OSError, ValueError):
        return frozenset()
