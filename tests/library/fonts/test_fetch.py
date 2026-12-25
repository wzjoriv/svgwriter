import asyncio
import warnings

import pytest

import vecscript as vs
from tests.conftest import box_font
from vecscript._internal._presets import FONTS


@pytest.fixture
def clean_fonts():
    state = FONTS.state()
    yield
    FONTS.restore(state)


def test_fetch_registers_downloaded_fonts(clean_fonts, tmp_path) -> None:
    path = tmp_path / "box.ttf"
    path.write_bytes(box_font("SvgwFetched"))
    assert asyncio.run(vs.fonts.fetch(path.as_uri())) == ["SvgwFetched"]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert vs.ops.text_width("A", font_family="SvgwFetched") > 0


def test_fetch_reports_missing_files(tmp_path) -> None:
    with pytest.raises(OSError):
        asyncio.run(vs.fonts.fetch((tmp_path / "missing.ttf").as_uri()))
