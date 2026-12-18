"""
The video cache: rendered videos kept by content hash, oldest dropped past a size and count cap.
"""

from __future__ import annotations

import contextlib
import os
import uuid
from collections.abc import Callable
from pathlib import Path

from ..._internal._platform import cache_dir
from ._constants import CACHE_ENTRIES, CACHE_ENV, CACHE_FOLDER, CACHE_LIMIT, CACHE_PARTIAL

__all__ = ["cache_folder", "cached", "clear_cache"]


def cache_folder() -> Path:
    """The folder holding cached videos (not created).

    Returns
    -------
    pathlib.Path
        ``SVGWRITER_VIDEO_CACHE`` when set, else a ``video`` folder in svgwriter's cache.

    Examples
    --------
    >>> from unittest import mock
    >>> from svgwriter.motion.video._cache import cache_folder
    >>> with mock.patch.dict("os.environ", {"SVGWRITER_VIDEO_CACHE": "renders"}):
    ...     cache_folder().name
    'renders'
    """
    override = os.environ.get(CACHE_ENV)
    return Path(override) if override else cache_dir() / CACHE_FOLDER


def _entries(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return [path for path in folder.iterdir() if path.is_file() and CACHE_PARTIAL not in path.name]


def _trim(folder: Path, keep: Path) -> None:
    entries = sorted(_entries(folder), key=lambda path: path.stat().st_mtime, reverse=True)
    total = 0
    for index, path in enumerate(entries):
        total += path.stat().st_size
        if path != keep and (index >= CACHE_ENTRIES or total > CACHE_LIMIT):
            with contextlib.suppress(OSError):
                path.unlink()


def cached(key: str, suffix: str, make: Callable[[Path], Path]) -> Path:
    """The cached file for *key*, made by ``make(path)`` first when missing.

    Parameters
    ----------
    key : str
        A content hash.
    suffix : str
        The file extension, such as ``".mp4"``.
    make : callable
        Writes the file at the path it is given and returns where it wrote.

    Returns
    -------
    pathlib.Path
        The cached file.

    Examples
    --------
    >>> import tempfile
    >>> from unittest import mock
    >>> from svgwriter.motion.video._cache import cached
    >>> with tempfile.TemporaryDirectory() as folder, mock.patch.dict("os.environ", {"SVGWRITER_VIDEO_CACHE": folder}):
    ...     first = cached("abc", ".txt", lambda path: path.write_text("hi") and path)
    ...     again = cached("abc", ".txt", lambda path: 1 / 0)
    ...     first == again
    True
    """
    folder = cache_folder()
    target = folder / f"{key}{suffix}"
    if target.is_file():
        with contextlib.suppress(OSError):
            os.utime(target)
        return target
    folder.mkdir(parents=True, exist_ok=True)
    partial = folder / f"{key}{CACHE_PARTIAL}{uuid.uuid4().hex}{suffix}"
    try:
        os.replace(make(partial), target)
    finally:
        with contextlib.suppress(OSError):
            partial.unlink()
    _trim(folder, target)
    return target


def clear_cache() -> int:
    """Delete every cached video.

    Videos made by ``to_video()`` are kept by content, so making the same one again is instant; the
    cache holds at most 64 videos and 1 GB, dropping the least recently used first.

    Returns
    -------
    int
        How many files were deleted.

    See Also
    --------
    svgwriter.Document.to_video : Fills the cache.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> from unittest import mock
    >>> import svgwriter as svg
    >>> with tempfile.TemporaryDirectory() as folder, mock.patch.dict("os.environ", {"SVGWRITER_VIDEO_CACHE": folder}):
    ...     _ = (Path(folder) / "old.mp4").write_bytes(b"")
    ...     svg.video.clear_cache()
    1
    """
    removed = 0
    folder = cache_folder()
    if folder.is_dir():
        for path in folder.iterdir():
            if path.is_file():
                with contextlib.suppress(OSError):
                    path.unlink()
                    removed += 1
    return removed
