"""
Theme colors resolved at output: presets that read the current theme while they are built (``svg.gradients.theme()``,
``svg.filters.duotone()``, ``el.effect.neon()``) and elements that draw from it (a 3D view with palette-named
materials) remember how they were made, and a document written with another theme rebuilds them against its own for
the duration of the output.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from ..elements.core import Element
    from .palette import Palette
    from .theme import Theme

__all__ = ["Held", "apply_held", "defs_of", "forget_redraw", "hold", "note_theme_read", "quiet", "remember_definition",
           "remember_effect", "remember_redraw", "renew", "retheme", "theme_probe"]

RECIPE: Final = "_theme_recipe"
_PROBES: ContextVar[tuple[list[bool], ...]] = ContextVar("svgwriter_theme_probes", default=())
_QUIET: ContextVar[bool] = ContextVar("svgwriter_theme_quiet", default=False)
Held = list[Callable[[], None]]
"""Undo steps for the changes made to a tree while it is written, run in reverse on exit."""


def note_theme_read() -> None:
    """Called by ``Theme.current()``: the preset being built depends on the theme in effect."""
    probes = _PROBES.get()
    if probes:
        probes[-1][0] = True


@contextmanager
def theme_probe() -> Generator[list[bool], None, None]:
    """Watch the block for reads of the current theme; the yielded flag is true after one (nested blocks too)."""
    flag = [False]
    outer = _PROBES.get()
    token = _PROBES.set((*outer, flag))
    try:
        yield flag
    finally:
        _PROBES.reset(token)
        if flag[0] and outer:
            outer[-1][0] = True


@contextmanager
def quiet() -> Generator[None, None, None]:
    """Build presets without recording recipes (output applying a theme, or a recipe being replayed)."""
    token = _QUIET.set(True)
    try:
        yield
    finally:
        _QUIET.reset(token)


class _Recipe:
    """How a themed definition or effect was made, and the palette it was made with; shared by copies."""

    __slots__ = ("after", "arguments", "before", "build", "palette", "redraw")

    def __init__(self, build: Callable[..., Any], arguments: tuple[tuple[Any, ...], dict[str, Any]],
                 palette: Palette | None, before: dict[str, Any] | None = None, after: dict[str, Any] | None = None,
                 redraw: bool = False) -> None:
        self.build = build
        self.arguments = arguments
        self.palette = palette
        self.before = before
        self.after = after
        self.redraw = redraw

    def __copy__(self) -> _Recipe:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> _Recipe:
        return self


def _current_palette() -> Palette:
    from .theme import Theme

    return Theme.current().palette


def remember_definition(element: Element, build: Callable[..., Element], args: tuple[Any, ...],
                        kwargs: dict[str, Any]) -> None:
    """Mark *element*, built by ``build(*args, **kwargs)`` from the current theme, to follow a document's theme."""
    if not _QUIET.get():
        element.__dict__[RECIPE] = _Recipe(build, (args, dict(kwargs)), _current_palette())


def remember_effect(element: Element, apply: Callable[[Element], None], before: dict[str, Any],
                    palette: Palette) -> None:
    """Mark *element*, styled by *apply* from a theme with *palette*, to follow a document's theme.

    *before* holds its attributes as they were before the effect.
    """
    if not _QUIET.get():
        element.__dict__[RECIPE] = _Recipe(apply, ((), {}), palette, before, dict(element.attributes))


def remember_redraw(element: Element, redraw: Callable[[Element], None], *, always: bool = False) -> None:
    """Mark *element*, drawn from the current theme, to be redrawn in place by ``redraw(element)`` under a document's theme.

    With *always*, it is redrawn under every theme, the current one included (it read names the theme did not have).
    """
    if not _QUIET.get():
        element.__dict__[RECIPE] = _Recipe(redraw, ((), {}), None if always else _current_palette(), redraw=True)


def forget_redraw(element: Element) -> None:
    """Undo :func:`remember_redraw`: *element* was drawn again without reading the theme, so it no longer follows one."""
    if not _QUIET.get():
        element.__dict__.pop(RECIPE, None)


def hold(element: Element, held: Held) -> None:
    """Save *element*'s attributes and children so the output can change them and undo it afterwards."""
    from ..elements.core import Element

    attributes, children = element.attributes, list(element.children)

    def restore() -> None:
        kept = {id(child) for child in children}
        for child in element.children:
            if isinstance(child, Element) and id(child) not in kept:
                child.parent = None
        element.attributes = attributes
        element.children = children
        for child in children:
            if isinstance(child, Element):
                child.parent = element

    held.append(restore)


def _target(value: object) -> Element | None:
    from ..elements.core import Element

    if isinstance(value, Element):
        return value
    target = getattr(value, "element", None)
    return target if isinstance(target, Element) else None


