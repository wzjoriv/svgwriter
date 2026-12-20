"""The lesson's slides, one `Scene` each, on the shared `LessonSlide` base."""

from .base import LessonSlide
from .betelgeuse import Betelgeuse
from .orbits import Orbits3D
from .planets import Planets
from .quiz import Quiz
from .title import TitleSlide

__all__ = ["Betelgeuse", "LessonSlide", "Orbits3D", "Planets", "Quiz", "TitleSlide"]
