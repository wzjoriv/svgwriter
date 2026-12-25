"""
Constants for ``vecscript.tools.host``: names and separators shared by every host adapter.
"""

from __future__ import annotations

from typing import Final

__all__ = ["CODE_NAME", "OPTION_SEPARATORS", "PYTHON_VARIABLE"]

PYTHON_VARIABLE: Final = "VECSCRIPT_PYTHON"
CODE_NAME: Final = "<vecscript code>"
OPTION_SEPARATORS: Final = (",", "\n")
