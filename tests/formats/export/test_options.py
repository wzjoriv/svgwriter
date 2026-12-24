from __future__ import annotations

import inspect
from typing import Any

import pytest

import svgwriter as svg


def _ways(name: str) -> list[str]:
    found = svg.formats.get(name)
    return [way for way, able in (("write", found.writable), ("read", found.readable)) if able]


@pytest.mark.parametrize("name", svg.formats.list())
def test_every_builtin_format_declares_its_options(name: str) -> None:
    for way in _ways(name):
        names = svg.formats.get(name).option_names(way)
        assert names is not None, f"{name} {way} passes options on unchecked"
        assert all(isinstance(option, str) and ":" not in option for option in names)


@pytest.mark.parametrize("name", svg.formats.writers())
def test_unknown_write_option_names_the_format_and_its_options(name: str) -> None:
    with pytest.raises(TypeError) as caught:
        svg.formats.get(name).write(svg.Document(4, 4), bogus_option=1)
    message = str(caught.value)
    assert message.startswith(f"{name} has no write option 'bogus_option'")
    assert "<locals>" not in message and "_raster" not in message


def test_unknown_option_suggests_and_lists() -> None:
    with pytest.raises(TypeError, match=r"png has no write option 'qualty'; did you mean 'quality'\? "
                                        r"\(png write options: scale, .*quality.*\)"):
        svg.Document(4, 4).export("png", qualty=80)

    class Bare(svg.formats.Format, name="bare-options-test", binary=False):
        def write(self, document):
            return ""

    try:
        with pytest.raises(TypeError, match=r"bare-options-test takes no write options"):
            svg.Document(4, 4).export("bare-options-test", dpi=3)
    finally:
        svg.registry.format.unregister("bare-options-test")


def test_an_option_of_the_other_way_says_so() -> None:
    with pytest.raises(TypeError, match="page is a read option"):
        svg.Document(4, 4).export("pdf", page=1)


def test_read_options_are_checked(tmp_path: Any) -> None:
    path = svg.Document(4, 4).save(tmp_path / "a.pdf")
    with pytest.raises(TypeError, match=r"pdf has no read option 'pages'; did you mean 'page'\?"):
        svg.Document.open(path, pages=0)
    with pytest.raises(TypeError, match="mermaid has no read option 'them'"):
        svg.Document.from_string("flowchart LR\n  A --> B", "mermaid", them="dark")


@pytest.mark.parametrize(("name", "options", "message"), [
    ("jpeg", {"quality": 500}, "jpeg: quality must be from 0 to 100, not 500"),
    ("webp", {"quality": -1}, "webp: quality must be from 0 to 100, not -1"),
    ("png", {"dpi": 0}, "png: dpi must be at least 1, not 0"),
    ("png", {"quality": "high"}, "png: quality must be a number, not 'high'"),
    ("gcode", {"mode": "cut"}, "gcode: mode must be 'mill' or 'laser', not 'cut'"),
    ("gcode", {"mode": "lazer"}, "gcode: mode must be 'mill' or 'laser', not 'lazer'; did you mean 'laser'?"),
])
def test_values_outside_their_limits_raise(name: str, options: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError) as caught:
        svg.Document(4, 4).export(name, **options)
    assert str(caught.value) == message


def test_values_inside_their_limits_pass() -> None:
    doc = svg.Document(4, 4)
    assert doc.export("jpeg", quality=0)[:2] == b"\xff\xd8"
    assert str(doc.export("gcode", mode="laser")).startswith("G21")
    assert doc.export("png", dpi=None)[:4] == b"\x89PNG"


def test_declared_references_expand_to_keyword_parameters() -> None:
    from svgwriter.formats.export._plotter._cnc import to_gcode

    expected = [name for name, parameter in inspect.signature(to_gcode).parameters.items()
                if parameter.kind is inspect.Parameter.KEYWORD_ONLY]
    assert svg.formats.get("gcode").option_names() == tuple(expected)


def test_a_plugin_taking_any_option_stays_unchecked_unless_it_declares() -> None:
    class Loose(svg.formats.Format, name="loose-test", extensions=(".loose",), binary=False):
        def write(self, document: Any, **options: Any) -> str:
            return ",".join(sorted(options))

    class Strict(svg.formats.Format, name="strict-test", extensions=(".strict",), binary=False,
                 write_options=("depth",), limits={"depth": (1, 3)}):
        def write(self, document: Any, *, width: int = 1, **options: Any) -> str:
            return str(width + options.get("depth", 0))

    try:
        doc = svg.Document(4, 4)
        assert svg.formats.get("loose-test").option_names() is None
        assert doc.export("loose-test", anything=1) == "anything"
        assert svg.formats.get("strict-test").option_names() == ("width", "depth")
        assert doc.export("strict-test", width=2, depth=3) == "5"
        with pytest.raises(TypeError, match="did you mean 'depth'"):
            doc.export("strict-test", dept=1)
        with pytest.raises(ValueError, match="strict-test: depth must be from 1 to 3, not 9"):
            doc.export("strict-test", depth=9)
    finally:
        svg.registry.format.unregister("loose-test")
        svg.registry.format.unregister("strict-test")


@pytest.mark.parametrize("key", ["markdown", "notes.md", "plantuml"])
def test_writing_a_read_only_format_says_so(key: str) -> None:
    with pytest.raises(svg.errors.UnknownNameError, match=r"format is read-only: no format can write"):
        svg.formats.writer(key)
