"""
The build time stamped into reproducible files: ``SOURCE_DATE_EPOCH`` when set, else a fixed date.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from ._constants import BUILD_EPOCH

__all__ = ["build_time"]


def build_time() -> datetime:
    """The time stamped on every Office file, print-standard PDF and built font: ``SOURCE_DATE_EPOCH`` (seconds) when set and valid, else 1980-01-01 UTC.

    Examples
    --------
    >>> from vecscript._internal._stamp import build_time
    >>> build_time().year >= 1980
    True
    """
    try:
        stamp = datetime.fromtimestamp(int(os.environ["SOURCE_DATE_EPOCH"]), timezone.utc)
    except (KeyError, ValueError, OverflowError, OSError):
        return BUILD_EPOCH
    return max(stamp, BUILD_EPOCH)
