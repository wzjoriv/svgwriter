"""The title: one line, each word wearing its own effect, with the tagline under it."""

import svgwriter as svg


def title(text: str, *, first: str, second: str, tagline: str) -> svg.VStack:
    """*text* with *first* on its first word and *second* on the rest, above *tagline*."""
    line = svg.text(text, letter_spacing=4, text_anchor="middle").as_role("title")
    heading = svg.Group(line)
    head, _, rest = text.partition(" ")
    line[0:len(head)].effect(first)
    if rest:
        line[len(head) + 1:len(text)].effect(second)
    caption = svg.text(tagline, text_anchor="middle").as_role("tagline")
    return svg.VStack(heading, caption, gap=14, align="center", sizing="geometry")
