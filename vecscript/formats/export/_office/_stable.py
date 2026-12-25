"""Reproducible Office packages: fixed timestamps (or ``SOURCE_DATE_EPOCH``) in the zip and in the document properties."""

from __future__ import annotations

import io
import re
import zipfile
from typing import Any

from ...._internal._stamp import build_time

__all__: list[str] = []

_TIMES = re.compile(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:(?:created|modified)>)")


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
