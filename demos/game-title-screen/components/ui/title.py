"""The title: one line, each word wearing its own effect, with the tagline under it."""

import vecscript as vs


def title(text: str, *, first: str, second: str, tagline: str) -> vs.VStack:
    """*text* with *first* on its first word and *second* on the rest, above *tagline*."""
    line = vs.text(text, letter_spacing=4, text_anchor="middle").as_role("title")
    heading = vs.Group(line)
    head, _, rest = text.partition(" ")
    line[0:len(head)].effect(first)
    if rest:
        line[len(head) + 1:len(text)].effect(second)
    caption = vs.text(tagline, text_anchor="middle").as_role("tagline")
    return vs.VStack(heading, caption, gap=14, align="center", sizing="geometry")
