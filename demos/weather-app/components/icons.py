"""Weather icons from the built-in catalog, filled, each part colored by its theme role."""

import svgwriter as svg

ICONS = {"sunny": "weather.sun", "clear-night": "weather.moon", "partly": "weather.partly_cloudy",
         "cloudy": "weather.clouds", "rain": "weather.rain", "storm": "weather.storm"}
"""The condition names of the data files and the icon each one draws."""
ROLES = {"rays": "icon.ray", "disc": "icon.sun", "sun": "icon.sun", "moon": "icon.moon", "cloud": "icon.cloud",
         "front": "icon.cloud", "back": "icon.cloud.dark", "drops": "icon.rain", "bolt": "icon.bolt"}
"""The theme role of each part an icon names."""
DARK = {"storm"}
"""Conditions whose cloud is the dark one."""
LABELS = {"sunny": "Sunny", "clear-night": "Clear", "partly": "Partly cloudy", "cloudy": "Cloudy",
          "rain": "Light rain", "storm": "Thunderstorms"}


def icon(condition: str, size: float) -> svg.icons.Icon:
    """The icon for *condition*, a *size* by *size* group with its corner at the origin."""
    drawn = svg.icon(ICONS[condition], size, filled=True)
    for name, part in drawn.parts.items():
        part.as_role("icon.cloud.dark" if name == "cloud" and condition in DARK else ROLES[name])
    drawn.add(svg.rect(0, 0, size, size, fill="none", stroke="none"))
    return drawn
