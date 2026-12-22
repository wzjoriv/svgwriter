"""Make the bundled font: DejaVu Sans regular and bold cut down to Latin, Greek and common symbols.

The source files are matplotlib's copies of DejaVu Sans (any DejaVu Sans release works). The subset keeps
kerning, ligatures and mark positioning and drops hinting, so the two faces stay a few hundred KB.
"""

from __future__ import annotations

import shutil
from pathlib import Path

__all__ = ["FACES", "TARGET", "build", "source_folder"]

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "svgwriter" / "_internal" / "_typography" / "fonts"
FACES = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
LICENSE = "LICENSE_DEJAVU"
RANGES = {
    "Basic Latin": (0x0020, 0x007E),
    "Latin-1 Supplement, Latin Extended-A": (0x00A0, 0x017F),
    "florin": (0x0192, 0x0192),
    "Romanian comma-below letters": (0x0218, 0x021B),
    "spacing accents": (0x02C6, 0x02DD),
    "combining marks": (0x0300, 0x036F),
    "Greek": (0x0370, 0x03FF),
    "Latin Extended Additional": (0x1E00, 0x1EFF),
    "general punctuation: dashes, quotes, bullet, ellipsis, spaces": (0x2000, 0x206F),
    "superscripts and subscripts": (0x2070, 0x209F),
    "currency": (0x20A0, 0x20C0),
    "letterlike symbols": (0x2100, 0x214F),
    "arrows": (0x2190, 0x21FF),
    "mathematical operators": (0x2200, 0x22FF),
    "diameter": (0x2300, 0x2300),
    "geometric shapes": (0x25A0, 0x25FF),
    "stars": (0x2605, 0x2606),
    "ballot boxes": (0x2610, 0x2612),
    "check and cross marks": (0x2713, 0x2717),
    "Latin ligatures": (0xFB00, 0xFB06),
    "replacement character": (0xFFFD, 0xFFFD),
}
"""Code point ranges kept, by what they hold."""
FEATURES = ("kern", "liga", "ccmp", "mark", "mkmk", "locl")
DROPPED_TABLES = ("MATH", "FFTM", "kern")


def source_folder() -> Path:
    """matplotlib's folder of DejaVu fonts."""
    import matplotlib

    return Path(matplotlib.get_data_path()) / "fonts" / "ttf"


def build(source: Path, target: Path = TARGET) -> list[Path]:
    """Subset each face in *source* into *target* and copy the license; the written files."""
    from fontTools import subset

    options = subset.Options()
    options.layout_features = list(FEATURES)
    options.hinting = False
    options.drop_tables += list(DROPPED_TABLES)
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    unicodes = [code for start, end in RANGES.values() for code in range(start, end + 1)]
    target.mkdir(parents=True, exist_ok=True)
    written = []
    for name in FACES:
        font = subset.load_font(str(source / name), options)
        subsetter = subset.Subsetter(options)
        subsetter.populate(unicodes=unicodes)
        subsetter.subset(font)
        subset.save_font(font, str(target / name), options)
        written.append(target / name)
    shutil.copyfile(source / LICENSE, target / LICENSE)
    return [*written, target / LICENSE]
