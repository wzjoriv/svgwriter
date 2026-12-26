"""The Tideline app's screens: today's habits and the insights, drawn from a theme and the beta numbers."""

import vecscript as vs

from .beta import beta

SCREEN = (360, 760)
ICONS = {"Water": "nature.water", "Walk": "travel.walk", "Read": "education.book_open", "Stretch": "ui.heart"}
TABS = {"today": "ui.home", "insights": "data.bar_chart", "reminders": "ui.bell", "settings": "ui.settings"}
DONE = ("Water", "Walk", "Read")


def app_screen(theme: vs.Theme, view: str = "today") -> vs.VStack:
    """One screen of the app, the size of a phone's screen, colored by *theme*.

    Parameters
    ----------
    theme : Theme
        The brand theme.
    view : {"today", "insights"}, optional
        Today's habits with their streaks, or the insights: the longest streak and a chart of all of them.
        Defaults to ``"today"``.

    Returns
    -------
    VStack
        The screen, with room at the top and bottom for a phone's status bar and home indicator.
    """
    palette = theme.palette
    title = "Today" if view == "today" else "Insights"
    header = vs.VStack(vs.text("Good morning", font_size=15, fill=palette.muted),
                       vs.text(title, font_size=32, font_weight="bold", fill=palette.ink), gap=8)
    body = _today(theme) if view == "today" else _insights(theme)
    tabs = vs.HStack(width="100%", justify="space_between")
    for name, icon in TABS.items():
        color = palette.primary if name == view else palette.muted
        tabs.add(vs.icon(icon, size=26, color=color))
    return vs.VStack(header, body, vs.Spacer(), tabs, width=SCREEN[0], height=SCREEN[1], padding=(70, 28, 40, 28),
                     gap=22, fill=palette.background)


def _today(theme: vs.Theme) -> vs.VStack:
    palette = theme.palette
    habits = beta().habits
    progress = vs.VStack(vs.text(f"{len(DONE)} of {len(habits)} habits done", font_size=17, font_weight="bold",
                                 fill=palette.on_primary),
                         _bar(len(DONE) / len(habits), palette.on_primary), padding=18, gap=12, width="100%",
                         fill=palette.primary, corner_radius=18)
    column = vs.VStack(progress, gap=12, width="100%")
    for name, days in habits.items():
        column.add(_habit(theme, name, days))
    return column


def _habit(theme: vs.Theme, name: str, days: int) -> vs.HStack:
    palette = theme.palette
    badge = vs.Overlay(vs.icon(ICONS[name], size=22, color=palette.primary), padding=9,
                       fill=palette.primary.tint(0.85), corner_radius=12)
    label = vs.VStack(vs.text(name, font_size=16, font_weight="bold", fill=palette.ink),
                      vs.text(f"{days}-day streak", font_size=13, fill=palette.muted), gap=6)
    done = name in DONE
    check = vs.Overlay(vs.icon("ui.check", size=16, color=palette.on_accent if done else palette.border), padding=5,
                       fill=palette.accent if done else "white", stroke=palette.border, corner_radius=13)
    return vs.HStack(badge, label, vs.Spacer(), check, width="100%", padding=12, gap=14, align="center", fill="white",
                     corner_radius=16)


def _insights(theme: vs.Theme) -> vs.VStack:
    palette = theme.palette
    habits = beta().habits
    best = max(habits, key=habits.__getitem__)
    streak = vs.VStack(vs.text("Longest streak", font_size=14, fill=palette.on_primary),
                       vs.text(f"{habits[best]} days", font_size=40, font_weight="bold", fill=palette.on_primary),
                       vs.text(best, font_size=14, fill=palette.on_primary), padding=18, gap=8, width="100%",
                       fill=palette.primary, corner_radius=18)
    chart = vs.charts.Bar(habits, highlight=best, values=True, width=264, height=220)
    card = vs.VStack(vs.text("Streaks by habit", font_size=16, font_weight="bold", fill=palette.ink), chart,
                     padding=16, gap=12, width="100%", fill="white", corner_radius=18)
    return vs.VStack(streak, card, gap=14, width="100%")


def _bar(share: float, color: vs.Color, width: float = 268, height: float = 8) -> vs.Group:
    track = vs.rect(width=width, height=height, rx=height / 2, fill=color, opacity=0.3)
    done = vs.rect(width=width * share, height=height, rx=height / 2, fill=color)
    done.align(track, "center_left")
    return vs.group(track, done)
