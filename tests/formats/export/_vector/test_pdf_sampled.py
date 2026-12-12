from __future__ import annotations

import zlib

import numpy as np

from svgwriter.formats.export._vector._constants import SAMPLED_GRID
from svgwriter.formats.export._vector._pdf_objects import Stream, _objects
from svgwriter.formats.export._vector._pdf_sampled import sampled_function


def parsed(body: bytes) -> tuple[dict, np.ndarray]:
    (value,) = _objects(b"1 0 obj\n" + body + b"\nendobj\n").values()
    assert isinstance(value, Stream)
    return value.info, np.frombuffer(zlib.decompress(value.raw), ">u2")


def test_one_input_is_sampled_along_its_domain():
    ramp = {"FunctionType": 2, "Domain": [0, 2], "C0": [0, 0, 0], "C1": [1, 1, 1], "N": 1}
    info, samples = parsed(sampled_function({}, ramp, lambda rgb: rgb))
    assert info["Size"] == [2048] and info["Range"] == [0, 1] * 3 and info["BitsPerSample"] == 16
    assert samples[:3].tolist() == [0, 0, 0] and samples[-3:].tolist() == [65535] * 3


def test_repeating_program_keeps_every_period():
    folded = Stream({"FunctionType": 4, "Domain": [0, 3, 0, 1], "Range": [0, 1, 0, 1, 0, 1]},
                    b"{pop dup truncate sub dup dup}")
    info, samples = parsed(sampled_function({1: folded}, folded, lambda rgb: rgb[:, :1]))
    assert info["Size"] == [3072, 2]
    row = samples[:3072] / 65535
    assert row[1023] > 0.99 and row[1025] < 0.01 and np.array_equal(samples[:3072], samples[3072:])


def test_two_inputs_that_both_matter_get_a_grid():
    radial = Stream({"FunctionType": 4, "Domain": [0, 1, 0, 1], "Range": [0, 1, 0, 1, 0, 1]},
                    b"{add 2 div dup dup}")
    info, _ = parsed(sampled_function({1: radial}, radial, lambda rgb: rgb))
    assert info["Size"] == [SAMPLED_GRID, SAMPLED_GRID]


def test_unreadable_functions_give_none():
    assert sampled_function({}, {"FunctionType": 9}, lambda rgb: rgb) is None
