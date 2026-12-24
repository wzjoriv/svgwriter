"""
Constants for the Windows enhanced metafile (EMF) writer: record types, GDI flags and the reference device.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "AC_SRC_ALPHA", "BS_NULL", "BS_SOLID", "DEVICE_MM", "DEVICE_PX", "DIB_RGB_COLORS", "EMF_SIGNATURE", "EMF_VERSION",
    "EMR", "EMF_HEADER", "EMF_SIGNATURE_BYTES", "FW_BOLD", "FW_NORMAL", "MM_ANISOTROPIC", "PS_CAPS", "PS_GEOMETRIC", "PS_JOINS", "PS_NULL", "PS_USERSTYLE",
    "SUBUNITS", "TA_BASELINE", "TRANSPARENT_MODE", "FILL_MODES", "HUNDREDTHS_MM_PER_PX", "DEFAULT_FONT",
]

EMR: Final = {
    "HEADER": 1, "POLYBEZIERTO": 5, "SETWINDOWEXTEX": 9, "SETWINDOWORGEX": 10, "SETVIEWPORTEXTEX": 11,
    "SETVIEWPORTORGEX": 12, "EOF": 14, "SETMAPMODE": 17, "SETBKMODE": 18, "SETPOLYFILLMODE": 19,
    "SETTEXTALIGN": 22, "SETTEXTCOLOR": 24, "MOVETOEX": 27, "SELECTOBJECT": 37, "CREATEBRUSHINDIRECT": 39,
    "DELETEOBJECT": 40, "LINETO": 54, "BEGINPATH": 59, "ENDPATH": 60, "CLOSEFIGURE": 61, "FILLPATH": 62,
    "STROKEANDFILLPATH": 63, "STROKEPATH": 64, "EXTCREATEFONTINDIRECTW": 82, "EXTTEXTOUTW": 84, "EXTCREATEPEN": 95,
    "ALPHABLEND": 114,
}
"""EMF record types by name ([MS-EMF] 2.1.1)."""
EMF_SIGNATURE: Final = 0x464D4520
EMF_HEADER: Final = b"\x01\x00\x00\x00"
"""The first four bytes of a metafile: the ``EMR_HEADER`` record type."""
EMF_SIGNATURE_BYTES: Final = b" EMF"
"""The header's signature as it sits in the file, at byte 40."""
EMF_VERSION: Final = 0x10000
SUBUNITS: Final = 16
"""Logical units per page unit: coordinates are integers, so a sixteenth of a pixel keeps curves smooth."""
DEVICE_PX: Final = 9600
DEVICE_MM: Final = 2540
"""The reference device: 9600 pixels over 2540 mm, exactly 96 pixels per inch."""
HUNDREDTHS_MM_PER_PX: Final = 2540 / 96
MM_ANISOTROPIC: Final = 8
TRANSPARENT_MODE: Final = 1
FILL_MODES: Final = {True: 1, False: 2}
"""``SetPolyFillMode`` values by even-odd: ``ALTERNATE`` or ``WINDING``."""
TA_BASELINE: Final = 24
BS_SOLID: Final = 0
BS_NULL: Final = 1
PS_NULL: Final = 5
PS_USERSTYLE: Final = 7
PS_GEOMETRIC: Final = 0x10000
PS_CAPS: Final = {"round": 0x000, "square": 0x100, "butt": 0x200}
PS_JOINS: Final = {"round": 0x0000, "bevel": 0x1000, "miter": 0x2000, "miter-clip": 0x2000, "arcs": 0x2000}
FW_NORMAL: Final = 400
FW_BOLD: Final = 700
DIB_RGB_COLORS: Final = 0
AC_SRC_ALPHA: Final = 1
DEFAULT_FONT: Final = "Arial"
