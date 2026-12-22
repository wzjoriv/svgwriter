"""
The Windows clipboard through ``user32`` and ``kernel32`` (ctypes only).

Every format travels as an ``HGLOBAL`` except ``CF_ENHMETAFILE``, a metafile handle made from and read back as
EMF bytes; three standard ones carry an encoding of their own that this backend
translates so the rest of the package sees plain bytes: ``CF_UNICODETEXT`` (UTF-16 to UTF-8), ``HTML Format``
(the CF_HTML header around a fragment, to and from plain HTML) and ``CF_DIB``/``CF_DIBV5`` (a bitmap without its
file header, to and from PNG).
"""

from __future__ import annotations

import ctypes
import struct
import sys
import time
from ctypes import wintypes
from typing import Any

from ...._internal._errors import ClipboardError
from .._constants import (
    CF_ENHMETAFILE,
    CF_NAMES,
    HANDLE_FORMATS,
    HTML_FORMAT,
    OPEN_ATTEMPTS,
    OPEN_PAUSE,
    SYNTHESIZED,
)
from ._base import Backend

__all__ = ["WindowsBackend", "dib_from_png", "html_fragment", "html_from_fragment", "png_from_dib"]

GMEM_MOVEABLE = 0x0002
BI_BITFIELDS = 3
LCS_SRGB = 0x73524742  # 'sRGB'
V5_SIZE = 124
FILE_HEADER = 14


