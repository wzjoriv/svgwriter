"""``scroll``: slide left by one period of a tiled layer, forever, so the layer seems to run past endlessly."""

import svgwriter as svg


@svg.registry.animation
def scroll(motion: svg.types.Motion, *, distance: float = 100.0, duration: float = 4.0) -> svg.types.Motion:
    """Move left by *distance* over *duration* seconds at a steady pace, then jump back and repeat."""
    return motion.translate(-distance, duration=duration, repeat="indefinite", freeze=False, ease="linear")
