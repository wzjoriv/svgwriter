"""A strip of numbers beside a small chart of weekly drawings."""

import vecscript as vs

NUMBERS = (("12k", "teams drawing"), ("3.4M", "pictures a month"), ("99.9%", "uptime"))
WEEKLY = {"W1": 8, "W2": 11, "W3": 10, "W4": 15, "W5": 14, "W6": 19, "W7": 23}


def stats(*, width: float) -> vs.HStack:
    """The numbers in a column and the chart next to it, in one panel *width* wide."""
    figures = [vs.VStack(vs.text(number, font_size=40, font_weight="bold").as_role("stat"),
                          vs.text(label, font_size=16).as_role("caption"), gap=2) for number, label in NUMBERS]
    chart = vs.charts.Area(WEEKLY, width=420, height=170, ticks=3)
    caption = vs.text("Pictures drawn each week, in thousands", font_size=15).as_role("caption")
    return vs.HStack(vs.VStack(*figures, gap=22), vs.Spacer(), vs.VStack(caption, chart, gap=10),
                      width=width, padding=(36, 48), align="center", corner_radius=24, fill="panel")