def _api() -> tuple[Any, Any, Any]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)  # type: ignore[attr-defined]
    signatures = {
        (user32, "OpenClipboard"): ([wintypes.HWND], wintypes.BOOL),
        (user32, "CloseClipboard"): ([], wintypes.BOOL),
        (user32, "EmptyClipboard"): ([], wintypes.BOOL),
        (user32, "EnumClipboardFormats"): ([wintypes.UINT], wintypes.UINT),
        (user32, "GetClipboardData"): ([wintypes.UINT], wintypes.HANDLE),
        (user32, "SetClipboardData"): ([wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE),
        (user32, "RegisterClipboardFormatW"): ([wintypes.LPCWSTR], wintypes.UINT),
        (user32, "GetClipboardFormatNameW"): ([wintypes.UINT, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
        (user32, "GetClipboardSequenceNumber"): ([], wintypes.DWORD),
        (kernel32, "GlobalAlloc"): ([wintypes.UINT, ctypes.c_size_t], wintypes.HGLOBAL),
        (kernel32, "GlobalLock"): ([wintypes.HGLOBAL], wintypes.LPVOID),
        (kernel32, "GlobalUnlock"): ([wintypes.HGLOBAL], wintypes.BOOL),
        (kernel32, "GlobalSize"): ([wintypes.HGLOBAL], ctypes.c_size_t),
        (kernel32, "GlobalFree"): ([wintypes.HGLOBAL], wintypes.HGLOBAL),
        (gdi32, "SetEnhMetaFileBits"): ([wintypes.UINT, ctypes.c_char_p], wintypes.HANDLE),
        (gdi32, "GetEnhMetaFileBits"): ([wintypes.HANDLE, wintypes.UINT, ctypes.c_char_p], wintypes.UINT),
        (gdi32, "DeleteEnhMetaFile"): ([wintypes.HANDLE], wintypes.BOOL),
    }
    for (library, name), (arguments, result) in signatures.items():
        function = getattr(library, name)
        function.argtypes = arguments
        function.restype = result
    return user32, kernel32, gdi32


class _Open:
    """The clipboard held open for one block: a few short retries while another program holds it."""

    def __init__(self, user32: Any) -> None:
        self.user32 = user32

    def __enter__(self) -> None:
        for _ in range(OPEN_ATTEMPTS):
            if self.user32.OpenClipboard(None):
                return
            time.sleep(OPEN_PAUSE)
        raise ClipboardError("another program is holding the clipboard open; try again")

    def __exit__(self, *exc: object) -> None:
        self.user32.CloseClipboard()


class WindowsBackend(Backend):
    """The Windows clipboard; format names are registered names or ``CF_*`` constants."""

    platform = "windows"
    user32: Any
    kernel32: Any
    gdi32: Any

    def __init__(self) -> None:
        if sys.platform != "win32":  # pragma: no cover - only built on Windows
            raise ClipboardError("the Windows clipboard backend runs on Windows only")
        self.user32, self.kernel32, self.gdi32 = _api()

    def sequence(self) -> int:
        return int(self.user32.GetClipboardSequenceNumber())

    def _name(self, number: int) -> str:
        if number in CF_NAMES:
            return CF_NAMES[number]
        buffer = ctypes.create_unicode_buffer(256)
        length = self.user32.GetClipboardFormatNameW(number, buffer, len(buffer))
        return buffer.value[:length] if length else f"CF_{number}"

    def _number(self, name: str) -> int:
        for number, known in CF_NAMES.items():
            if known == name:
                return number
        if name.startswith("CF_") and name[3:].isdigit():
            return int(name[3:])
        number = self.user32.RegisterClipboardFormatW(name)
        if not number:
            raise ClipboardError(f"Windows refused to register the clipboard format {name!r}")
        return int(number)

    def names(self) -> list[str]:
        found: list[str] = []
        with _Open(self.user32):
            number = self.user32.EnumClipboardFormats(0)
            while number:
                name = self._name(number)
                if name not in SYNTHESIZED:
                    found.append(name)
                number = self.user32.EnumClipboardFormats(number)
        return found

    def read(self, name: str) -> bytes | None:
        number = self._number(name)
        if number == CF_ENHMETAFILE:
            return self._read_metafile()
        if number in HANDLE_FORMATS:
            return None
        with _Open(self.user32):
            handle = self.user32.GetClipboardData(number)
            if not handle:
                return None
            size = self.kernel32.GlobalSize(handle)
            pointer = self.kernel32.GlobalLock(handle)
            if not pointer:
                return None
            try:
                data = ctypes.string_at(pointer, size)
            finally:
                self.kernel32.GlobalUnlock(handle)
        return _decode(name, data)

    def _read_metafile(self) -> bytes | None:
        """The EMF bytes behind the clipboard's metafile handle."""
        with _Open(self.user32):
            handle = self.user32.GetClipboardData(CF_ENHMETAFILE)
            size = self.gdi32.GetEnhMetaFileBits(handle, 0, None) if handle else 0
            if not size:
                return None
            buffer = ctypes.create_string_buffer(size)
            self.gdi32.GetEnhMetaFileBits(handle, size, buffer)
        return buffer.raw

    def _set_metafile(self, data: bytes) -> None:
        handle = self.gdi32.SetEnhMetaFileBits(len(data), data)
        if not handle:
            raise ClipboardError("Windows rejected the metafile")
        if not self.user32.SetClipboardData(CF_ENHMETAFILE, handle):
            self.gdi32.DeleteEnhMetaFile(handle)
            raise ClipboardError("Windows refused the clipboard format 'CF_ENHMETAFILE'")

    def write(self, items: list[tuple[str, bytes]]) -> list[str]:
        encoded = [(self._number(name), name, _encode(name, data)) for name, data in items]
        written: list[str] = []
        with _Open(self.user32):
            if not self.user32.EmptyClipboard():
                raise ClipboardError("Windows refused to empty the clipboard")
            for number, name, data in encoded:
                if number == CF_ENHMETAFILE:
                    self._set_metafile(data)
                    written.append(name)
                    continue
                handle = self.kernel32.GlobalAlloc(GMEM_MOVEABLE, max(len(data), 1))
                if not handle:
                    raise ClipboardError("out of memory for the clipboard")
                pointer = self.kernel32.GlobalLock(handle)
                ctypes.memmove(pointer, data, len(data))
                self.kernel32.GlobalUnlock(handle)
                if not self.user32.SetClipboardData(number, handle):
                    self.kernel32.GlobalFree(handle)  # the system owns it only once it is set
                    raise ClipboardError(f"Windows refused the clipboard format {name!r}")
                written.append(name)
        return written

    def clear(self) -> None:
        with _Open(self.user32):
            self.user32.EmptyClipboard()


def _decode(name: str, data: bytes) -> bytes:
    """Clipboard bytes as the package sees them: UTF-8 text, plain HTML, PNG for bitmaps."""
    if name == "CF_UNICODETEXT":
        return data.decode("utf-16-le", "replace").split("\x00", 1)[0].encode("utf-8")
    if name in ("CF_DIB", "CF_DIBV5"):
        return png_from_dib(data)
    if name == HTML_FORMAT:
        return html_from_fragment(data)
    return data


def _encode(name: str, data: bytes) -> bytes:
    """The bytes Windows expects for the format *name*, from what the package wrote."""
    if name == "CF_UNICODETEXT":
        return data.decode("utf-8").encode("utf-16-le") + b"\x00\x00"
    if name in ("CF_DIB", "CF_DIBV5"):
        return dib_from_png(data)
    if name == HTML_FORMAT:
        return html_fragment(data)
    return data


def html_fragment(html: bytes) -> bytes:
    """The CF_HTML clipboard text around an HTML fragment: a header of byte offsets, then the page.

    Examples
    --------
    >>> data = html_fragment(b"<b>hi</b>")
    >>> data.startswith(b"Version:0.9") and html_from_fragment(data)
    b'<b>hi</b>'
    """
    header = ("Version:0.9\r\nStartHTML:{0:010d}\r\nEndHTML:{1:010d}\r\nStartFragment:{2:010d}\r\n"
              "EndFragment:{3:010d}\r\n")
    before = b"<html><body>\r\n<!--StartFragment-->"
    after = b"<!--EndFragment-->\r\n</body></html>"
    start = len(header.format(0, 0, 0, 0))
    fragment = start + len(before)
    end_fragment = fragment + len(html)
    end = end_fragment + len(after)
    return header.format(start, end, fragment, end_fragment).encode("ascii") + before + html + after + b"\x00"


def html_from_fragment(data: bytes) -> bytes:
    """The fragment of CF_HTML clipboard text (the whole text when its header is missing)."""
    data = data.rstrip(b"\x00")
    offsets: dict[str, int] = {}
    for line in data[:400].split(b"\r\n"):
        key, _, value = line.partition(b":")
        if value.strip().isdigit():
            offsets[key.decode("ascii", "replace")] = int(value)
    if "StartFragment" in offsets and "EndFragment" in offsets:
        return data[offsets["StartFragment"]:offsets["EndFragment"]]
    if "StartHTML" in offsets:
        return data[offsets["StartHTML"]:]
    return data


def png_from_dib(data: bytes) -> bytes:
    """A PNG from a packed device-independent bitmap (``CF_DIB`` or ``CF_DIBV5``)."""
    from ....model.elements.structure import Pixels

    header_size, = struct.unpack_from("<I", data)
    bit_count, = struct.unpack_from("<H", data, 14)
    compression, = struct.unpack_from("<I", data, 16)
    colors_used, = struct.unpack_from("<I", data, 32)
    masks = 12 if compression == BI_BITFIELDS and header_size == 40 else 0
    palette = (colors_used or (1 << bit_count if bit_count <= 8 else 0)) * 4
    offset = FILE_HEADER + header_size + masks + palette
    bitmap = b"BM" + struct.pack("<IHHI", FILE_HEADER + len(data), 0, 0, offset) + data
    pixels = Pixels.decode(bitmap)
    if bit_count == 32 and header_size == 40 and compression != BI_BITFIELDS:
        # A plain 32-bit DIB has no alpha channel by definition; decoders that read one see a transparent picture.
        pixels = Pixels.from_array(pixels.rgba()[..., :3])
    return pixels.encode("png")


def dib_from_png(data: bytes) -> bytes:
    """A ``CF_DIBV5`` bitmap (32-bit, straight alpha, bottom-up rows) from PNG bytes.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.elements.structure import Pixels
    >>> png = Pixels.from_array(np.ones((2, 3, 3))).encode()
    >>> dib = dib_from_png(png)
    >>> len(dib), Pixels.decode(png_from_dib(dib)).shape
    (148, (2, 3))
    """
    import numpy as np

    from ....model.elements.structure import Pixels

    rgba = np.clip(np.rint(Pixels.decode(data).rgba() * 255), 0, 255).astype(np.uint8)
    height, width = rgba.shape[:2]
    bgra = rgba[::-1, :, [2, 1, 0, 3]].tobytes()
    header = struct.pack("<IiiHHIIiiII", V5_SIZE, width, height, 1, 32, BI_BITFIELDS, len(bgra), 2835, 2835, 0, 0)
    header += struct.pack("<IIIII", 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000, LCS_SRGB)
    header += bytes(36) + struct.pack("<III", 0, 0, 0)  # endpoints, gamma
    header += struct.pack("<IIII", 4, 0, 0, 0)  # LCS_GM_IMAGES intent, no profile
    return header + bgra
