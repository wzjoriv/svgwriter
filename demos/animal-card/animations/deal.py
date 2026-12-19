"""``deal``: slide in from above and settle, once."""

import svgwriter as svg


@svg.registry.animation
def deal(motion: svg.types.Motion, *, drop: float = 40, duration: float = 0.8, begin: float = 0) -> svg.types.Motion:
    """Fall *drop* units into place over *duration* seconds while fading in, and stay there."""
    element = motion.element
    element.append(svg.AnimateTransform("translate", attribute_name="transform", additive="sum",
                                        values=f"0 {-drop:g};0 0", dur=duration, begin=begin, fill="freeze",
                                        ease="ease-out"))
    element.append(svg.Animate(attribute_name="opacity", values="0;1", dur=duration, begin=begin, fill="freeze"))
    return motion
