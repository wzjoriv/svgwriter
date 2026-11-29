"""Reproducible Office packages: fixed timestamps (or ``SOURCE_DATE_EPOCH``) in the zip and in the document properties."""

from __future__ import annotations

import io
import os
import re
import zipfile
from datetime import datetime, timezone
from typing import Any

__all__: list[str] = []

ZIP_EPOCH = datetime(1980, 1, 1, tzinfo=timezone.utc)
"""The earliest time a zip entry can hold, used when ``SOURCE_DATE_EPOCH`` is not set."""


_TIMES = re.compile(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:(?:created|modified)>)")


def build_time() -> datetime:
    """The time stamped on every Office file: ``SOURCE_DATE_EPOCH`` (seconds) when set and valid, else 1980-01-01 UTC.

    Examples
    --------
    >>> from svgwriter.formats.export._office._stable import build_time
    >>> build_time().year >= 1980
    True
    """
    try:
        stamp = datetime.fromtimestamp(int(os.environ["SOURCE_DATE_EPOCH"]), timezone.utc)
    except (KeyError, ValueError, OverflowError, OSError):
        return ZIP_EPOCH
    return max(stamp, ZIP_EPOCH)


def stamp_properties(properties: Any) -> None:
    """Set the created and modified times of python-pptx, python-docx or openpyxl document properties to the build time."""
    moment = build_time()
    if properties.__class__.__module__.startswith("openpyxl"):
        moment = moment.replace(tzinfo=None)
    properties.created = moment
    properties.modified = moment


def stable_zip(data: bytes) -> bytes:
    """*data* (a zip package) rewritten with every entry timestamped at the build time, in its original order."""
    time = build_time()
    moment = time.timetuple()[:6]
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            entry = zipfile.ZipInfo(info.filename, moment)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            content = source.read(info)
            if info.filename == "docProps/core.xml":  # openpyxl stamps the save time over what was set
                content = _TIMES.sub(rb"\g<1>" + stamp + rb"\g<2>", content)
            target.writestr(entry, content)
    return out.getvalue()
