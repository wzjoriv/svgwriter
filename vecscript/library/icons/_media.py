"""
The media icons: the player's controls, sound, recording, pictures and music.
"""

from __future__ import annotations

import math

from ...model.elements import Element, Rect
from ._constants import INK
from ._draw import dots, group, outline, shape, slashed, solid
from ._geometry import Arc, Segment, Straight, box, circle, path_data
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="media.play")
def play(*, filled: bool = False) -> dict[str, Element]:
    """A triangle pointing right."""
    return {"play": shape("M7.5 4.5L19 12L7.5 19.5Z", filled)}


@ICONS.register(name="media.pause")
def pause(*, filled: bool = False) -> dict[str, Element]:
    """Two upright bars."""
    bars = [Rect(6, 5, 4, 14, rx=1), Rect(14, 5, 4, 14, rx=1)]
    if filled:
        for bar in bars:
            bar.fill = INK
    return {"bars": group(*bars)}


@ICONS.register(name="media.stop")
def stop(*, filled: bool = False) -> dict[str, Element]:
    """A rounded square."""
    square = Rect(5.5, 5.5, 13, 13, rx=2)
    if filled:
        square.fill = INK
    return {"stop": square}


@ICONS.register(name="media.record")
def record() -> dict[str, Element]:
    """A solid dot in a ring."""
    return {"ring": outline(circle(12, 12, 9)), "dot": dots([(12, 12)], 4.5)}


@ICONS.register(name="media.skip_forward")
def skip_forward(*, filled: bool = False) -> dict[str, Element]:
    """A triangle pointing right against a bar: the next track."""
    return {"triangle": shape("M5.5 5L15.5 12L5.5 19Z", filled), "bar": outline("M19 5V19")}


@ICONS.register(name="media.skip_back")
def skip_back(*, filled: bool = False) -> dict[str, Element]:
    """A triangle pointing left against a bar: the previous track."""
    return {"triangle": shape("M18.5 5L8.5 12L18.5 19Z", filled), "bar": outline("M5 5V19")}


@ICONS.register(name="media.fast_forward")
def fast_forward(*, filled: bool = False) -> dict[str, Element]:
    """Two triangles pointing right."""
    return {"triangles": shape("M3 6L11.5 12L3 18ZM12.5 6L21 12L12.5 18Z", filled)}


@ICONS.register(name="media.rewind")
def rewind(*, filled: bool = False) -> dict[str, Element]:
    """Two triangles pointing left."""
    return {"triangles": shape("M21 6L12.5 12L21 18ZM11.5 6L3 12L11.5 18Z", filled)}


@ICONS.register(name="media.shuffle")
def shuffle() -> dict[str, Element]:
    """Two crossing paths ending in arrows: play in a random order."""
    return {"paths": outline("M3.5 7H6.5c4.75 0 6.25 10 11 10H20.5M3.5 17H6.5c1.6 0 2.75-1.15 3.65-2.75"
                             "M13.85 9.75C14.75 8.15 15.9 7 17.5 7H20.5"),
            "heads": outline("M17.5 4L20.5 7L17.5 10M17.5 14L20.5 17L17.5 20")}


@ICONS.register(name="media.repeat")
def repeat() -> dict[str, Element]:
    """A loop of two arrows: play again."""
    return {"loop": outline("M4 11.5V10.5a4 4 0 0 1 4-4H20M20 12.5V13.5a4 4 0 0 1-4 4H4"),
            "heads": outline("M17 3.5L20 6.5L17 9.5M7 20.5L4 17.5L7 14.5")}


SPEAKER = "M3.5 10a1 1 0 0 1 1-1H7.5L12 5V19L7.5 15H4.5a1 1 0 0 1-1-1Z"
"""A loudspeaker pointing right."""


def _waves(*radii: float) -> str:
    """Arcs of sound spreading right from the speaker."""
    arcs: list[Segment] = []
    for radius in radii:
        spread = math.radians(45 if radius < 6 else 50)
        arcs.append(Arc(12.5, 12, radius, -spread, spread))
    return path_data(arcs)


