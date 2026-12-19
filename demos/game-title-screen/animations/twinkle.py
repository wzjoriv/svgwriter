"""``twinkle``: dim and brighten, again and again."""

import svgwriter as svg


@svg.registry.animation
def twinkle(motion: svg.types.Motion, *, low: float = 0.3, duration: float = 2.5, begin: float = 0) -> svg.types.Motion:
    """Fade to *low* opacity and back over *duration* seconds, forever."""
    motion.element.append(svg.Animate(attribute_name="opacity", values=f"1;{low:g};1", dur=duration, begin=begin,
                                      repeat_count="indefinite"))
    return motion