def renew(old: Element, fresh: Element, root: Element, held: Held) -> None:
    """Rewrite the placed definition *old* from the unplaced *fresh*, keeping its ids, until the output ends.

    Definitions *fresh* references (the gradients of a mesh) renew the ones *old* references in turn, so no stale
    copy is left in ``<defs>``.
    """
    from ..elements.core import refresh_from as _refresh

    pairs = list(zip(old.iter(), fresh.iter(), strict=False))
    if len(pairs) == len(list(fresh.iter())):
        for before, after in pairs:
            for key, value in list(after.attributes.items()):
                new, placed = _target(value), _target(before.attributes.get(key))
                if new is not None and placed is not None and new is not placed and new.parent is None \
                        and new.tag == placed.tag and placed.root is root:
                    renew(placed, new, root, held)
                    after.attributes[key] = before.attributes[key]
    hold(old, held)
    name = old.attributes.get("id")
    _refresh(old, fresh, root)
    if name is not None:
        old.attributes = {"id": name, **{key: value for key, value in old.attributes.items() if key != "id"}}


def _same(current: object, built: object) -> bool:
    """Whether *current* is still the value an effect set (on this element or a copy of it)."""
    if current is built:
        return True
    first, second = _target(current), _target(built)
    if first is not None or second is not None:
        return first is not None and second is not None and first.tag == second.tag
    try:
        return bool(current == built)
    except Exception:  # pragma: no cover - values without equality
        return False


def _patch(current: object, new: object, root: Element, held: Held) -> object:
    """The value to write in place of *current*: *new*, or *current* with its definition renewed from *new*."""
    placed, fresh = _target(current), _target(new)
    if placed is not None and fresh is not None and fresh.parent is None and placed.tag == fresh.tag \
            and placed.root is root:
        renew(placed, fresh, root, held)
        return current
    return new


def defs_of(root: Element) -> Element | None:
    """The first ``<defs>`` child of *root*, or None."""
    from ..elements.core import Element

    return next((child for child in root.children if isinstance(child, Element) and child.tag == "defs"), None)


@contextmanager
def _unplaced(root: Element) -> Generator[None, None, None]:
    """Take back out of ``<defs>`` what the block placed there, so it can renew the definitions already in use."""
    existing = defs_of(root)
    before = {id(child) for child in existing.children} if existing is not None else set()
    counts = dict(root.__dict__.get("_id_counts", {}))
    try:
        yield
    finally:
        now = defs_of(root)
        if now is not None:
            for child in [child for child in now.children if id(child) not in before]:
                now.remove(child)
            if existing is None:
                root.remove(now)
        root.__dict__["_id_counts"] = counts


def _replay_effect(element: Element, recipe: _Recipe, theme: Theme, root: Element, held: Held) -> None:
    from ..attributes.style import Style
    from ..elements.core import Element
    from ..elements.core import define_references as _localize

    before, after = recipe.before or {}, recipe.after or {}
    current, children = element.attributes, list(element.children)
    kept = {id(child) for child in children}
    element.attributes = dict(before)
    try:
        with _unplaced(root), quiet(), theme:
            recipe.build(element)
        fresh = element.attributes
    finally:
        for child in element.children:
            if isinstance(child, Element) and id(child) not in kept:
                child.parent = None
        element.children = children
        element.attributes = current
    patched = dict(current)
    for key, built in after.items():
        if before.get(key) is built or key not in fresh or not _same(current.get(key), built):
            continue
        if key == "style" and isinstance(fresh[key], Style) and isinstance(built, Style):
            style, now = Style(current[key]), Style(fresh[key])  # type: ignore[arg-type]
            for prop, value in now.items():
                if prop in built and _same(style.get(prop), built[prop]):
                    style[prop] = _patch(style.get(prop), value, root, held)
            patched[key] = style
        else:
            patched[key] = _patch(current.get(key), fresh[key], root, held)
    hold(element, held)
    element.attributes = patched
    _localize(element, root)


def _replay_definition(element: Element, recipe: _Recipe, theme: Theme, root: Element, held: Held) -> None:
    args, kwargs = recipe.arguments
    with quiet(), theme:
        fresh = recipe.build(*args, **kwargs)
    renew(element, fresh, root, held)


def retheme(theme: Theme, root: Element, held: Held, elements: Iterable[Element] | None = None) -> None:
    """Rebuild every preset under *root* that was made from a palette other than *theme*'s, until *held* is undone.

    *elements* limits it to those elements of the tree (a theme scope's); by default every element.
    """
    palette = theme.palette
    found = [(element, recipe) for element in (root.iter() if elements is None else elements)
             if (recipe := element.__dict__.get(RECIPE)) is not None and recipe.palette is not palette]
    for element, recipe in found:
        if recipe.palette == palette:
            continue
        if recipe.redraw:
            hold(element, held)
            with quiet(), theme:
                recipe.build(element)
        elif recipe.before is None:
            _replay_definition(element, recipe, theme, root, held)
        else:
            _replay_effect(element, recipe, theme, root, held)


def apply_held(held: Held) -> None:
    """Undo the changes recorded in *held*, newest first."""
    while held:
        held.pop()()
