"""The hero: a pixel knight holding a banner, idling with a fluttering plume and a waving banner."""

import svgwriter as svg

from ..pixels import sprite

CELL = 4                 # units per sprite pixel
FLUTTER = 0.5            # seconds for one plume-and-banner cycle

BODY = (
    "..............G........",
    "..............W........",
    "....K..K......W........",
    "...KKKKKKK....W........",
    "..KHSSSSSSK...W........",
    "..KHSSSSSsK...W........",
    "..KSSSKKKKK...W........",
    "..KSSSSSSsK...W........",
    "...KSSSSsK....W........",
    "..cKKKKKKKK...W........",
    ".cCKHSSSSsKK..W........",
    ".cCKHSGGSsKSK.W........",
    "cCCKHGGGGsKSSKW........",
    "cCCKSSGGSsKKSSS........",
    "cCCKKKKKKKK.KKW........",
    "cCCKGGGGGGK...W........",
    "cCcKSSSSSsK...W........",
    ".cCKSSKKSsK...W........",
    ".ccKSsK.KSsK..W........",
    "..cKSsK.KSsK..W........",
    "...KSsK.KSsK..W........",
    "...KKKK.KKKKK.W........",
    "..KKKKK.KKKKKKW........",
)

FRAMES = (
    (
        "......PP...............",
        ".....PPp.......BBBBBBBB",
        ".....Pp........BBBEBBBB",
        "...............BBEEEBBb",
        "...............BBBEBBBb",
        "...............BBBEBBbb",
        "...............BBBBBBbb",
        "...............BBB.BBB.",
        "...............Bb...Bb.",
    ),
    (
        ".....PP................",
        "....PPp........BBBBBBB.",
        ".....Pp........BBBEBBBB",
        "...............BBEEEBBB",
        "...............BBBEBBBb",
        "...............BBBEBBbb",
        "...............BBBBBbbb",
        "...............BB.BBBb.",
        "...............b...Bbb.",
    ),
)

ARMOR = {"K": "#1b1626", "H": "#f2f5fa", "S": "#b9c3d3", "s": "#75819a", "G": "#f2c14e", "W": "#8a5a2b",
         "C": "#3f4fa3", "c": "#2b3672", "P": "#e0505c", "p": "#9c2a3c"}


def knight(banner: str = "#c0392b") -> svg.Group:
    """The knight with a *banner* of that color, its plume and banner flipping between two frames."""
    cloth = svg.Color(banner)
    palette = {**ARMOR, "B": cloth.hex, "b": cloth.darken(0.25).hex, "E": ARMOR["G"]}
    hero = svg.Group(sprite(BODY, palette, cell=CELL))
    for index, rows in enumerate(FRAMES):
        frame = svg.Group(sprite(rows, palette, cell=CELL))
        frame.animate.flip(frame=index, frames=len(FRAMES), duration=FLUTTER * len(FRAMES))
        hero += frame
    return hero