@ICONS.register(name="media.volume")
def volume(*, filled: bool = False) -> dict[str, Element]:
    """A speaker with two waves of sound: loud."""
    return {"speaker": shape(SPEAKER, filled), "waves": outline(_waves(3.75, 7.75))}


@ICONS.register(name="media.volume_low")
def volume_low(*, filled: bool = False) -> dict[str, Element]:
    """A speaker with one wave of sound: quiet."""
    return {"speaker": shape(SPEAKER, filled), "waves": outline(_waves(3.75))}


@ICONS.register(name="media.mute")
def mute(*, filled: bool = False) -> dict[str, Element]:
    """A speaker with a cross: no sound."""
    return {"speaker": shape(SPEAKER, filled), "cross": outline("M15.5 9.5L20.5 14.5M20.5 9.5L15.5 14.5")}


CAPSULE = box(9, 3, 6, 11, 3)
"""The microphone's head."""
STAND = [Arc(12, 11, 6.5, math.pi, 0.0), Straight(12, 17.5, 12, 21)]


@ICONS.register(name="media.mic")
def mic(*, filled: bool = False) -> dict[str, Element]:
    """A microphone on its stand."""
    return {"head": shape(CAPSULE, filled), "stand": outline("M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21")}


@ICONS.register(name="media.mic_off")
def mic_off() -> dict[str, Element]:
    """A microphone struck through: muted."""
    return slashed("mic", CAPSULE, STAND)


@ICONS.register(name="media.camera")
def camera(*, filled: bool = False) -> dict[str, Element]:
    """A camera with a round lens."""
    body = "M3.5 8.5a2 2 0 0 1 2-2H8L9.5 4H14.5L16 6.5H18.5a2 2 0 0 1 2 2V17.5a2 2 0 0 1-2 2H5.5a2 2 0 0 1-2-2Z"
    lens = "M15.75 13a3.75 3.75 0 1 1-7.5 0a3.75 3.75 0 1 1 7.5 0Z"
    if filled:
        return {"camera": solid(body, lens)}
    return {"body": outline(body), "lens": outline(lens)}


@ICONS.register(name="media.video")
def video(*, filled: bool = False) -> dict[str, Element]:
    """A film camera: a box with its lens hood."""
    return {"body": shape(box(2.5, 6, 13, 12, 2.5), filled), "lens": shape("M15.5 10L21.5 6.75V17.25L15.5 14Z", filled)}


@ICONS.register(name="media.image")
def image(*, filled: bool = False) -> dict[str, Element]:
    """A framed picture of the sun over two hills."""
    frame = box(3, 4, 18, 16, 2.5)
    hills = "M3 16.5L8 11.5L16.5 20M13.25 16.75L16 14L21 18.5"
    if filled:
        return {"picture": solid(frame, hills + "M15.5 8.5h0")}
    return {"frame": outline(frame), "hills": outline(hills), "sun": dots([(15.5, 8.5)], 1.75)}


@ICONS.register(name="media.film")
def film() -> dict[str, Element]:
    """A strip of film with sprocket frames down both sides."""
    return {"strip": outline(box(3.5, 3, 17, 18, 2.5)),
            "frames": outline("M8 3V21M16 3V21M3.5 8H8M3.5 12H20.5M3.5 16H8M16 8H20.5M16 16H20.5")}


@ICONS.register(name="media.music")
def music(*, filled: bool = False) -> dict[str, Element]:
    """Two notes joined by a beam."""
    return {"stems": outline("M9 17.5V5.5L20 3.5V15.5M9 9.5L20 7.5"),
            "heads": group(shape(circle(6.5, 17.5, 2.5), filled), shape(circle(17.5, 15.5, 2.5), filled))}


@ICONS.register(name="media.headphones")
def headphones(*, filled: bool = False) -> dict[str, Element]:
    """Headphones: a band over two ear cups."""
    return {"band": outline("M3.5 16V12a8.5 8.5 0 0 1 17 0V16"),
            "cups": group(shape(box(3.5, 13.5, 4.5, 7, 1.75), filled), shape(box(16, 13.5, 4.5, 7, 1.75), filled))}
