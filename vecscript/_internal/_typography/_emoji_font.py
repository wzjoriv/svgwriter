"""
The open-license emoji font: Noto Color Emoji (COLRv1, SIL Open Font License 1.1), downloaded once into the cache.

The file is about 5 MB, too large to ship in the package, so it is fetched from a pinned address the first time
it is asked for, checked against its SHA-256 and kept in vecscript's cache folder. Text layout never downloads:
it uses the font only once it is on disk, for emoji no installed font draws in color.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .._backend import lazy_backend
from .._backend._registry import on_switch
from ._color_constants import (
    EMOJI_FONT_FILE,
    EMOJI_FONT_FOLDER,
    EMOJI_FONT_LICENSE,
    EMOJI_FONT_SHA256,
    EMOJI_FONT_SIZE,
    EMOJI_FONT_URL,
)
from ._font_match import layout_font

if TYPE_CHECKING:
    import skia as sk
else:
    sk = lazy_backend(globals(), "drawing emoji")

__all__ = ["cached_emoji_font", "download_emoji_font", "emoji_font_file", "emoji_font_path", "fallback_emoji", "forget"]

_CHECKED: set[Path] = set()


def emoji_font_path() -> Path:
    """Where the downloaded emoji font is kept: ``<cache>/fonts/Noto-COLRv1.ttf``.

    Returns
    -------
    pathlib.Path
        The file's place, whether or not it exists.

    Examples
    --------
    >>> from vecscript._internal._typography._emoji_font import emoji_font_path
    >>> emoji_font_path().name
    'Noto-COLRv1.ttf'
    """
    from .._platform import cache_dir

    return cache_dir() / EMOJI_FONT_FOLDER / EMOJI_FONT_FILE


def _verified(path: Path) -> bool:
    """Whether *path* holds the pinned font (its digest is checked once per process)."""
    if path in _CHECKED:
        return True
    if not path.is_file() or path.stat().st_size != EMOJI_FONT_SIZE:
        return False
    if hashlib.sha256(path.read_bytes()).hexdigest() != EMOJI_FONT_SHA256:
        return False
    _CHECKED.add(path)
    return True


def cached_emoji_font() -> Path | None:
    """The downloaded emoji font when it is on disk and intact, else None.

    Returns
    -------
    pathlib.Path or None
        The font file.

    Examples
    --------
    >>> from vecscript._internal._typography._emoji_font import cached_emoji_font
    >>> cached_emoji_font() is None or cached_emoji_font().suffix == ".ttf"
    True
    """
    path = emoji_font_path()
    return path if _verified(path) else None


def _fetch(url: str) -> bytes:
    import urllib.request

    with urllib.request.urlopen(url) as response:  # noqa: S310 - a pinned https address
        return response.read()


def download_emoji_font() -> Path:
    """Download the emoji font into the cache (once), check its SHA-256 and return its path.

    Returns
    -------
    pathlib.Path
        The font file.

    Raises
    ------
    OSError
        If the download fails (offline, say); the message names the address and where to put the file.
    ValueError
        If the downloaded file is not the pinned one.

    Examples
    --------
    >>> from vecscript._internal._typography._emoji_font import download_emoji_font
    >>> # download_emoji_font()  # about 5 MB, once
    """
    found = cached_emoji_font()
    if found is not None:
        return found
    target = emoji_font_path()
    try:
        data = _fetch(EMOJI_FONT_URL)
    except OSError as error:
        raise OSError(f"could not download the emoji font ({EMOJI_FONT_LICENSE}) from {EMOJI_FONT_URL}: {error}. "
                      f"Without a connection, download it elsewhere and save it as {target}") from error
    digest = hashlib.sha256(data).hexdigest()
    if digest != EMOJI_FONT_SHA256:
        raise ValueError(f"the emoji font downloaded from {EMOJI_FONT_URL} has SHA-256 {digest}, "
                         f"expected {EMOJI_FONT_SHA256}; it was not kept")
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=target.parent, suffix=".part")
    with os.fdopen(handle, "wb") as stream:
        stream.write(data)
    os.replace(temporary, target)
    forget()
    return target


def emoji_font_file(*, download: bool = True) -> Path:
    """The emoji font file, downloaded into the cache first when it is not there yet.

    Parameters
    ----------
    download : bool, optional
        Download the font when it is not in the cache yet. Defaults to True.

    Returns
    -------
    pathlib.Path
        The font file.

    Raises
    ------
    FileNotFoundError
        If the font is not downloaded and *download* is False.
    OSError
        If the download fails.

    Examples
    --------
    >>> from vecscript._internal._typography._emoji_font import emoji_font_file
    >>> try:
    ...     found = emoji_font_file(download=False).suffix
    ... except FileNotFoundError:
    ...     found = ".ttf"
    >>> found
    '.ttf'
    """
    path = cached_emoji_font()
    if path is None:
        if not download:
            raise FileNotFoundError(f"the emoji font is not downloaded yet; it goes to {emoji_font_path()}")
        path = download_emoji_font()
    return path


def fallback_emoji(char: str, size: float) -> Any:
    """The downloaded emoji font at *size* when it is on disk and draws *char*, else None (never downloads).

    Parameters
    ----------
    char : str
        The character (its first code point is looked up).
    size : float
        The font size.

    Returns
    -------
    skia.Font or None
        The font.

    Examples
    --------
    >>> from vecscript._internal._typography._emoji_font import fallback_emoji
    >>> fallback_emoji("a", 16) is None or fallback_emoji("a", 16).getSize() == 16
    True
    """
    typeface = _cached_typeface()
    if typeface is None or not char or not sk.Font(typeface).unicharToGlyph(ord(char[0])):
        return None
    return layout_font(typeface, size)


@lru_cache(maxsize=1)
def _cached_typeface() -> Any:
    path = cached_emoji_font()
    return None if path is None else sk.Typeface.MakeFromData(sk.Data.MakeWithCopy(path.read_bytes()))


on_switch(_cached_typeface.cache_clear)


def forget() -> None:
    """Forget the font read from the cache (after it is downloaded or removed), so text looks again.

    Examples
    --------
    >>> from vecscript._internal._typography._emoji_font import forget
    >>> forget()
    """
    from ._fonts import font_for

    _cached_typeface.cache_clear()
    _CHECKED.clear()
    font_for.cache_clear()  # type: ignore[attr-defined]
