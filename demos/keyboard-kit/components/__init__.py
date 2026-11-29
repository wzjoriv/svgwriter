"""The keyboard's parts: one keycap, and the keyboard that lays the caps out from a layout file in a case."""

from .keyboard import ALWAYS_ACCENT, HIGHLIGHTS, LAYOUTS, badge, case, keyboard
from .keycap import PROFILES, Style, keycap

__all__ = ["ALWAYS_ACCENT", "HIGHLIGHTS", "LAYOUTS", "PROFILES", "Style", "badge", "case", "keyboard", "keycap"]
