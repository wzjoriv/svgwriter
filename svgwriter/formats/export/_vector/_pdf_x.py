"""
PDF/X print files: the version keys, XMP metadata, page boxes and file identifier a press checks for.
"""

from __future__ import annotations

import hashlib
import uuid
from typing import Literal, TypeAlias

from ...._internal._escape import escape_text
from ._constants import (
    CATALOG_METADATA_RE,
    MEDIA_BOX_ARRAY_RE,
    OBJECT_RE,
    PAGE_BOX_RE,
    PAGE_OBJECT_RE,
    PDF_STANDARD_TITLE,
    PDF_STANDARDS,
    PDF_VERSION_RE,
    PRODUCER_RE,
    ROOT_RE,
    TRAILER_INFO_RE,
    XMP_PACKET,
)
from ._pdf_intent import append_update, object_body, pdf_string

__all__ = ["PdfStandard", "check_standard", "with_standard"]

PdfStandard: TypeAlias = Literal["pdf/x-4"]


def check_standard(standard: str, space: str | None) -> bytes:
    """The ``GTS_PDFXVersion`` of *standard*, checked against the output profile's color space.

    Parameters
    ----------
    standard : str
        A :data:`PdfStandard`, in any case.
    space : str or None
        The color space of the ``icc`` profile, or None without one.

    Returns
    -------
    bytes
        The version name written into the file.

    Raises
    ------
    ValueError
        If the standard is unknown or there is no CMYK printing profile to declare.

    Examples
    --------
    >>> from svgwriter.formats.export._vector._pdf_x import check_standard
    >>> check_standard("PDF/X-4", "CMYK")
    b'PDF/X-4'
    """
    key = standard.lower()
    if key not in PDF_STANDARDS:
        raise ValueError(f"unknown PDF standard {standard!r}; expected one of {sorted(PDF_STANDARDS)}")
    if space != "CMYK":
        raise ValueError(f"{standard!r} needs icc= with the CMYK profile of the press the file is printed on")
    return PDF_STANDARDS[key][0]


def _text(text: str) -> bytes:
    try:
        text.encode("latin-1")
    except UnicodeEncodeError:
        return b"<FEFF" + text.encode("utf-16-be").hex().upper().encode("ascii") + b">"
    return pdf_string(text)


def _pages(data: bytes) -> dict[int, bytes]:
    """The last definition of every page object, by number."""
    ends = {int(match.group(1)): match.end() for match in OBJECT_RE.finditer(data)}
    pages = {}
    for number, end in ends.items():
        body = data[end:data.index(b"endobj", end)].strip()
        if body.startswith(b"<<") and b"stream" not in body and PAGE_OBJECT_RE.search(body):
            pages[number] = body
    return pages


def _with_boxes(body: bytes) -> bytes:
    media = MEDIA_BOX_ARRAY_RE.search(body)
    if media is None:
        return body
    box = b" " + media.group(1)
    body = PAGE_BOX_RE.sub(b"", body)
    return body[:body.rindex(b">>")] + b"\n/BleedBox" + box + b"\n/TrimBox" + box + b">>"


def with_standard(data: bytes, standard: str, *, title: str | None = None, author: str | None = None,
                  moment: str = "") -> bytes:
    """A PDF with an output intent turned into a *standard* print file by an incremental update.

    Every page gets a ``TrimBox`` and ``BleedBox`` equal to its media box (the document is the
    finished page), the document information gets the standard's version, a title, dates and
    ``Trapped``, the catalog gets matching XMP metadata, and the trailer a file identifier.

    Parameters
    ----------
    data : bytes
        A PDF with a CMYK output intent, as the PDF exporter writes it.
    standard : str
        A :data:`PdfStandard`.
    title, author : str, optional
        The document title (PDF/X requires one: defaults to ``"Untitled"``) and author.
    moment : str, optional
        The creation time as ``YYYY-MM-DDTHH:MM:SSZ``. Defaults to 1980-01-01, so the file is
        reproducible.

    Returns
    -------
    bytes
        The print file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from lcms2 import Profile, spaces
    >>> press = Profile.from_space(spaces.cmyk).to_bytes()
    >>> data = svg.Document(4, 4).export("pdf", icc=press, standard="pdf/x-4")
    >>> b"/GTS_PDFXVersion (PDF/X-4)" in data and b"/TrimBox" in data
    True
    """
    version, header = PDF_STANDARDS[standard.lower()]
    moment = moment or "1980-01-01T00:00:00Z"
    tail = data[data.rindex(b"trailer"):]
    root_match, info_match = ROOT_RE.search(tail), TRAILER_INFO_RE.search(tail)
    if root_match is None or info_match is None:
        raise ValueError("the PDF trailer has no /Root or /Info")
    root, info = int(root_match.group(1)), int(info_match.group(0).split()[1])
    digest = hashlib.md5(data, usedforsecurity=False).digest()
    producer_match = PRODUCER_RE.search(object_body(data, info))
    producer = producer_match.group(1).decode("latin-1") if producer_match else "svgwriter"
    title = title or PDF_STANDARD_TITLE
    pdf_date = b"(D:" + moment.replace("-", "").replace(":", "").replace("T", "").encode("ascii") + b")"
    creator = f"\n<dc:creator><rdf:Seq><rdf:li>{escape_text(author)}</rdf:li></rdf:Seq></dc:creator>" if author else ""
    xmp = XMP_PACKET.format(title=escape_text(title), creator=creator, date=moment, producer=escape_text(producer),
                            version=version.decode("ascii"), uuid=uuid.UUID(bytes=digest)).encode("utf-8")
    size = max(int(match.group(1)) for match in OBJECT_RE.finditer(data)) + 1
    catalog = CATALOG_METADATA_RE.sub(b"", object_body(data, root))
    entries = [b"/Title " + _text(title)]
    if author:
        entries.append(b"/Author " + _text(author))
    if producer_match:
        entries.append(producer_match.group(0))
    entries += [b"/CreationDate " + pdf_date, b"/ModDate " + pdf_date, b"/Trapped /False",
                b"/GTS_PDFXVersion " + pdf_string(version.decode("ascii"))]
    objects = {
        info: b"<<" + b"\n".join(entries) + b">>",
        size: b"<</Type /Metadata\n/Subtype /XML\n/Length %d>> stream\n" % len(xmp) + xmp + b"\nendstream",
        root: catalog[:catalog.rindex(b">>")] + b"\n/Metadata %d 0 R>>" % size,
    }
    objects.update({number: _with_boxes(body) for number, body in _pages(data).items()})
    identifier = b"<" + digest.hex().upper().encode("ascii") + b">"
    data = PDF_VERSION_RE.sub(b"%PDF-" + header, data, count=1)
    return append_update(data, objects, b"/ID [" + identifier + b" " + identifier + b"]")
