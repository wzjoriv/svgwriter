"""The menu: a pixel-bordered window of entries, the chosen one lit and pointed at by the blinking cursor."""

import vecscript as vs

from ..sprites import cursor

PADDING = (28, 18)      # space inside the window, across and down
BORDER = 3              # width of each of the two border rings
LABEL_SIZE = 22         # set here, not in the theme, so the window can measure the entries


def menu(labels: tuple[str, ...], *, selected: int = 0) -> vs.Group:
    """The window with one row per entry of *labels*; entry *selected* carries the cursor."""
    rows = []
    for index, label in enumerate(labels):
        marker = cursor() if index == selected else vs.rect(0, 0, 12, 21, opacity=0)
        entry = vs.text(label, font_size=LABEL_SIZE).as_role("menu_selected" if index == selected else "menu")
        row = vs.HStack(marker, entry, gap=12, align="center")
        row.interact.button()
        rows.append(row)
    entries = vs.VStack(*rows, gap=10)
    box = entries.bbox
    across, down = PADDING
    left, top = box.x - across, box.y - down
    width, height = box.width + 2 * across, box.height + 2 * down
    window = vs.Group(
        vs.rect(left, top, width, height).as_role("window_fill"),
        vs.rect(left + BORDER / 2, top + BORDER / 2, width - BORDER, height - BORDER, stroke_width=BORDER).as_role("window_outer"),
        vs.rect(left + 2.5 * BORDER, top + 2.5 * BORDER, width - 5 * BORDER, height - 5 * BORDER, stroke_width=BORDER - 1).as_role("window_inner"),
    )
    return vs.Group(window, entries)
