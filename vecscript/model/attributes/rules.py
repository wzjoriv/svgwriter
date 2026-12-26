"""
Style rules: parsing CSS sheets and collecting the rules a tree's ``<style>`` elements and theme carry.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from ..._internal._constants import SCOPE_SCHEME_KEY, SCOPE_SPECIFICITY, SCOPE_THEME_KEY
from ..._internal._generation import FROZEN_RULES as _FROZEN
from ..._internal._generation import bump, frozen_rules, shape_generation
from ._constants import (
    AT_BLOCK_RE,
    CLASS_KEY,
    COMMENT_RE,
    ID_KEY,
    IMPORT_DEPTH,
    IMPORT_RE,
    IMPORTANT,
    ROOT_RULES,
    RULE_RE,
    RULE_SET_CACHE_SIZE,
    RULES_KEPT,
    SCOPE_LOOK,
    SCOPED_SET_CACHE_SIZE,
    SHEET_CACHE_SIZE,
    SIBLING_COMBINATORS,
    TAG_KEY,
    UNIVERSAL_KEY,
)
from ._selectors import Selector, compile_selector, specificity

if TYPE_CHECKING:
    from ..elements.core import Element
    from ..theme.theme import Theme

__all__ = ["Rule", "RuleSet", "forget_rules", "frozen_rules", "parse_css", "note_scopes", "rule_set", "rules_for", "rules_of",
           "set_class_rules"]


@dataclass(frozen=True)
class Rule:
    """One selector with its declarations.

    Parameters
    ----------
    selector : str
        A single CSS selector (no commas).
    specificity : tuple of int
        ``(ids, classes, types)`` counts used to rank competing rules.
    order : int
        Position in the style sheet; later rules win ties.
    declarations : tuple of tuple
        ``(name, value, important)`` triples.

    See Also
    --------
    parse_css : Produces rules from CSS text.

    Examples
    --------
    >>> from vecscript.model.attributes.rules import parse_css
    >>> rule = parse_css(".a { fill: red }")[0]
    >>> rule.selector, rule.specificity, rule.declarations
    ('.a', (0, 1, 0), (('fill', 'red', False),))
    """

    selector: str
    specificity: tuple[int, int, int]
    order: int
    declarations: tuple[tuple[str, str, bool], ...]


def parse_css(text: str, start: int = 0) -> list[Rule]:
    """Parse a style sheet into rules; ``@`` blocks are skipped.

    A rule with several comma-separated selectors becomes one `Rule` per
    selector. Comments are removed and ``!important`` is recorded per declaration.

    Parameters
    ----------
    text : str
        CSS text.
    start : int, optional
        Order number given to the first rule, so rules from several sheets stay ordered. Defaults to 0.

    Returns
    -------
    list of Rule
        The parsed rules in source order.

    See Also
    --------
    rules_of : Collect the rules of every ``<style>`` element.

    Examples
    --------
    >>> from vecscript.model.attributes.rules import parse_css
    >>> [r.selector for r in parse_css("rect, .a { fill: red } /* x */ #b{stroke:blue}")]
    ['rect', '.a', '#b']
    """
    return list(_parse_css(text, start))


@lru_cache(maxsize=SHEET_CACHE_SIZE)
def _parse_css(text: str, start: int) -> tuple[Rule, ...]:
    text = AT_BLOCK_RE.sub("", COMMENT_RE.sub("", text))
    rules: list[Rule] = []
    for selectors, body in RULE_RE.findall(text):
        declarations = []
        for item in body.split(";"):
            name, sep, value = item.partition(":")
            if not sep or not name.strip():
                continue
            value = value.strip()
            important = value.lower().endswith(IMPORTANT)
            if important:
                value = value[: -len(IMPORTANT)].strip()
            declarations.append((name.strip().lower(), value, important))
        for selector in selectors.split(","):
            selector = " ".join(selector.split())
            if selector:
                rules.append(Rule(selector, specificity(selector), start + len(rules), tuple(declarations)))
    return tuple(rules)


Candidate = tuple[int, Rule, Selector]
"""A rule with its position in its set and its compiled selector."""


class RuleSet(list[Rule]):
    """Rules in cascade order, indexed by the rightmost compound selector of each, as browsers do.

    Parameters
    ----------
    rules : iterable of Rule
        The rules, in the order ties are broken.

    Attributes
    ----------
    buckets : dict
        Candidates by ``(kind, name)``: the rightmost compound's id, first class or tag, else universal.
    attribute_names : tuple of str
        Every attribute an attribute selector of the set tests.
    positional : bool
        Whether a selector of the set tests an element's place among its siblings (``:first-child``, ``+``
        or ``~``).
    matched : dict
        The declarations matched for an element's tag, id, classes and tested attributes, when every rule that can
        match it tests only the element itself, so other elements alike share them.

    See Also
    --------
    rule_set : The shared set for some rules.

    Examples
    --------
    >>> from vecscript.model.attributes.rules import RuleSet, parse_css
    >>> rules = RuleSet(parse_css("rect { fill: red } .a > .b { fill: blue } :hover { fill: none }"))
    >>> sorted(rules.buckets)
    [('.', 'b'), ('tag', 'rect')]
    """

    def __init__(self, rules: Iterable[Rule] = ()) -> None:
        super().__init__(rules)
        self.buckets: dict[tuple[str, str], list[Candidate]] = {}
        names: set[str] = set()
        positional = False
        for position, rule in enumerate(self):
            selector = compile_selector(rule.selector)
            if selector is None:
                continue
            self.buckets.setdefault(selector.key, []).append((position, rule, selector))
            names.update(name for compound in selector.compounds for name, _, _ in compound.attributes)
            positional = positional or any(compound.first_child for compound in selector.compounds) or any(
                combinator in SIBLING_COMBINATORS for combinator in selector.combinators)
        self.attribute_names = tuple(sorted(names))
        self.positional = positional
        self.matched: dict[tuple[str | None, ...], dict[str, str]] = {}

    def candidates(self, tag: str, ident: str | None, classes: Iterable[str]) -> list[Candidate]:
        """The rules that can match an element, by its tag, id and classes, in set order.

        Parameters
        ----------
        tag : str
            The element's tag.
        ident : str or None
            Its id.
        classes : iterable of str
            Its distinct class names.

        Returns
        -------
        list of Candidate
            ``(position, rule, selector)`` triples, by position.

        Examples
        --------
        >>> from vecscript.model.attributes.rules import RuleSet, parse_css
        >>> rules = RuleSet(parse_css("rect { fill: red } .a { fill: blue } #x { fill: none }"))
        >>> [rule.selector for _, rule, _ in rules.candidates("rect", None, ["a"])]
        ['rect', '.a']
        """
        buckets = self.buckets
        found: list[Candidate] = []
        for key in ((TAG_KEY, tag), (UNIVERSAL_KEY, ""), *((CLASS_KEY, name) for name in classes)):
            found.extend(buckets.get(key, ()))
        if ident is not None:
            found.extend(buckets.get((ID_KEY, ident), ()))
        found.sort(key=_position)
        return found


def _position(candidate: Candidate) -> int:
    return candidate[0]


@lru_cache(maxsize=RULE_SET_CACHE_SIZE)
def _shared(rules: tuple[Rule, ...]) -> RuleSet:
    return RuleSet(rules)


def rule_set(rules: Iterable[Rule]) -> RuleSet:
    """The shared, indexed set for some rules: equal rules give the same set, so per-element memos stay valid.

    Parameters
    ----------
    rules : iterable of Rule
        The rules, in cascade order; a `RuleSet` is returned as is.

    Returns
    -------
    RuleSet
        The indexed rules.

    Examples
    --------
    >>> from vecscript.model.attributes.rules import parse_css, rule_set
    >>> rule_set(parse_css(".a { fill: red }")) is rule_set(parse_css(".a { fill: red }"))
    True
    """
    return rules if isinstance(rules, RuleSet) else _shared(tuple(rules))


def forget_rules(root: Element) -> None:
    """Drop the rules an open :func:`frozen_rules` block keeps for *root*, after its rules change.

    Parameters
    ----------
    root : Element
        The root of a tree whose sheets or attached class rules were changed.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.rules import forget_rules, frozen_rules, rules_of
    >>> doc = vs.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><style>.a{fill:red}</style></svg>')
    >>> with frozen_rules():
    ...     _ = rules_of(doc)
    ...     doc.remove(doc[0])
    ...     forget_rules(doc)
    ...     len(rules_of(doc))
    0
    """
    cache = _FROZEN.get()
    if cache is not None:
        cache.pop(id(root), None)


def rules_of(root: Element) -> RuleSet:
    """Collect the rules of every ``<style>`` element under an element.

    Rules a document attaches to its root by class name (its theme's role styles) come first, for the
    classes the tree uses, so measuring before output sees the same styles as the output. A tree outside
    any ``<svg>`` uses the role styles of the theme in effect (an active ``with theme:`` block, else the
    default theme), so a layout built before it joins a document measures themed text at its role's size.

    Parameters
    ----------
    root : Element
        The element to search, including itself.

    Returns
    -------
    RuleSet
        The rules in document order, indexed; equal rules give the same shared set.

    See Also
    --------
    parse_css : Parse a single sheet.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.rules import rules_of
    >>> doc = vs.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><style>.a{fill:red}</style></svg>')
    >>> [rule.selector for rule in rules_of(doc)]
    ['.a']
    """
    cache = _FROZEN.get()
    known = cache.get(id(root)) if cache is not None else None
    if known is not None and known[0] is root:
        return known[1]
    marker, attached = shape_generation(), root.__dict__.get(ROOT_RULES)
    if attached is None and root.tag != "svg":
        attached = _loose_rules()
    kept = root.__dict__.get(RULES_KEPT)
    if kept is not None and kept[0] is marker and kept[1] is attached:
        shared: RuleSet = kept[2]
    else:
        shared = _collect(root, attached or {})
        root.__dict__[RULES_KEPT] = (marker, attached, shared)
    if cache is not None:
        cache[id(root)] = (root, shared)
    return shared


def rules_for(element: Element, rules: Iterable[Rule] | None = None) -> RuleSet:
    """The rules that style *element*: its tree's rules, with the role rules of the theme side its nearest scope
    shows.

    An element inside a scope (an :attr:`~vecscript.Element.theme` or :attr:`~vecscript.Element.color_scheme` of
    its own or of an ancestor) takes its roles from the side that scope shows, as the written file does: the scope's
    role rules outrank the document's. Outside any scope, and in a scope that shows the document's own theme, these
    are the tree's rules (:func:`rules_of`). A document-wide :attr:`~vecscript.Document.color_scheme` is applied
    when the document is written, so it does not change them.

    Parameters
    ----------
    element : Element
        The element to style.
    rules : iterable of Rule, optional
        The rules of its tree. Defaults to None, which collects them from its root.

    Returns
    -------
    RuleSet
        The indexed rules; the same set for every element shown in the same side of the same tree.

    See Also
    --------
    rules_of : The rules of a whole tree.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.rules import rules_for, rules_of
    >>> doc = vs.Document(theme="sketch")
    >>> plain = doc.text("a", x=0, y=10).as_role("caption")
    >>> dark = doc.group(vs.text("b", x=0, y=30).as_role("caption"), color_scheme="dark")[0]
    >>> rules_for(plain) is rules_of(doc.root), rules_for(dark) is rules_of(doc.root)
    (True, False)
    >>> plain.computed("font-family") == dark.computed("font-family")
    False
    """
    base = rules_of(element.root) if rules is None else rule_set(rules)
    if not _SCOPED[0]:
        return base
    if isinstance(base, _ScopedSet):
        base = base.tree
    look = _look(element)
    return base if look is None else _scoped_set(base, look)


def note_scopes() -> None:
    """Record that an element of some tree has a theme or color scheme of its own, so :func:`rules_for` looks for
    scopes from now on.

    Examples
    --------
    >>> from vecscript.model.attributes.rules import note_scopes
    >>> note_scopes()
    """
    _SCOPED[0] = True


def _loose_rules() -> dict[str, list[Rule]]:
    """The role rules of the theme in effect, for a tree that is not in a document."""
    from ..theme.sheet import role_rules
    from ..theme.theme import Theme

    return role_rules(Theme.current())


def _collect(root: Element, by_class: dict[str, list[Rule]]) -> RuleSet:
    """The rules of every ``<style>`` under *root*, after the attached class rules the tree uses."""
    sheets: list[str] = []
    used: set[str] = set()
    for element in root.iter():
        if element.tag == "style":
            sheets.append(_imported("".join(c for c in element.children if isinstance(c, str)),
                                    root.__dict__.get("_source_path")))
        if by_class:
            used.update(str(element.attributes.get("class", "")).split())
    rules = [rule for name in sorted(used & by_class.keys()) for rule in by_class[name]]
    for css in sheets:
        rules.extend(_parse_css(css, len(rules)))
    return rule_set(rules)


def _look(element: Element) -> Theme | None:
    """The side whose role rules style *element* by its nearest scope, or None for its tree's own rules; kept on each
    element walked until the tree changes; while a tree is written its theme sheet styles the scopes instead."""
    marker = shape_generation()
    kept = element.__dict__.get(SCOPE_LOOK)
    if kept is not None and kept[0] is marker:
        return kept[1]  # type: ignore[no-any-return]
    from ..theme.scopes import scopes_marked

    if scopes_marked():
        return None
    walked: list[Element] = []
    found: Theme | None = None
    node: Element | None = element
    while node is not None:
        kept = node.__dict__.get(SCOPE_LOOK)
        if kept is not None and kept[0] is marker:
            found = kept[1]
            break
        walked.append(node)
        attributes = node.attributes
        if SCOPE_THEME_KEY in attributes or attributes.get(SCOPE_SCHEME_KEY):
            found = _scope_look(node)
            break
        node = node.parent
    for node in walked:
        node.__dict__[SCOPE_LOOK] = (marker, found)
    return found


def _scope_look(scope: Element) -> Theme | None:
    """The side *scope* shows (:func:`~vecscript.model.theme.theme.styled_side`), or None when its tree's attached
    role rules are that side's already, or its tree has none."""
    from ..theme.sheet import role_rules
    from ..theme.theme import styled_side

    root = scope.root
    attached = root.__dict__.get(ROOT_RULES)
    if attached is None and root.tag != "svg":
        attached = _loose_rules()
    if not attached:
        return None
    look = styled_side(scope)
    return None if role_rules(look) is attached else look


_SCOPED: list[bool] = [False]
"""Whether any element has had a theme or color scheme of its own: until then, :func:`rules_for` skips the search."""
_SCOPED_SETS: dict[tuple[int, int], tuple[RuleSet, Theme, _ScopedSet]] = {}
"""Rule sets with a side's role rules added, by the ids of the tree's set and the side, which are kept with them."""


class _ScopedSet(RuleSet):
    """A tree's rules with a scope's role rules added; *tree* is the tree's own set."""

    def __init__(self, rules: Iterable[Rule], tree: RuleSet) -> None:
        super().__init__(rules)
        self.tree = tree


def _scoped_set(base: RuleSet, look: Theme) -> _ScopedSet:
    """*base* with the role rules of *look*, each as specific as its rule in a written scope."""
    key = (id(base), id(look))
    kept = _SCOPED_SETS.get(key)
    if kept is not None and kept[0] is base and kept[1] is look:
        return kept[2]
    from ..theme.sheet import role_rules

    scoped = [Rule(rule.selector, (ids, classes + SCOPE_SPECIFICITY, types), rule.order, rule.declarations)
              for group in role_rules(look).values() for rule in group
              for ids, classes, types in (rule.specificity,)]
    made = _ScopedSet([*base, *scoped], base)
    if len(_SCOPED_SETS) >= SCOPED_SET_CACHE_SIZE:
        _SCOPED_SETS.clear()
    _SCOPED_SETS[key] = (base, look, made)
    return made


def _imported(css: str, source: str | None, depth: int = 0) -> str:
    """*css* with each ``@import`` of a local sheet replaced by its text, resolved against the document's file.

    A sheet that can't be read is left out, as browsers do.
    """
    if "@import" not in css:
        return css

    def load(match: re.Match[str]) -> str:
        from pathlib import Path
        from urllib.parse import unquote, urlparse

        url = urlparse(match.group(1))
        if url.scheme not in ("", "file") or depth >= IMPORT_DEPTH:
            return ""
        path = Path(unquote(url.path.lstrip("/") if url.scheme == "file" and url.path[2:3] == ":" else url.path))
        if not path.is_absolute():
            path = (Path(source).parent if source else Path.cwd()) / path
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""
        return _imported(text, str(path), depth + 1)

    return IMPORT_RE.sub(load, css)


def set_class_rules(root: Element, rules: dict[str, list[Rule]]) -> None:
    """Attach rules by class name to *root*; :func:`rules_of` puts them first for the classes in use.

    Parameters
    ----------
    root : Element
        The root of a tree.
    rules : dict of str to list of Rule
        The rules of each class name, such as a theme's role styles.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.attributes.cascade import computed
    >>> from vecscript.model.attributes.rules import parse_css, set_class_rules
    >>> root = vs.Svg(vs.rect(0, 0, 1, 1, class_="a"))
    >>> set_class_rules(root, {"a": parse_css(".a { fill: red }")})
    >>> computed(root[0], "fill")
    'red'
    """
    object.__setattr__(root, ROOT_RULES, rules)
    forget_rules(root)
    bump()


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
