"""
Constants of the codecs: PNM, GIF, APNG, BMP and TIFF layouts and limits, and the WebM and MP4 containers.
"""

from __future__ import annotations

import re
from typing import Final

import numpy as np

from .._magic import BMP_MAGIC

__all__ = [
    "APNG_BLEND_SOURCE",
    "APNG_DELAY_DENOMINATOR",
    "APNG_DISPOSE_NONE",
    "BMP_BITS_PER_PIXEL",
    "BMP_BI_BITFIELDS",
    "BMP_FILE_HEADER_SIZE",
    "BMP_LCS_SRGB",
    "BMP_MAGIC",
    "BMP_MASKS",
    "BMP_PIXELS_PER_METER",
    "BMP_RESOLUTION_OFFSET",
    "EXIF_PREFIX",
    "EXIF_TAGS",
    "INCHES_PER_METER",
    "JFIF_DENSITY",
    "JFIF_PREFIX",
    "PNG_PHYS",
    "PNG_PHYS_METER",
    "PNG_TEXT_CHUNKS",
    "PNG_TEXT_KEYS",
    "BMP_V4_HEADER_SIZE",
    "AVC_SAMPLE_ENTRY",
    "MP4_BRANDS",
    "MP4_DEPTH",
    "MP4_LANGUAGE_UNDETERMINED",
    "MP4_MATRIX",
    "MP4_MEDIA_TIMESCALE",
    "MP4_MOVIE_TIMESCALE",
    "MP4_RESOLUTION",
    "MP4_TRACK_FLAGS",
    "MP4_UINT32_MAX",
    "VP9_SAMPLE_ENTRY",
    "VPCC_CHROMA_420",
    "MP4_AVC_ENTRIES",
    "MP4_VIDEO_HANDLER",
    "MP4_VISUAL_ENTRY",
    "MP4_VP9_ENTRIES",
    "VP9_DEEP_PROFILES",
    "VP9_FRAME_MARKER",
    "WEBM_AVC_CODEC",
    "WEBM_DEFAULT_TIMESCALE",
    "WEBM_LACING",
    "WEBM_TOP_LEVEL",
    "WEBM_VIDEO_TRACK",
    "WEBM_BLOCK_TIME_MAX",
    "WEBM_CODECS",
    "WEBM_DOC_READ_VERSION",
    "WEBM_DOC_VERSION",
    "WEBM_IDS",
    "WEBM_KEY_FLAG",
    "WEBM_POSITION_WIDTH",
    "WEBM_TIMESCALE",
    "WEBM_TRACK",
    "WRITING_APP",
    "GIF_APPLICATION",
    "GIF_APPLICATION_SIZE",
    "GIF_BLOCK_SIZE",
    "GIF_CENTISECONDS",
    "GIF_DISPOSE_BACKGROUND",
    "GIF_DISPOSE_NONE",
    "GIF_EXTENSION",
    "GIF_FLAG_TRANSPARENT",
    "GIF_GRAPHIC_CONTROL",
    "GIF_GRAPHIC_CONTROL_SIZE",
    "GIF_HEADER",
    "GIF_IMAGE_SEPARATOR",
    "GIF_LOOP_BLOCK_SIZE",
    "GIF_MAX_CODES",
    "GIF_MAX_CODE_SIZE",
    "GIF_MAX_COLORS",
    "GIF_MAX_DIMENSION",
    "GIF_MIN_CODE_SIZE",
    "GIF_MIN_PALETTE",
    "GIF_NETSCAPE",
    "GIF_OPAQUE_THRESHOLD",
    "GIF_PALETTE_FLAG",
    "GIF_TRAILER",
    "REC601_LUMA",
    "PNM_BINARY_FROM",
    "PNM_BITMAP",
    "PNM_COMMENT",
    "PNM_MAGIC",
    "PNM_WHITESPACE",
    "PNG_CHUNK_HEADER",
    "PNG_CRC_SIZE",
    "TIFF_ALPHA_UNASSOCIATED",
    "TIFF_COMPRESSION_DEFLATE",
    "TIFF_ENTRY",
    "TIFF_HEADER",
    "TIFF_INK_CMYK",
    "TIFF_INLINE",
    "TIFF_PHOTOMETRIC",
    "TIFF_PLANAR_CHUNKY",
    "TIFF_RESOLUTION_DENOMINATOR",
    "TIFF_TAGS",
    "TIFF_TYPES",
    "TIFF_UNIT_CENTIMETER",
    "TIFF_UNIT_INCH",
    "UINT16_MAX",
    "WHITE",
]

