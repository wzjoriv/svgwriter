"""The "Press start" prompt: bold capitals that blink, lit at the start of every beat."""

import svgwriter as svg

BEAT = 1.0     # seconds per blink, so the prompt is fully lit on every whole second


def prompt(text: str = "PRESS START") -> svg.Text:
    """The prompt, lit for the first half of each beat, then dimming to a glimmer and back."""
    label = svg.text(text, letter_spacing=6, text_anchor="middle").as_role("prompt")
    label.animate.twinkle(low=0.1, duration=BEAT, hold=0.5)
    return label
