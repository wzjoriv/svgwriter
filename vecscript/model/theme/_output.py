"""
What a theme adds to a tree while it is written, beyond its style sheet: presets rebuilt with its colors, role
gradients and patterns in ``<defs>``, role path effects redrawing their shapes and role effects on their elements. Everything is undone afterwards.
"""

from __future__ import annotations

from collections.abc import Generator, Mapping, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

from ..._internal._constants import RESHAPED_KEY
from ._constants import LAYOUT_FRAME_PARTS, ROLE_FILTER_KEY
from ._recipes import Held, apply_held, defs_of, hold, quiet, retheme
from ._specs import paint_id
from .theme import Theme, role_state

if TYPE_CHECKING:
    from ..elements.core import Element
    from ._specs import RoleEffect, RolePathEffect
    from .scopes import Scope

Found = tuple[Theme, str, "RoleEffect"]
"""A role effect found for a class: the theme it comes from, the role and the effect."""

__all__ = ["theme_output"]


def _tables(theme: Theme, roles: Sequence[str], scopes: Sequence[Scope], scoped: Mapping[int, list[str]],
            kind: str) -> tuple[dict[str, Found], dict[int, dict[str, Found]]]:
    """The role effects (*kind* ``_effects`` or ``_path_effects``) by class: the document's, and each scope
    member's, where its scope's theme decides the roles it has."""
    def table(side: Theme, names: Sequence[str]) -> dict[str, Found]:
        found: dict[str, Any] = getattr(side, kind)
        return {Theme.class_name(role): (side, role, found[role]) for role in names if role in found}

    document = table(theme, roles)
    members: dict[int, dict[str, Found]] = {}
    for scope in scopes:
        own = scoped.get(id(scope), [])
        mine = {Theme.class_name(role) for role in own if role_state(role) is None}
        merged = {name: found for name, found in document.items() if name not in mine}
        merged.update(table(scope.theme, own))
        if merged != document:
            members.update((id(member), merged) for member in scope.members)
    return document, members


@contextmanager
def theme_output(theme: Theme, roles: list[str], root: Element, scopes: Sequence[Scope] = (),
                 scoped: Mapping[int, list[str]] | None = None) -> Generator[bool, None, None]:
    """Hold, for the block, *theme*'s colors in themed presets and the paints and effects of the *roles* in use.

    Elements in theme *scopes* take them from their scope's theme instead, for the roles it has (*scoped*, by
    scope); a scope's role paints get ids of their own. Yields whether the tree changed. Layouts are arranged
    before role effects apply and held so for the block: they place their children as they do before output (role
    effects are not measured), and a layout's background redrawn by a path effect keeps its final size and stays
    its background.
    """
    from ..layout import settled

    scoped = scoped or {}
    paints = [(theme, role, prop, paint, paint_id(role, prop)) for role in roles
              for prop, paint in theme._paints.get(role, {}).items()]
    for scope in scopes:
        paints += [(scope.theme, role, prop, paint, f"{scope.name}-{paint_id(role, prop)}")
                   for role in scoped.get(id(scope), []) for prop, paint in scope.theme._paints.get(role, {}).items()]
    effects = _tables(theme, roles, scopes, scoped, "_effects")
    path_effects = _tables(theme, roles, scopes, scoped, "_path_effects")
    owned = {id(member) for scope in scopes for member in scope.members}
    held: Held = []
    existing = defs_of(root)
    before = {id(child) for child in existing.children} if existing is not None else set()
    counts = dict(root.__dict__.get("_id_counts", {}))
    arranged = ExitStack()
    try:
        retheme(theme, root, held, [element for element in root.iter() if id(element) not in owned]
                if owned else None)
        for scope in scopes:
            retheme(scope.theme, root, held, list(scope.members))
        with quiet():
            for side, role, prop, paint, name in paints:
                _place_paint(root, paint.build(side, f"roles.{role}.{prop}"), name, held)
            has_effects, has_path_effects = (any(table[0].values()) or any(table[1].values())
                                             for table in (effects, path_effects))
            if has_effects or has_path_effects:
                arranged.enter_context(settled(root))
            if has_effects:
                _apply_effects(effects, scopes, root, held)
            if has_path_effects:
                _apply_path_effects(path_effects, scopes, root, held)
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
    root.defs.add(paint)  # type: ignore[attr-defined]


