"""``twinkle``: dim and brighten, again and again."""

import svgwriter as svg


@svg.registry.animation
def twinkle(motion: svg.types.Motion, *, low: float = 0.3, duration: float = 2.5, begin: float = 0,
            hold: float = 0.0) -> svg.types.Motion:
    """Stay lit for the fraction *hold* of each *duration*-second beat, then fade to *low* opacity and back, forever."""
    middle = (1 + hold) / 2
    motion.element.add(svg.Animate(attribute_name="opacity", values=f"1;1;{low:g};1", key_times=f"0;{hold:g};{middle:g};1",
                                   dur=duration, begin=begin, repeat_count="indefinite"))
    return motion
