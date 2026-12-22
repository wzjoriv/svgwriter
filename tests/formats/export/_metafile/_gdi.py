"""Play an EMF through Windows GDI into pixels, to check what Office and other GDI programs will see."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

import numpy as np


class _Header(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def play(data: bytes, width: int, height: int) -> np.ndarray:
    """The metafile drawn by GDI on white at *width* by *height* pixels, as RGB floats."""
    gdi32 = ctypes.WinDLL("gdi32")  # type: ignore[attr-defined]
    gdi32.SetEnhMetaFileBits.restype = wintypes.HANDLE
    gdi32.SetEnhMetaFileBits.argtypes = [wintypes.UINT, ctypes.c_char_p]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p),
                                       wintypes.HANDLE, wintypes.DWORD]
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.PlayEnhMetaFile.argtypes = [wintypes.HDC, wintypes.HANDLE, ctypes.POINTER(wintypes.RECT)]
    gdi32.PatBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi32.DeleteEnhMetaFile.argtypes = [wintypes.HANDLE]
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    metafile = gdi32.SetEnhMetaFileBits(len(data), data)
    assert metafile, "GDI rejected the metafile"
    dc = gdi32.CreateCompatibleDC(None)
    header = _Header(ctypes.sizeof(_Header), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(dc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    try:
        gdi32.SelectObject(dc, bitmap)
        gdi32.PatBlt(dc, 0, 0, width, height, 0x00FF0062)  # WHITENESS
        assert gdi32.PlayEnhMetaFile(dc, metafile, ctypes.byref(wintypes.RECT(0, 0, width, height)))
        raw = ctypes.string_at(bits, width * height * 4)
    finally:
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(dc)
        gdi32.DeleteEnhMetaFile(metafile)
    pixels = np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 4)
    return pixels[..., 2::-1].astype(float) / 255
