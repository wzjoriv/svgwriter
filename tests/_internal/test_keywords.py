"""Keywords of earlier versions: a call with one names the current spelling; other calls are untouched."""

from __future__ import annotations

import asyncio
import inspect

import pytest

from svgwriter._internal import _component_state
from svgwriter._internal._keywords import FFMPEG_DECODER, FFMPEG_ENCODER, renamed_keyword, renamed_keywords


@renamed_keywords("make", FFMPEG_ENCODER)
def make(path: str, *, encoder: object = None) -> tuple[str, object]:
    """Make something."""
    return path, encoder


@renamed_keywords("make_async", FFMPEG_ENCODER)
async def make_async(path: str, *, encoder: object = None) -> tuple[str, object]:
    return path, encoder


def test_calls_without_old_keywords_pass_through() -> None:
    assert make("a", encoder="x") == ("a", "x") and make("b") == ("b", None)
    assert make.__name__ == "make" and make.__doc__ == "Make something."
    assert list(inspect.signature(make).parameters) == ["path", "encoder"]


def test_the_old_keyword_names_the_new_spelling() -> None:
    with pytest.raises(TypeError, match=r"^make\(ffmpeg='/opt/ff'\) is now "
                                        r"encoder=svg\.video\.backends\.ffmpeg\.configure\(executable='/opt/ff'\)$"):
        make("a", ffmpeg="/opt/ff")  # pyright: ignore[reportCallIssue]
    with pytest.raises(TypeError, match=r"^make\(ffmpeg=None\) is now encoder=svg\.video\.backends\.ffmpeg$"):
        make("a", ffmpeg=None)  # pyright: ignore[reportCallIssue]


def test_plain_renames_and_failing_conversions() -> None:
    assert str(renamed_keyword("Star", {"sides": "points"}, {"sides": 5})) == "Star(sides=) is now points="
    broken = {"size": ("scale", lambda value: 1 / value)}
    assert str(renamed_keyword("Zoom", broken, {"size": 0})) == "Zoom(size=0) is now scale="


def test_coroutine_functions_stay_coroutine_functions() -> None:
    assert inspect.iscoroutinefunction(make_async)
    assert asyncio.run(make_async("a", encoder=1)) == ("a", 1)
    with pytest.raises(TypeError, match="make_async"):
        asyncio.run(make_async("a", ffmpeg="x"))  # pyright: ignore[reportCallIssue]


def test_the_decoder_spelling() -> None:
    error = renamed_keyword("Footage", FFMPEG_DECODER, {"ffmpeg": "x"})
    assert str(error) == "Footage(ffmpeg='x') is now decoder=svg.video.backends.ffmpeg.configure(executable='x')"


def test_components_share_the_mechanism() -> None:
    assert _component_state.renamed_keyword is renamed_keyword
