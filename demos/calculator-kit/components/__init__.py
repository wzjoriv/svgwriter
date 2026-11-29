"""The calculator's parts: keys, the display, the shell styles, the desk and the keypad layouts."""

from .desk import desk
from .display import display
from .fonts import FONTS
from .key import SHAPES, key
from .layouts import LAYOUTS, keypad
from .shell import SHELLS, shell

__all__ = ["FONTS", "LAYOUTS", "SHAPES", "SHELLS", "desk", "display", "key", "keypad", "shell"]