def _apply_path_effects(effects: tuple[dict[str, Found], dict[int, dict[str, Found]]], scopes: Sequence[Scope],
                        root: Element, held: Held) -> None:
    """Swap each shape carrying a role with a path effect for the ``<path>`` the effect draws from it.

    The path keeps the shape's id and children (titles, animations). Shapes without a ``seed`` option get one
    each, in document order, so equal shapes do not wobble alike. A layout's box or border stays its box or
    border, and the root records the classes redrawn (``RESHAPED_KEY``), which saving components compares
    without their geometry.
    """
    import inspect

    from ..elements.shapes import Shape

    document, members = effects
    targets = [element for element in root.iter()
               if isinstance(element, Shape) and element.parent is not None and element.attributes.get("class")]
    reshaped: set[str] = set()
    for count, element in enumerate(targets):
        table = members.get(id(element), document)
        found = next((table[name] for name in str(element.attributes["class"]).split() if name in table), None)
        if found is None:
            continue
        theme, role, effect = found
        reshaped.add(Theme.class_name(role))
        effect = cast("RolePathEffect", effect)
        where = f"roles.{role}.path-effect"
        if "seed" not in effect.options and _takes_seed(effect.name, inspect):
            effect = replace(effect, options={**effect.options, "seed": count})
        drawn = effect.apply(element, theme, where)
        if element.id:
            drawn.attributes["id"] = element.id
        if ROLE_FILTER_KEY in element.__dict__:
            drawn.__dict__[ROLE_FILTER_KEY] = element.__dict__[ROLE_FILTER_KEY]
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
        _replace_frame(parent, element, drawn, held)
        _replace_member(scopes, element, drawn)
    if reshaped:
        before = root.__dict__.get(RESHAPED_KEY)
        root.__dict__[RESHAPED_KEY] = frozenset(reshaped | (before or set()))
        held.append(lambda: root.__dict__.__setitem__(RESHAPED_KEY, before) if before is not None
                    else root.__dict__.pop(RESHAPED_KEY, None))


def _takes_seed(name: str, inspect: Any) -> bool:
    from ..._internal._presets import PATH_EFFECTS

    try:
        return "seed" in inspect.signature(PATH_EFFECTS.get(name)).parameters
    except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
        return False


def _replace_frame(parent: Element, old: Element, new: Element, held: Held) -> None:
    """Make *new* the layout *parent*'s box or border when *old* was, for the block, so it is not taken for content."""
    for name in LAYOUT_FRAME_PARTS:
        if parent.__dict__.get(name) is old:
            parent.__dict__[name] = new
            held.append(lambda name=name: parent.__dict__.__setitem__(name, old))


def _replace_member(scopes: Sequence[Scope], old: Element, new: Element) -> None:
    """Put *new* in place of *old* among the members of the scope that has it."""
    for scope in scopes:
        for index, member in enumerate(scope.members):
            if member is old:
                scope.members[index] = new
                return


def _apply_effects(effects: tuple[dict[str, Found], dict[int, dict[str, Found]]], scopes: Sequence[Scope],
                   root: Element, held: Held) -> None:
    """Style each element carrying a role with an effect; filter effects share one filter per role and theme.

    A filter built for a theme scope's element joins the scope, so the roles inside it (``filter.shadow``) take the
    scope's colors.
    """
    from ..elements.core import define_references as _localize

    document, members = effects
    owner = {id(member): scope for scope in scopes for member in scope.members}
    shared: dict[tuple[int, str], Element] = {}
    targets = [element for element in root.iter() if element.attributes.get("class")]
    for element in targets:
        table = members.get(id(element), document)
        for name in str(element.attributes.get("class", "")).split():
            if name not in table:
                continue
            theme, role, effect = table[name]
            where = f"roles.{role}.effect"
            if effect.filter() is not None:
                if "filter" in element.attributes or "filter" in element.style:  # type: ignore[attr-defined]
                    continue  # the element's own filter wins, as over the role's
                key = (id(theme), role)
                if key not in shared:
                    shared[key] = effect.build_filter(theme, where)
                    scope = owner.get(id(element))
                    if scope is not None and scope.theme is theme:
                        scope.members.extend(shared[key].iter())
                hold(element, held)
                element.attributes = dict(element.attributes)
                element.attributes["filter"] = shared[key].url  # type: ignore[attr-defined]  # an attribute, below the element's own values
                element.__dict__[ROLE_FILTER_KEY] = True
                held.append(lambda element=element: element.__dict__.pop(ROLE_FILTER_KEY, None))
            else:
                hold(element, held)
                element.attributes = dict(element.attributes)
                effect.apply(element, theme, where)
            _localize(element, root)
