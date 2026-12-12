from __future__ import annotations

import zlib

import pytest

from svgwriter.formats.export._vector._pdf_masks import gray_masks
from svgwriter.formats.export._vector._pdf_objects import Name, Ref, Stream


def body_of(data: bytes) -> bytes:
    start = data.index(b"stream\n") + 7
    return zlib.decompress(data[start:data.rindex(b"\nendstream")])


def test_colours_become_gray_of_the_same_luminosity():
    form = Stream({"Subtype": Name("Form"), "Group": {"S": Name("Transparency"), "CS": Name("DeviceRGB")}},
                  b"/DeviceRGB cs 1 0 0 sc 0 0 1 rg 0 1 0 RG")
    data = gray_masks({3: form}, {3}, lambda body: Ref(9))[3]
    assert b"/CS /DeviceGray" in data
    assert body_of(data) == b"/DeviceGray cs 0.3 sc 0.11 g 0.59 G"


def test_images_become_gray():
    pixels = bytes([255, 0, 0, 0, 0, 255])
    image = Stream({"Subtype": Name("Image"), "Width": 2, "Height": 1, "BitsPerComponent": 8,
                    "ColorSpace": Name("DeviceRGB")}, pixels)
    data = gray_masks({5: image}, {5}, lambda body: Ref(9))[5]
    assert b"/ColorSpace /DeviceGray" in data and body_of(data) == bytes([76, 28])


def test_shadings_keep_their_blend():
    shading = {"ShadingType": 2, "ColorSpace": Name("DeviceRGB"),
               "Function": {"FunctionType": 2, "Domain": [0, 1], "C0": [1, 1, 1], "C1": [0, 0, 1], "N": 1}}
    data = gray_masks({7: shading}, {7}, lambda body: Ref(9))[7]
    assert b"/ColorSpace /DeviceGray" in data and b"/C1 [0.11]" in data


def test_programs_are_sampled_into_a_new_object():
    program = Stream({"FunctionType": 4, "Domain": [0, 1], "Range": [0, 1, 0, 1, 0, 1]}, b"{dup dup}")
    shading = {"ShadingType": 2, "ColorSpace": Name("DeviceRGB"), "Function": Ref(2)}
    added: list[bytes] = []

    def add(body: bytes) -> Ref:
        added.append(body)
        return Ref(9)

    data = gray_masks({2: program, 7: shading}, {7}, add)[7]
    assert b"/Function 9 0 R" in data and b"/FunctionType 0" in added[0]


@pytest.mark.parametrize("value", [Stream({"Subtype": "Form"}, b"0.5 g"), {"Type": "Group"}])
def test_gray_content_is_left_alone(value):
    assert gray_masks({1: value}, {1}, lambda body: Ref(9)) == {}