REC601_LUMA: Final = np.array([0.299, 0.587, 0.114], np.float64)
PNM_BINARY_FROM: Final = 4
PNM_BITMAP: Final = (1, 4)
PNM_COMMENT: Final = re.compile(rb"#[^\r\n]*")
PNM_MAGIC: Final = re.compile(rb"P[1-6]")
PNM_WHITESPACE: Final = b" \t\r\n\v\f"
UINT16_MAX: Final = 65535
WHITE: Final = (255, 255, 255)
GIF_APPLICATION: Final = 0xFF
GIF_APPLICATION_SIZE: Final = 11
GIF_BLOCK_SIZE: Final = 255
GIF_CENTISECONDS: Final = 100
GIF_DISPOSE_BACKGROUND: Final = 0x08
GIF_DISPOSE_NONE: Final = 0x04
GIF_EXTENSION: Final = 0x21
GIF_FLAG_TRANSPARENT: Final = 0x01
GIF_GRAPHIC_CONTROL: Final = 0xF9
GIF_GRAPHIC_CONTROL_SIZE: Final = 4
GIF_HEADER: Final = b"GIF89a"
GIF_IMAGE_SEPARATOR: Final = 0x2C
GIF_LOOP_BLOCK_SIZE: Final = 3
GIF_MAX_CODE_SIZE: Final = 12
GIF_MAX_CODES: Final = 1 << GIF_MAX_CODE_SIZE
GIF_MAX_COLORS: Final = 256
GIF_MAX_DIMENSION: Final = UINT16_MAX
GIF_MIN_CODE_SIZE: Final = 2
GIF_MIN_PALETTE: Final = 2
GIF_NETSCAPE: Final = b"NETSCAPE2.0"
GIF_OPAQUE_THRESHOLD: Final = 128
GIF_PALETTE_FLAG: Final = 0x80
GIF_TRAILER: Final = b"\x3b"
PNG_CHUNK_HEADER: Final = 8
"""Bytes before a PNG chunk's data: its length and its type."""
PNG_CRC_SIZE: Final = 4
APNG_DELAY_DENOMINATOR: Final = 1000
"""Frame delays are written in thousandths of a second."""
APNG_DISPOSE_NONE: Final = 0
APNG_BLEND_SOURCE: Final = 0
BMP_BI_BITFIELDS: Final = 3
BMP_BITS_PER_PIXEL: Final = 32
BMP_FILE_HEADER_SIZE: Final = 14
BMP_LCS_SRGB: Final = 0x73524742
BMP_MASKS: Final = (0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
BMP_PIXELS_PER_METER: Final = 2835
BMP_RESOLUTION_OFFSET: Final = 38
"""Where a BMP's pixels per meter, across then down, sit in the file."""
INCHES_PER_METER: Final = 1 / 0.0254
EXIF_PREFIX: Final = b"Exif\x00\x00"
EXIF_TAGS: Final = {"orientation": 0x0112, "x_resolution": 282, "y_resolution": 283, "resolution_unit": 296}
JFIF_PREFIX: Final = b"JFIF\x00"
JFIF_DENSITY: Final = 7
"""Where the density unit and the two densities start in a JFIF ``APP0`` body."""
PNG_PHYS: Final = b"pHYs"
PNG_PHYS_METER: Final = 1
PNG_TEXT_CHUNKS: Final = frozenset({b"tEXt", b"zTXt", b"iTXt"})
PNG_TEXT_KEYS: Final = {"Title": "title", "Description": "description"}
"""The PNG text keywords vecscript reads and writes, and the field each fills."""
BMP_V4_HEADER_SIZE: Final = 108

TIFF_HEADER: Final = b"II*" + bytes(1)
"""Little-endian byte order and the TIFF magic number; the first IFD offset follows."""
TIFF_ENTRY: Final = 12
TIFF_INLINE: Final = 4
"""Bytes of value an IFD entry holds itself; longer values go after the IFD."""
TIFF_TYPES: Final = {"ascii": (2, "B"), "short": (3, "H"), "long": (4, "I"), "rational": (5, "I"), "undefined": (7, "B")}
"""Field types by name: the TIFF type code and the ``struct`` format of one component."""
TIFF_TAGS: Final = {
    "width": 256, "height": 257, "bits": 258, "compression": 259, "photometric": 262, "name": 269, "description": 270,
    "strip_offsets": 273,
    "samples": 277, "rows_per_strip": 278, "strip_bytes": 279, "x_resolution": 282, "y_resolution": 283,
    "planar": 284, "resolution_unit": 296, "ink_set": 332, "extra_samples": 338, "icc": 34675,
}
TIFF_COMPRESSION_DEFLATE: Final = 8
TIFF_PHOTOMETRIC: Final = {"RGB": 2, "CMYK": 5}
TIFF_PLANAR_CHUNKY: Final = 1
TIFF_UNIT_INCH: Final = 2
TIFF_UNIT_CENTIMETER: Final = 3
TIFF_INK_CMYK: Final = 1
TIFF_ALPHA_UNASSOCIATED: Final = 2
TIFF_RESOLUTION_DENOMINATOR: Final = 1000

WRITING_APP: Final = __name__.split(".", 1)[0]
"""The application name video files record as their writer."""
WEBM_IDS: Final = {
    "EBML": 0x1A45DFA3, "EBMLVersion": 0x4286, "EBMLReadVersion": 0x42F7, "EBMLMaxIDLength": 0x42F2,
    "EBMLMaxSizeLength": 0x42F3, "DocType": 0x4282, "DocTypeVersion": 0x4287, "DocTypeReadVersion": 0x4285,
    "Segment": 0x18538067, "SeekHead": 0x114D9B74, "Seek": 0x4DBB, "SeekID": 0x53AB, "SeekPosition": 0x53AC,
    "Info": 0x1549A966, "TimestampScale": 0x2AD7B1, "Duration": 0x4489, "MuxingApp": 0x4D80, "WritingApp": 0x5741,
    "Tracks": 0x1654AE6B, "TrackEntry": 0xAE, "TrackNumber": 0xD7, "TrackUID": 0x73C5, "TrackType": 0x83,
    "FlagLacing": 0x9C, "DefaultDuration": 0x23E383, "MaxBlockAdditionID": 0x55EE, "CodecID": 0x86,
    "Video": 0xE0, "PixelWidth": 0xB0, "PixelHeight": 0xBA, "AlphaMode": 0x53C0,
    "Cues": 0x1C53BB6B, "CuePoint": 0xBB, "CueTime": 0xB3, "CueTrackPositions": 0xB7, "CueTrack": 0xF7,
    "CueClusterPosition": 0xF1,
    "Cluster": 0x1F43B675, "Timestamp": 0xE7, "SimpleBlock": 0xA3, "BlockGroup": 0xA0, "Block": 0xA1,
    "BlockAdditions": 0x75A1, "BlockMore": 0xA6, "BlockAddID": 0xEE, "BlockAdditional": 0xA5,
    "ReferenceBlock": 0xFB, "CodecPrivate": 0x63A2, "BlockDuration": 0x9B,
}
"""The Matroska element IDs a WebM file uses, with their marker bits, by element name."""
WEBM_TOP_LEVEL: Final = frozenset({0x114D9B74, 0x1549A966, 0x1654AE6B, 0x1C53BB6B, 0x1F43B675, 0x1254C367,
                                   0x1043A770, 0x1941A469})
"""The IDs of the elements directly in a Segment: one ends a cluster of unknown size (as live recordings write)."""
WEBM_VIDEO_TRACK: Final = 1
"""``TrackType`` of a video track."""
WEBM_LACING: Final = 0x06
"""The lacing bits of a block's flags; laced blocks hold several frames."""
WEBM_AVC_CODEC: Final = "V_MPEG4/ISO/AVC"
WEBM_DEFAULT_TIMESCALE: Final = 1_000_000
"""Nanoseconds per time unit when a file does not say: milliseconds."""
MP4_VIDEO_HANDLER: Final = b"vide"
MP4_VISUAL_ENTRY: Final = 78
"""Bytes of a visual sample entry before its child boxes; width and height are at 24 and 26."""
MP4_AVC_ENTRIES: Final = frozenset({b"avc1", b"avc3"})
MP4_VP9_ENTRIES: Final = frozenset({b"vp09"})
VP9_FRAME_MARKER: Final = 0b10
"""The two bits a VP9 frame header starts with."""
VP9_DEEP_PROFILES: Final = 2
"""VP9 profiles from this one up carry 10 or 12 bits per sample."""
WEBM_CODECS: Final = {"vp8": "V_VP8", "vp9": "V_VP9"}
WEBM_DOC_VERSION: Final = 4
WEBM_DOC_READ_VERSION: Final = 2
WEBM_TIMESCALE: Final = 1_000_000
"""Nanoseconds per WebM time unit: block times are in milliseconds."""
WEBM_TRACK: Final = 1
WEBM_KEY_FLAG: Final = 0x80
WEBM_BLOCK_TIME_MAX: Final = 32767
"""Milliseconds a block may start after its cluster (a signed 16-bit offset)."""
WEBM_POSITION_WIDTH: Final = 8
"""Bytes of every seek and cue position, so positions can be filled in without moving anything."""
MP4_BRANDS: Final = {"mp4": (b"isom", (b"isom", b"iso2", b"avc1", b"mp41")),
                     "m4v": (b"M4V ", (b"M4V ", b"M4A ", b"mp42", b"isom")),
                     "mov": (b"qt  ", (b"qt  ",))}
"""The major brand and the compatible brands of each MP4 family container."""
MP4_MOVIE_TIMESCALE: Final = 1000
MP4_MEDIA_TIMESCALE: Final = 90_000
"""Ticks a second of the video track: whole ticks for 24, 25, 30, 50 and 60 frames a second."""
MP4_TRACK_FLAGS: Final = 0x3
"""A track that is enabled and part of the presentation."""
MP4_MATRIX: Final = (0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000)
MP4_LANGUAGE_UNDETERMINED: Final = 0x55C4
"""ISO 639-2 ``und`` packed in three 5-bit letters."""
MP4_RESOLUTION: Final = 0x00480000
"""72 pixels per inch in 16.16 fixed point."""
MP4_DEPTH: Final = 0x0018
MP4_UINT32_MAX: Final = 0xFFFFFFFF
AVC_SAMPLE_ENTRY: Final = (b"avc1", b"avcC")
VP9_SAMPLE_ENTRY: Final = (b"vp09", b"vpcC")
VPCC_CHROMA_420: Final = 1
"""``chromaSubsampling`` of 4:2:0 with chroma between the luma samples, as WebCodecs encodes."""
