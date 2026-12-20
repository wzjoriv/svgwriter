"""``flip``: show and hide in turn, for the frames of a pixel sprite."""

import svgwriter as svg


@svg.registry.animation
def flip(motion: svg.types.Motion, *, frame: int = 0, frames: int = 2, duration: float = 1.0) -> svg.types.Motion:
    """Show only during slot *frame* of *frames*, the cycle of all frames lasting *duration* seconds."""
    values = ";".join("1" if slot == frame else "0" for slot in range(frames))
    motion.element.add(svg.Animate(attribute_name="opacity", values=values, dur=duration, calc_mode="discrete",
                                   repeat_count="indefinite"))
    return motion
