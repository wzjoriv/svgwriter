"""PDF functions evaluated for tint transforms and shadings."""

from __future__ import annotations

import pytest

from svgwriter.formats.export._vector._pdf_functions import pdf_function
from svgwriter.formats.export._vector._pdf_objects import Stream


def _calculator(code: bytes, inputs: int, outputs: int) -> Stream:
    return Stream({"FunctionType": 4, "Domain": [0, 1] * inputs, "Range": [0, 1] * outputs}, code)


def test_exponential_interpolates_between_its_ends() -> None:
    function = pdf_function({}, {"FunctionType": 2, "Domain": [0, 1], "C0": [0, 0, 0, 0], "C1": [0, 0.8, 0.6, 0.1],
                                 "N": 1})
    assert function([0.5]) == pytest.approx([0, 0.4, 0.3, 0.05])


def test_calculator_runs_postscript() -> None:
    function = pdf_function({}, _calculator(b"{ dup 0.5 mul exch 0.25 gt { 1 } { 0 } ifelse 0 0 }", 1, 4))
    assert function([0.6]) == pytest.approx([0.3, 1, 0, 0])
    assert function([0.1]) == pytest.approx([0.05, 0, 0, 0])


def test_empty_calculator_passes_values_through() -> None:
    assert pdf_function({}, _calculator(b"{}", 2, 2))([0.2, 0.7]) == pytest.approx([0.2, 0.7])


def test_calculator_clips_to_its_range() -> None:
    assert pdf_function({}, _calculator(b"{ 2 mul }", 1, 1))([0.8]) == [1.0]


def test_sampled_function_interpolates_linearly() -> None:
    stream = Stream({"FunctionType": 0, "Domain": [0, 1], "Range": [0, 1, 0, 1], "Size": [2], "BitsPerSample": 8},
                    bytes([0, 255, 255, 0]))
    assert pdf_function({}, stream)([0.25]) == pytest.approx([0.25, 0.75])


def test_stitching_picks_its_part() -> None:
    parts = [{"FunctionType": 2, "Domain": [0, 1], "C0": [0], "C1": [1], "N": 1},
             {"FunctionType": 2, "Domain": [0, 1], "C0": [1], "C1": [0], "N": 1}]
    function = pdf_function({}, {"FunctionType": 3, "Domain": [0, 1], "Functions": parts, "Bounds": [0.5],
                                 "Encode": [0, 1, 0, 1]})
    assert function([0.25]) == pytest.approx([0.5]) and function([0.75]) == pytest.approx([0.5])


def test_unknown_operator_or_type_is_unsupported() -> None:
    assert pdf_function({}, {"FunctionType": 9}) is None
    with pytest.raises(ValueError, match="calculator"):
        pdf_function({}, _calculator(b"{ frobnicate }", 1, 1))([0.5])
