import hashlib
import io
import re
import time
import warnings
import zipfile

import pytest

import svgwriter as svg
from tests.formats.export.formats_drawing import formats_drawing


def _document():
    doc = svg.Document(120, 60)
    doc.rect(x=0, y=0, width=120, height=60, fill="red")
    doc.text("Hello", x=10, y=30, font_size=14)
    return doc


def _linked():
    return svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50">'
                                    '<a href="https://example.com"><rect width="50" height="20"/></a></svg>')


@pytest.mark.parametrize("fmt", ["pdf", "eps", "pptx", "docx", "xlsx"])
def test_two_builds_are_identical(fmt):
    pytest.importorskip({"pptx": "pptx", "docx": "docx", "xlsx": "openpyxl"}.get(fmt, "skia"))
    first = _document().export(fmt)
    time.sleep(1.1)
    assert _document().export(fmt) == first


def test_pdf_link_address_is_kept():
    data = _linked().export("pdf")
    assert re.search(rb"/URI \(https://example\.com\)", data)


@pytest.mark.parametrize("fmt", ["pptx", "docx", "xlsx"])
def test_source_date_epoch_stamps_the_package(fmt, monkeypatch):
    pytest.importorskip({"pptx": "pptx", "docx": "docx", "xlsx": "openpyxl"}[fmt])
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    archive = zipfile.ZipFile(io.BytesIO(_document().export(fmt)))
    assert {entry.date_time for entry in archive.infolist()} == {(2023, 11, 14, 22, 13, 20)}
    assert b"2023-11-14T22:13:20Z" in archive.read("docProps/core.xml")


@pytest.mark.parametrize("fmt", ["pptx", "docx", "xlsx"])
def test_default_stamp_is_1980(fmt):
    pytest.importorskip({"pptx": "pptx", "docx": "docx", "xlsx": "openpyxl"}[fmt])
    archive = zipfile.ZipFile(io.BytesIO(_document().export(fmt)))
    assert {entry.date_time for entry in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def _drawing():
    doc = formats_drawing(formula=False)
    doc.root.set("width", "105mm")
    doc.root.set("height", "78.75mm")
    doc.add(svg.HStack(svg.rect(0, 0, 20, 10, fill="teal"),
                       svg.Cascade(*[svg.rect(0, 0, 8, 12) for _ in range(3)], rotate=(-9, 9), seed=4), gap=3))
    doc.add(svg.paths.star(380, 20, 12, 5, fill="gold")).animate.fade_in(duration=1)
    return doc


def _written(doc, fmt):
    try:
        data = doc.export(fmt)
    except ImportError:
        return None
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def test_no_export_changes_what_another_writes():
    names = [name for name in svg.registry.format.list()
             if svg.registry.format.get(name).writable and not svg.registry.format.get(name).timed]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", svg.errors.ExportLossWarning)
        alone = {name: _written(_drawing(), name) for name in names}
        for order in (names, names[::-1]):
            doc = _drawing()
            markup = doc.to_string()
            assert {name: _written(doc, name) for name in order} == alone
            assert doc.to_string() == markup
