"""
Constants for ``svgwriter.library.scene3d.formats``: signatures, codes and limits of the 3D model files.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BINARY_PRIORITY",
    "DEFAULT_NAME",
    "GLB_BIN",
    "GLB_HEADER",
    "GLB_JSON",
    "GLB_MAGIC",
    "GLB_VERSION",
    "GLTF_ARRAY_BUFFER",
    "GLTF_COMPONENTS",
    "GLTF_ELEMENT_BUFFER",
    "GLTF_GENERATOR",
    "GLTF_SIZES",
    "GLTF_SUPPORTED_EXTENSIONS",
    "GLTF_TRIANGLES",
    "GLTF_TRIANGLE_FAN",
    "GLTF_TRIANGLE_STRIP",
    "GLTF_UNLIT",
    "GLTF_VERSION",
    "LINEAR_GAMMA",
    "LINEAR_KNEE",
    "LINEAR_OFFSET",
    "LINEAR_SLOPE",
    "LOOSE_PRIORITY",
    "OFF_HEADERS",
    "PLY_TYPES",
    "STL_COLOR_BITS",
    "STL_COLOR_MAGIC",
    "STL_HEADER",
    "STL_RECORD",
    "TEXT_PRIORITY",
]

BINARY_PRIORITY: Final = 100
"""Detection order of formats with a magic number: asked first."""
TEXT_PRIORITY: Final = 60
"""Detection order of text formats with a keyword header."""
LOOSE_PRIORITY: Final = -10
"""Detection order of formats found by their line shapes only (OBJ): asked last."""
DEFAULT_NAME: Final = "model"
"""File stem companion files are named after when none is given."""

GLB_MAGIC: Final = b"glTF"
"""The first four bytes of a binary glTF file."""
GLB_VERSION: Final = 2
"""The binary glTF container version written and read."""
GLB_HEADER: Final = 12
"""Bytes of the binary glTF header: magic, version and total length."""
GLB_JSON: Final = 0x4E4F534A
"""Chunk type of the JSON chunk of a binary glTF file."""
GLB_BIN: Final = 0x004E4942
"""Chunk type of the binary buffer chunk of a binary glTF file."""
GLTF_VERSION: Final = "2.0"
"""The glTF version written and read."""
GLTF_GENERATOR: Final = "svgwriter"
"""The generator glTF files name."""
GLTF_COMPONENTS: Final = {5120: "<i1", 5121: "<u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
"""numpy types of the glTF accessor component types."""
GLTF_SIZES: Final = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
"""Components per element of each glTF accessor type."""
GLTF_TRIANGLES: Final = 4
"""glTF primitive mode: separate triangles (the default)."""
GLTF_TRIANGLE_STRIP: Final = 5
"""glTF primitive mode: a triangle strip."""
GLTF_TRIANGLE_FAN: Final = 6
"""glTF primitive mode: a triangle fan."""
GLTF_ARRAY_BUFFER: Final = 34962
"""glTF buffer view target of vertex data."""
GLTF_ELEMENT_BUFFER: Final = 34963
"""glTF buffer view target of indices."""
GLTF_UNLIT: Final = "KHR_materials_unlit"
"""The glTF extension of materials that ignore light, read and written as :class:`Flat`."""
GLTF_SUPPORTED_EXTENSIONS: Final = frozenset({GLTF_UNLIT, "KHR_texture_transform", "KHR_materials_emissive_strength"})
"""Required glTF extensions a file may name and still be read (they change nothing the reader keeps)."""

LINEAR_KNEE: Final = 0.04045
"""sRGB value below which the sRGB curve is a straight line."""
LINEAR_SLOPE: Final = 12.92
"""Slope of the straight start of the sRGB curve."""
LINEAR_OFFSET: Final = 0.055
"""Offset of the power part of the sRGB curve."""
LINEAR_GAMMA: Final = 2.4
"""Exponent of the power part of the sRGB curve."""

STL_HEADER: Final = 80
"""Bytes of the free header of a binary STL file."""
STL_RECORD: Final = 50
"""Bytes of each triangle of a binary STL file: normal, three corners and two attribute bytes."""
STL_COLOR_BITS: Final = 5
"""Bits per channel of the color binary STL files keep in each triangle's attribute bytes."""
STL_COLOR_MAGIC: Final = b"COLOR="
"""Header mark of binary STL files whose triangle colors put red in the low bits."""

PLY_TYPES: Final = {"char": "i1", "uchar": "u1", "short": "i2", "ushort": "u2", "int": "i4", "uint": "u4",
                    "float": "f4", "double": "f8", "int8": "i1", "uint8": "u1", "int16": "i2", "uint16": "u2",
                    "int32": "i4", "uint32": "u4", "float32": "f4", "float64": "f8"}
"""numpy kinds of the PLY property types (byte order added from the header)."""

OFF_HEADERS: Final = ("OFF", "COFF", "NOFF", "CNOFF")
"""First keywords of OFF files: plain, with vertex colors, with normals, or both."""
