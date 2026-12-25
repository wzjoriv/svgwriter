"""
Signature bytes shared by the codecs, the exporters and the readers.
"""

from __future__ import annotations

from typing import Final

__all__ = ["BMP_MAGIC", "PNG_SIGNATURE"]

PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
BMP_MAGIC: Final = b"BM"
