"""Keywords of earlier versions: a call with one names the current spelling; other calls are untouched."""

from __future__ import annotations

import asyncio
import inspect

import pytest

from svgwriter._internal._keywords import FFMPEG_DECODER, FFMPEG_ENCODER, renamed_keywords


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
    with pytest.raises(TypeError, match=r"^make\(ffmpeg=\) is now "
                                        r"encoder=svg\.video\.backends\.ffmpeg\.configure\(executable='/opt/ff'\)$"):
        make("a", ffmpeg="/opt/ff")  # pyright: ignore[reportCallIssue]
    with pytest.raises(TypeError, match=r"configure\(executable=\.\.\.\)$"):
        make("a", ffmpeg=None)  # pyright: ignore[reportCallIssue]


def test_coroutine_functions_stay_coroutine_functions() -> None:
    assert inspect.iscoroutinefunction(make_async)
    assert asyncio.run(make_async("a", encoder=1)) == ("a", 1)
    with pytest.raises(TypeError, match="make_async"):
        asyncio.run(make_async("a", ffmpeg="x"))  # pyright: ignore[reportCallIssue]


def test_the_decoder_spelling() -> None:
    assert FFMPEG_DECODER["ffmpeg"]("x") == "decoder=svg.video.backends.ffmpeg.configure(executable='x')"
