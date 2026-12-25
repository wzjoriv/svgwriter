"""``deal``: slide in from above and fade in, once."""

import vecscript as vs


@vs.registry.animation
def deal(motion: vs.types.Motion, *, drop: float = 40, duration: float = 0.8, begin: float = 0) -> vs.types.Motion:
    """Fall *drop* units into place over *duration* seconds while fading in, and stay there."""
    motion.slide_in("top", duration, distance=drop, begin=begin, ease="ease-out")
    return motion.fade_in(duration, begin=begin)
