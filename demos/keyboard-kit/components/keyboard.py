"""The keyboard: keycaps on a quarter-unit ``Grid`` read from a layout file, in a rounded case with a badge."""

import csv
from collections.abc import Callable
from pathlib import Path

import svgwriter as svg

DATA = Path("assets/data")
LAYOUTS = {"60%": "60.csv", "65%": "65.csv", "75%": "75.csv", "TKL": "tkl.csv", "full-size": "full.csv",
           "numpad": "numpad.csv", "ortholinear": "ortho.csv"}
"""Layout name to its ANSI file in ``assets/data``: one line per key with its row, legends, size in key units
(width and height) and kind (``alpha``, ``mod``, ``space``, or ``gap`` for an empty stretch)."""
QUARTERS = 4
"""Grid columns per key unit, so 1.25u, 1.5u, 1.75u and 2.25u keys land on whole columns."""
HIGHLIGHTS = {"none": frozenset(), "WASD": frozenset("WASD"), "arrows": frozenset("↑←↓→"),
              "home row": frozenset("ASDFJKL;"), "modifiers": frozenset({"CTRL", "WIN", "ALT", "FN", "MENU", "SHIFT"})}
"""Keys (upper-cased legends) each highlight choice paints in the accent colour, on top of ``ALWAYS_ACCENT``."""
ALWAYS_ACCENT = frozenset({"ESC", "ENTER"})


def read_layout(name: str, *, iso: bool = False) -> list[dict[str, str]]:
    """The keys of layout *name*, in reading order, turned into its ISO variant when *iso* is set."""
    with (DATA / LAYOUTS[name]).open(encoding="utf-8") as file:
        keys = list(csv.DictReader(file))
    return to_iso(keys) if iso else keys


def to_iso(keys: list[dict[str, str]]) -> list[dict[str, str]]:
    """The ISO variant of an ANSI layout: a two-row Enter, a ``#`` key beside it and a short left Shift.

    The 1.5u backslash becomes the top of a 1.5u Enter two rows tall, the 2.25u Enter row gains ``#`` and
    gives Caps a quarter unit, and the left 2.25u Shift splits into 1.25u Shift and a backslash. Layouts
    without those keys (the numpad, the ortholinear grid) come back unchanged.
    """
    def find(label: str, width: str) -> dict[str, str] | None:
        return next((key for key in keys if key["label"] == label and key["width"] == width), None)

    slash, enter, caps, shift = find("\\", "1.5"), find("Enter", "2.25"), find("Caps", "1.75"), find("Shift", "2.25")
    if None in (slash, enter, caps, shift):
        return keys
    out = []
    for key in keys:
        if key is slash:
            out.append({**key, "label": "Enter", "shift": "", "height": "2", "kind": "mod"})
        elif key is caps:
            out.append({**key, "width": "1.5"})
        elif key is enter:
            out.append({**key, "label": "#", "shift": "~", "width": "1", "kind": "alpha"})
        elif key is shift:
            out += [{**key, "width": "1.25"}, {**key, "label": "\\", "shift": "|", "width": "1", "kind": "alpha"}]
        else:
            out.append(key)
    return out


def keyboard(layout: str, make_key: Callable[[dict[str, str]], svg.Element], *, unit: float, gap: float,
             iso: bool = False) -> tuple[svg.Grid, dict[str, list[svg.Element]]]:
    """The key grid for *layout*, and its keys by legend (so animations can press them).

    Each key spans ``width × 4`` quarter columns and ``height`` rows; ``Grid`` places them left to right,
    skipping the cells a taller key already covers, and a ``gap`` line is a ``Spacer``, so the layout file
    needs no coordinates.
    """
    keys = read_layout(layout, iso=iso)
    columns = round(max(sum(float(key["width"]) for key in keys if key["row"] == row)
                        for row in {key["row"] for key in keys}) * QUARTERS)
    quarter = (unit - gap * QUARTERS) / QUARTERS    # a 1u key covers 4 quarters and 3 gaps, so its pitch is unit
    grid = svg.Grid(columns=[quarter] * columns, gap=gap, measure="geometry")
    found: dict[str, list[svg.Element]] = {}
    for key in keys:
        cell = grid.append(svg.Spacer() if key["kind"] == "gap" else make_key(key))
        grid.span(cell, columns=round(float(key["width"]) * QUARTERS), rows=int(key["height"]))
        if key["kind"] != "gap":
            found.setdefault(key["label"].upper(), []).append(cell)
    return grid, found


def case(keys: svg.Element, badge: svg.Element, *, padding: float, radius: float,
         glow: svg.Color | None = None) -> svg.VStack:
    """The case: the badge strip above the key well, on a rounded body with a darker rim.

    A *glow* colour lights the well from below the keys, as a backlight would.
    """
    plate = svg.rect(0, 0, 1, 1, rx=radius * 0.4).as_role("plate")
    if glow is not None:
        plate.fill = glow.mix(svg.Color.parse("black"), 0.35)
        plate.filter = svg.filters.glow(padding * 0.6, color=glow, opacity=0.7)
    well = svg.VStack(keys, padding=padding * 0.35, background=plate, measure="geometry")
    body = svg.VStack(badge, well, gap=padding * 0.5, padding=padding, align="stretch", measure="geometry",
                      background=svg.rect(0, 0, 1, 1, rx=radius).as_role("case"))
    return svg.VStack(body, padding=(0, 0, padding * 0.25, 0), measure="geometry",
                      background=svg.rect(0, 0, 1, 1, rx=radius).as_role("case_edge"))


def badge(brand: str, *, size: float, font: str, lights: tuple[svg.Color, svg.Color]) -> svg.HStack:
    """The strip above the keys: the brand on a small plate at the left, three status lights at the right.

    *lights* is the lit and the unlit colour: the first light is on.
    """
    name = svg.text(brand, font_family=font, font_weight=700, font_size=size, letter_spacing=size * 0.08)
    plate = svg.HStack(name.as_role("badge_ink"), padding=(size * 0.3, size * 0.7),
                       background=svg.rect(0, 0, 1, 1, rx=size * 0.5).as_role("badge"))
    on, off = lights
    dots = svg.HStack(*(svg.circle(0, 0, size * 0.22, fill=on if i == 0 else off) for i in range(3)),
                      gap=size * 0.5, align="center")
    return svg.HStack(plate, svg.Spacer(), dots, align="center")
