"""
Theme frames: the ``with theme:`` blocks open here and the component drawings in progress, innermost last.

Every frame and every document theme takes a number from one counter as it starts, so their order is known later:
an element built in a ``with`` block remembers the block's frame, and the block styles it when it opened after the
element's document took its theme. A drawing frame holds the theme a component draws in; what is built while it is
innermost remembers no block and follows the component around it.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar
from itertools import count
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from ..model.theme.theme import Theme

__all__ = ["BOX_THEME", "BUILDING", "BUILT_IN", "DRAWING", "DRAWN_THEME", "FRAMES", "THEMED", "UNKNOWN", "DocumentTheme", "Frame",
           "built_in", "in_theme", "next_order"]

BUILT_IN: Final = "_theme_frame"
"""Instance field: the frame of the ``with`` block an element was built in."""
BOX_THEME: Final = "_box_theme"
"""Instance field: the theme a layout's box took a palette color or role stroke from, so it is painted again."""
DRAWN_THEME: Final = "_drawn_theme"
"""Instance field: the theme a component's last drawing read, so it draws again when the theme in effect changes."""
THEMED: Final = [False]
"""Whether any component has drawn from a theme yet (until then, adding elements skips the search)."""
UNKNOWN: Final = object()
"""The :data:`DRAWN_THEME` of a component drawn before the theme module was loaded: it draws again in a document."""
DRAWING: Final[list[Callable[[Any], AbstractContextManager[Any]]]] = []
"""The theme module's ``drawing`` context, installed when the module loads."""
_ORDER = count(1)


def next_order() -> int:
    """A number later than every frame and document theme so far."""
    return next(_ORDER)


class Frame:
    """One ``with theme:`` block, or one component drawing, in effect."""

    __slots__ = ("drawing", "order", "theme")

    def __init__(self, theme: Theme, *, drawing: bool = False) -> None:
        self.theme = theme
        self.order = next_order()
        self.drawing = drawing

    def __copy__(self) -> Frame:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> Frame:
        return self


class DocumentTheme:
    """The theme a document's root carries: the theme, when it took it, and whether it was chosen or a fallback."""

    __slots__ = ("chosen", "order", "theme")

    def __init__(self, theme: Theme, *, chosen: bool, order: int | None = None) -> None:
        self.theme = theme
        self.order = next_order() if order is None else order
        self.chosen = chosen

    def __copy__(self) -> DocumentTheme:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> DocumentTheme:
        return self


FRAMES: ContextVar[tuple[Frame, ...]] = ContextVar("vecscript_theme_frames", default=())
BUILDING: ContextVar[DocumentTheme | None] = ContextVar("vecscript_theme_building", default=None)
"""The theme of the document a shortcut (``doc.components.X(...)``) is building for, while it builds."""


def built_in() -> Frame | None:
    """The ``with`` block an element built now is built in; None outside any, or while a component draws."""
    frames = FRAMES.get()
    return frames[-1] if frames and not frames[-1].drawing else None


def in_theme(element: Any) -> AbstractContextManager[Any]:
    """The context *element* draws in: the theme in effect for it, once the theme module is loaded."""
    return DRAWING[0](element) if DRAWING else _before_themes(element)


@contextmanager
def _before_themes(element: Any) -> Generator[None, None, None]:
    yield
    element.__dict__[DRAWN_THEME] = UNKNOWN
    THEMED[0] = True
