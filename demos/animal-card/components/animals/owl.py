"""The owl: an egg-shaped body with ear tufts, big round eyes and a speckled belly."""

import vecscript as vs

from ._colors import INK, WHITE
from ._parts import arc, pair, shade


def draw(doc: vs.Group) -> None:
    """Draw an owl: an egg-shaped body with ear tufts, folded wings, a pale belly, big eyes, a beak and feet."""
    brown, wing_brown, belly_tan, disc_tan, beak_amber = "#a16207", "#854d0e", "#fde68a", "#fef3c7", "#f59e0b"
    body = vs.ellipse(60, 66, 38, 44)
    tuft = vs.polygon([body.at(0.63), body.at(0.64) + (-body.rx * 0.1, -body.ry * 0.38), body.at(0.7)])
    owl = body | pair(tuft.round_corners(1.5), body)
    wing = body & vs.ellipse(body.center_left + (-body.rx * 0.1, body.ry * 0.2), body.rx * 0.45, body.ry * 0.6)
    belly = body & vs.ellipse(body.bottom_center + (0, -body.ry * 0.38), body.rx * 0.6, body.ry * 0.58)
    marks = [belly.bbox.top_center + (dx, dy) for dx, dy in ((-8, 14), (8, 14), (-14, 26), (0, 26), (14, 26),
                                                             (-8, 38), (8, 38))]
    speckles = vs.group(*(arc(vs.circle(mark, 4), 0.1, 0.4, beak_amber, 2) for mark in marks))
    disc = vs.circle(body.center + (-body.rx * 0.4, -body.ry * 0.36), body.rx * 0.42)
    eye = vs.circle(disc.center, disc.r * 0.62)
    pupil = vs.circle(eye.center + (eye.r * 0.15, eye.r * 0.12), eye.r * 0.55)
    beak = vs.polygon([(-6, 0), (6, 0), (0, 11)]).round_corners(2).place(
        body.center + (0, -body.ry * 0.32), at="top_center")
    foot = vs.ellipse(body.bottom_center + (-body.rx * 0.3, 0), 7, 4)
    doc.add(vs.path(pair(foot, body), fill=beak_amber), vs.path(owl, fill=brown),
            vs.path(pair(wing, body), fill=wing_brown), shade(owl, fill=wing_brown, fill_opacity=0.35),
            vs.path(belly, fill=belly_tan), speckles,
            vs.path(pair(disc, body), fill=disc_tan), vs.path(pair(eye, body), fill=WHITE),
            vs.path(pair(pupil, body), fill=INK), beak.update(fill=beak_amber))
