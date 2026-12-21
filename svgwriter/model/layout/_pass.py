"""
Layout passes: each layout group arranges at most once per pass, and ``settle`` / ``settled`` arrange a tree.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, cast

from ..._internal._follow import follow
from ..._internal._generation import LAYOUT_PASS, generation
from ..attributes.rules import frozen_rules
from ..elements.core import Element
from ._measure import measuring

__all__ = ["MADE", "current", "layout_pass", "open_pass", "settle", "settled"]

MADE = [False]
"""Whether any layout group was made yet (until then settling has nothing to do)."""


class _Pass(dict[int, Element]):
    """The groups arranged in one pass, by id (holding them keeps their ids from being reused).

    It also watches the generation: the pass is clean while the generation moves only inside
    arranging, so once it ends with nothing else changed, its groups are stamped as current.
    """

    __slots__ = ("clean", "depth", "last")

    def __init__(self) -> None:
        super().__init__()
        self.clean = True
        self.depth = 0
        self.last = generation()


open_pass = cast("ContextVar[_Pass | None]", LAYOUT_PASS)
"""The open pass."""


def _environment() -> tuple[object, ...]:
    """The context outside the tree that layout reads: the active theme and the static-fonts switch."""
    from ..._internal._typography._font_match import STATIC_FONTS
    from ..theme.theme import active_theme

    return active_theme(), STATIC_FONTS.get()


def current(stamp: tuple[object, tuple[object, ...]] | None) -> bool:
    """Whether an arrangement stamped *stamp* still holds: nothing changed and the context is the same."""
    if stamp is None or stamp[0] is not generation():
        return False
    return all(old is new for old, new in zip(stamp[1], _environment(), strict=True))


@contextmanager
def layout_pass() -> Generator[_Pass, None, None]:
    """One pass in which each layout group arranges at most once (joins an open pass).

    When the outermost pass ends and nothing but arranging changed the tree during it, every group
    it arranged is stamped with the generation, so later reads reuse the arrangement until the
    next change.
    """
    done = open_pass.get()
    if done is not None:
        yield done
        return
    done = _Pass()
    token = open_pass.set(done)
    try:
        with frozen_rules(), measuring():
            yield done
    finally:
        open_pass.reset(token)
    if done.clean and done.last is generation():
        stamp = (done.last, _environment())
        for group in done.values():
            object.__setattr__(group, "_stamp", stamp)


def settle(root: Element) -> None:
    """Arrange every layout group under *root* (included) now.

    Connectors and kept placements whose targets moved are drawn again too. Output (strings, files, rendering
    and every exporter) calls this, and a group arranges itself
    whenever it or one of its children is measured, so calling it is only needed to read
    children's transforms (``child.matrix``) directly.

    Parameters
    ----------
    root : Element
        The tree to arrange.

    Examples
    --------
    >>> import svgwriter as svg
    >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    >>> stack = svg.VStack(a, b, gap=5)
    >>> svg.ops.settle(stack)
    >>> b.matrix.map(0, 0)
    Point(x=0.0, y=15.0)
    """
    if MADE[0]:
        _arrange(root)
    before = generation()
    follow(root)
    if MADE[0] and generation() is not before:
        _arrange(root)


def _arrange(root: Element) -> None:
    from ..._internal._typography._embedded import document_fonts

    with layout_pass(), document_fonts(root.root):
        for element in root.iter():
            if getattr(type(element), "_arranges_children", False):
                cast("Any", element).settle()


@contextmanager
def settled(root: Element) -> Generator[None, None, None]:
    """Arrange every layout group under *root* and keep that arrangement for the block.

    Measuring inside the block (output asks each group for its box while writing) reuses the
    arrangement instead of laying the tree out again, groups that were already arranged included, so
    changes inside the block (output's role effects) do not move anything.
    Joins an enclosing block.

    Parameters
    ----------
    root : Element
        The tree to arrange.

    Yields
    ------
    None

    See Also
    --------
    settle : Arrange once, without holding the arrangement.

    Examples
    --------
    >>> import svgwriter as svg
    >>> stack = svg.VStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=5)
    >>> with svg.ops.settled(stack):
    ...     stack.bbox.height
    25.0
    """
    with layout_pass() as done:
        settle(root)
        for element in root.iter():
            if getattr(type(element), "_arranges_children", False):
                done.setdefault(id(element), element)
        yield
