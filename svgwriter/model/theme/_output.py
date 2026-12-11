"""
What a theme adds to a tree while it is written, beyond its style sheet: presets rebuilt with its colors, role
gradients and patterns in ``<defs>``, role path effects redrawing their shapes and role effects on their elements. Everything is undone afterwards.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from ._constants import ROLE_FILTER_KEY
from ._recipes import Held, apply_held, defs_of, hold, quiet, retheme
from ._specs import paint_id
from .theme import Theme

if TYPE_CHECKING:
    from ..elements.core import Element
    from ._specs import RoleEffect, RolePathEffect

__all__ = ["theme_output"]


@contextmanager
def theme_output(theme: Theme, roles: list[str], root: Element) -> Generator[bool, None, None]:
    """Hold, for the block, *theme*'s colors in themed presets and the paints and effects of the *roles* in use.

    Yields whether the tree changed. Layouts are arranged before role effects apply and held so for the block:
    they place their children as they do before output (role effects are not measured), and a layout's
    background redrawn by a path effect keeps its final size and stays its background.
    """
    from ..layout import settled

    paints = [(role, prop, paint) for role in roles for prop, paint in theme._paints.get(role, {}).items()]
    effects = {Theme.class_name(role): (role, theme._effects[role]) for role in roles if role in theme._effects}
    path_effects = {Theme.class_name(role): (role, theme._path_effects[role]) for role in roles
                    if role in theme._path_effects}
    held: Held = []
    existing = defs_of(root)
    before = {id(child) for child in existing.children} if existing is not None else set()
    counts = dict(root.__dict__.get("_id_counts", {}))
    arranged = ExitStack()
    try:
        retheme(theme, root, held)
        with quiet():
            for role, prop, paint in paints:
                _place_paint(root, paint.build(theme, f"roles.{role}.{prop}"), paint_id(role, prop), held)
            if effects or path_effects:
                arranged.enter_context(settled(root))
            if effects:
                _apply_effects(theme, effects, root, held)
            if path_effects:
                _apply_path_effects(theme, path_effects, root, held)
        with arranged:
            yield bool(held or paints)
    finally:
        arranged.close()
        apply_held(held)
        now = defs_of(root)
        if now is not None:
            for child in [child for child in now.children if id(child) not in before]:
                now.remove(child)
            if existing is None and not now.children:
                root.remove(now)
        root.__dict__["_id_counts"] = counts


def _place_paint(root: Element, paint: Element, name: str, held: Held) -> None:
    """Put *paint* into ``<defs>`` as *name*; a definition of that id already there (a reopened file) steps aside."""
    old = root.get_element_by_id(name)
    if old is not None and old.parent is not None:
        parent = old.parent
        hold(parent, held)
        parent.children = [child for child in parent.children if child is not old]
        old.parent = None
    paint.id = name
    root.defs().append(paint)  # type: ignore[attr-defined]


def _apply_path_effects(theme: Theme, effects: dict[str, tuple[str, RolePathEffect]], root: Element,
                        held: Held) -> None:
    """Swap each shape carrying a role with a path effect for the ``<path>`` the effect draws from it.

    The path keeps the shape's id and children (titles, animations). Shapes without a ``seed`` option get one
    each, in document order, so equal shapes do not wobble alike.
    """
    import inspect

    from ..elements.shapes import Shape

    targets = [element for element in root.iter()
               if isinstance(element, Shape) and element.parent is not None and element.attributes.get("class")]
    for count, element in enumerate(targets):
        found = next((effects[name] for name in str(element.attributes["class"]).split() if name in effects), None)
        if found is None:
            continue
        role, effect = found
        where = f"roles.{role}.path-effect"
        if "seed" not in effect.options and _takes_seed(effect.name, inspect):
            effect = replace(effect, options={**effect.options, "seed": count})
        drawn = effect.apply(element, theme, where)
        if element.id:
            drawn.attributes["id"] = element.id
        parent = element.parent
        assert parent is not None
        hold(parent, held)
        hold(element, held)
        children = list(element.children)
        drawn.children = children
        for child in children:
            if not isinstance(child, str):
                child.parent = drawn
        element.children = []
        parent.children = [drawn if child is element else child for child in parent.children]
        drawn.parent = parent
        element.parent = None


def _takes_seed(name: str, inspect: Any) -> bool:
    from ..._internal._presets import PATH_EFFECTS

    try:
        return "seed" in inspect.signature(PATH_EFFECTS.get(name)).parameters
    except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
        return False


def _apply_effects(theme: Theme, effects: dict[str, tuple[str, RoleEffect]], root: Element, held: Held) -> None:
    """Style each element carrying a role with an effect; filter effects share one filter per role."""
    from ..elements.core import define_references as _localize

    shared: dict[str, Element] = {}
    targets = [element for element in root.iter() if element.attributes.get("class")]
    for element in targets:
        for name in str(element.attributes.get("class", "")).split():
            if name not in effects:
                continue
            role, effect = effects[name]
            where = f"roles.{role}.effect"
            if effect.filter() is not None:
                if "filter" in element.attributes or "filter" in element.style:  # type: ignore[attr-defined]
                    continue  # the element's own filter wins, as over the role's
                if role not in shared:
                    shared[role] = effect.build_filter(theme, where)
                hold(element, held)
                element.attributes = dict(element.attributes)
                element.attributes["filter"] = shared[role].url  # type: ignore[attr-defined]  # an attribute, below the element's own values
                element.__dict__[ROLE_FILTER_KEY] = True
                held.append(lambda element=element: element.__dict__.pop(ROLE_FILTER_KEY, None))
            else:
                hold(element, held)
                element.attributes = dict(element.attributes)
                effect.apply(element, theme, where)
            _localize(element, root)
