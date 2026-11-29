"""The lesson's slides, one `Scene` each, on the shared `LessonSlide` base."""

from .base import LessonSlide
from .betelgeuse import Betelgeuse
from .planets import Planets
from .quiz import Quiz
from .title import TitleSlide

__all__ = ["Betelgeuse", "LessonSlide", "Planets", "Quiz", "TitleSlide"]
