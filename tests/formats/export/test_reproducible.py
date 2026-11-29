import io
import re
import time
import zipfile

import pytest

import svgwriter as svg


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
    first = svg.export.export(_document(), fmt)
    time.sleep(1.1)
    assert svg.export.export(_document(), fmt) == first


def test_pdf_link_address_is_kept():
    data = svg.export.export(_linked(), "pdf")
    assert re.search(rb"/URI \(https://example\.com\)", data)


@pytest.mark.parametrize("fmt", ["pptx", "docx", "xlsx"])
def test_source_date_epoch_stamps_the_package(fmt, monkeypatch):
    pytest.importorskip({"pptx": "pptx", "docx": "docx", "xlsx": "openpyxl"}[fmt])
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    archive = zipfile.ZipFile(io.BytesIO(svg.export.export(_document(), fmt)))
    assert {entry.date_time for entry in archive.infolist()} == {(2023, 11, 14, 22, 13, 20)}
    assert b"2023-11-14T22:13:20Z" in archive.read("docProps/core.xml")


@pytest.mark.parametrize("fmt", ["pptx", "docx", "xlsx"])
def test_default_stamp_is_1980(fmt):
    pytest.importorskip({"pptx": "pptx", "docx": "docx", "xlsx": "openpyxl"}[fmt])
    archive = zipfile.ZipFile(io.BytesIO(svg.export.export(_document(), fmt)))
    assert {entry.date_time for entry in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}
