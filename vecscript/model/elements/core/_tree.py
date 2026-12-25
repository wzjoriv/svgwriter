"""
Child editing for ``Element``: append, insert, remove and text content.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Container, Iterable, Iterator, Mapping
from copy import deepcopy
from typing import TYPE_CHECKING, Any, cast, overload

from ...._internal._constants import DEFINITION_KEY, FOLLOWERS, HOVER_STYLE, LINK_WRAPPER, SAME_DEFINITION
from ...._internal._frames import PENDING_SPACE, settle_space
from ...._internal._generation import _CURRENT, _SHAPES
from ...._internal._theme_frames import THEMED
from ._categories import ContentModel
from ._constants import FILTER_INPUTS, ID_LIST_ATTRIBUTES
from ._query import id_index, note_ids, write_id

_append = list.append

if TYPE_CHECKING:
    from ....types import Child
    from ._element import C, Element

__all__ = ["TreeEditing", "check_same_document", "define_references", "document_of", "foreign_definition",
           "references_of", "refresh_from", "refresh_shared", "rename_ids", "share_definition"]


def references_of(element: Element) -> Iterator[Element]:
    """The elements *element*'s own attributes point at, inline ``style`` properties included."""
    for value in element.attributes.values():
        for item in value.values() if isinstance(value, Mapping) else (value,):
            target = getattr(item, "element", None)
            if target is not None:
                yield target
    for value in (element.__dict__.get(HOVER_STYLE) or {}).values():  # paints and filters of ``interact.hover``
        target = getattr(value, "element", None)
        if target is not None:
            yield target


def _rename_result(element: Element, old: Any, new: Any) -> None:
    """Follow a renumbered id in a filter primitive's generated ``result`` name and the inputs that read it."""
    result = element.attributes.get("result")
    if old is None or str(result) != f"{old}-out":
        return
    renamed = f"{new}-out"
    element.attributes["result"] = renamed
    scope = element
    while scope.parent is not None and scope.tag != "filter":
        scope = scope.parent
    for node in scope.iter():
        for key in FILTER_INPUTS:
            if str(node.attributes.get(key)) == str(result):
                node.attributes[key] = renamed


def foreign_definition(target: Element, root: Element) -> bool:
    """Whether *target* is a top-level definition of another document, to share with this one.

    A definition with an explicit id that this document already defines keeps this document's own.
    """
    owner = target.root
    if owner is root or owner.tag != "svg" or target.parent is None or target.parent.tag != "defs":
        return False
    source = root.__dict__.get("_clone_source")
    while source is not None:
        if source is owner:
            return False  # a copy of the owner (a snapshot, or made for rendering) has its own under the same id
        source = source.__dict__.get("_clone_source")
    return target.id is None or target._auto_id or root.get_element_by_id(target.id) is None  # type: ignore[attr-defined]


def _point_at_copy(element: Element, target: Element, root: Element) -> None:
    """Point *element* at this document's copy of *target*, a definition shared with another document."""
    copy = share_definition(target, root)
    for name, value in list(element.attributes.items()):
        if isinstance(value, Mapping):
            rebuild = cast("Callable[[dict[Any, Any]], Any]", type(value))
            element.attributes[name] = rebuild({key: _swap(item, target, copy) for key, item in value.items()})
        else:
            element.attributes[name] = _swap(value, target, copy)


def share_definition(target: Element, root: Element) -> Element:
    """This document's copy of *target*, a definition shared with another document, made on first use.

    The copy carries this document's ids; :func:`refresh_shared` brings it up to date with *target*
    before every output, so edits to the shared definition show in every document that uses it.
    """
    copies: dict[int, tuple[Element, Element]] = root.__dict__.setdefault("_foreign_definitions", {})
    entry = copies.get(id(target))
    if entry is None:
        entry = copies[id(target)] = (target, deepcopy(target))
        entry[1].__dict__[SAME_DEFINITION] = target
        root.defs.add(entry[1])  # type: ignore[attr-defined]
    return entry[1]


def refresh_shared(root: Element) -> None:
    """Bring this document's copies of shared definitions up to date with the originals."""
    copies: dict[int, tuple[Element, Element]] | None = root.__dict__.get("_foreign_definitions")
    if not copies:
        return
    done: set[int] = set()
    while pending := [key for key in copies if key not in done]:
        for key in pending:
            done.add(key)
            source, copy = copies[key]
            if copy.root is root:
                _refresh(copy, source, root)


def _refresh(copy: Element, source: Element, root: Element) -> None:
    """Rewrite *copy* from *source*'s current state, keeping the ids this document gave it."""
    from ._element import Element

    fresh = source.clone()
    old, new = list(copy.iter())[1:], list(fresh.iter())[1:]
    if len(old) == len(new) and all(a.tag == b.tag for a, b in zip(old, new, strict=True)):
        results: dict[str, Any] = {}
        for before, after in zip(old, new, strict=True):
            if after._auto_id and "id" in before.attributes:
                after.attributes["id"] = before.attributes["id"]
                object.__setattr__(after, "_id_owner", root)
                if "result" in after.attributes and "result" in before.attributes:
                    results[str(after.attributes["result"])] = before.attributes["result"]
                    after.attributes["result"] = before.attributes["result"]
        for node in new:
            for key in FILTER_INPUTS:
                if str(node.attributes.get(key)) in results:
                    node.attributes[key] = results[str(node.attributes[key])]
    keep = copy.attributes.get("id") if source._auto_id else source.attributes.get("id")
    copy.attributes = fresh.attributes
    if keep is not None:
        copy.attributes["id"] = keep
    for child in copy.children:
        if isinstance(child, Element):
            child.parent = None
    copy.children = []
    _localize(copy, root)
    for child in fresh.children:
        if isinstance(child, Element):
            child.parent = None
        copy.add(child)


def refresh_from(copy: Element, source: Element, root: Element) -> None:
    """Rewrite *copy*, a definition in *root*'s document, from *source*'s state, keeping the ids it has."""
    _refresh(copy, source, root)


def define_references(element: Element, root: Element) -> None:
    """Number *element*'s generated id in *root*'s document and move the definitions it references into ``<defs>``."""
    _localize(element, root)


def rename_ids(subtree: Element, nodes: Iterable[Element], taken: Container[str], *, root: Element | None = None,
               suffixes: dict[str, int] | None = None) -> dict[str, str]:
    """Give each of *nodes* whose id is already in use a fresh ``<id>-<n>``, and point *subtree*'s references at it.

    An id is in use when *taken* holds it, when a node of *subtree* outside *nodes* has it, or when an earlier
    node of *nodes* kept it. References written as text follow: ``url(#a)``, ``#a``, ``begin="a.click"`` and
    the id lists of ``aria-labelledby`` and its kind, and in ``<style>`` sheets ``#a`` selectors and ``url(#a)``
    (a color such as ``#fff`` stays); throughout *subtree* for an id *taken* holds, and only
    inside the child of *subtree* holding the node for an id used within *subtree*, so references to the
    first holder stay. References held as elements follow by themselves.

    Parameters
    ----------
    subtree : Element
        The tree holding *nodes* and the references to rewrite.
    nodes : iterable of Element
        The elements of *subtree* that may be renamed, in order; the first holder of an id keeps it.
    taken : container of str
        Ids used outside *subtree*.
    root : Element, optional
        The document root whose id index records the renames; None for a tree outside a document.
    suffixes : dict of str to int, optional
        The next number to try for each id, kept across calls so repeated renames count on.

    Returns
    -------
    dict of str to str
        Each renamed id and its new name.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.elements.core import rename_ids
    >>> icon = vs.io.parse('<g><circle id="dot" r="2"/><use href="#dot"/></g>')
    >>> rename_ids(icon, icon.iter(), {"dot"})
    {'dot': 'dot-2'}
    >>> 'id="dot-2"' in icon.to_string() and 'href="#dot-2"' in icon.to_string()
    True
    """
    chosen = [node for node in nodes if "id" in node.attributes]
    inside = {id(node) for node in chosen}
    used = {str(node.attributes["id"]) for node in subtree.iter() if id(node) not in inside and "id" in node.attributes}
    counts = {} if suffixes is None else suffixes
    renamed: dict[str, str] = {}
    scopes: dict[int, tuple[Element, dict[str, str]]] = {}
    for node in chosen:
        old = str(node.attributes["id"])
        if old not in taken and old not in used:
            used.add(old)
            continue
        count = counts.get(old, 2)
        while f"{old}-{count}" in taken or f"{old}-{count}" in used:
            count += 1
        new = f"{old}-{count}"
        counts[old] = count + 1
        used.add(new)
        scope = subtree if old in taken else _top_child(subtree, node)
        scopes.setdefault(id(scope), (scope, {}))[1].setdefault(old, new)
        renamed.setdefault(old, new)
        if root is None:
            node.attributes["id"] = new
        else:
            write_id(root, node, new)
    for scope, names in scopes.values():
        _follow_renames(scope, names)
    return renamed


def _rename_copies(subtree: Element, root: Element, index: dict[str, Element] | None) -> None:
    """Give the ids a cloned *subtree* brought along fresh ones where *root*'s document or the subtree already uses them.

    *index* is *root*'s id index from before the subtree was placed, or None to walk the document.
    """
    flagged = [node for node in subtree.iter()
               if node.__dict__.pop("_copied_id", False) and not node._auto_id and "id" in node.attributes]
    if not flagged:
        return
    if index is None:
        inside = {id(node) for node in subtree.iter()}
        taken: Container[str] = {str(node.attributes["id"]) for node in root.iter()
                                 if id(node) not in inside and "id" in node.attributes}
        suffixes: dict[str, int] = {}
    else:
        taken = index
        owner, suffixes = root.__dict__.get("_id_suffixes", (None, {}))
        if owner is not index:
            suffixes = {}
            root.__dict__["_id_suffixes"] = (index, suffixes)
        flagged = [node for node in flagged if index.get(str(node.attributes["id"])) is not node]
    rename_ids(subtree, flagged, taken, root=root, suffixes=suffixes)


def _warn_shared_ids(subtree: Element, root: Element, index: dict[str, Element] | None) -> None:
    """Warn for each id set by hand in the just-placed *subtree* that an element outside it already holds.

    *index* is *root*'s id index from before the subtree was placed, or None; it is made again (the subtree
    included) only when the subtree carries such an id, and later appends keep it current.
    """
    inside: set[int] | None = None
    for node in subtree.iter() if subtree.children else (subtree,):
        if node._auto_id or "id" not in node.attributes:
            continue
        if index is None:
            index = id_index(root, rebuild=True)
            if index is None:
                return
        key = str(node.attributes["id"])
        held = index.get(key)
        if held is None or held is node:
            continue
        if inside is None:
            inside = {id(child) for child in subtree.iter()}
        if id(held) in inside or held.root is not root:
            continue
        import warnings

        from ...._internal._errors import DuplicateIdWarning
        from ...._internal._losses import outside_stacklevel

        warnings.warn(f"id {key!r} is already held by a <{held.tag}>, so the document holds it twice and #{key} "
                      f"finds the first; give the <{node.tag}> another id", DuplicateIdWarning,
                      stacklevel=outside_stacklevel())


def _top_child(subtree: Element, node: Element) -> Element:
    """The child of *subtree* that holds *node*, or *node* when it is *subtree*."""
    while node.parent is not None and node.parent is not subtree and node is not subtree:
        node = node.parent
    return node


def _follow_renames(scope: Element, renamed: Mapping[str, str]) -> None:
    """Point the references written as text inside *scope* at the *renamed* ids."""
    import re

    names = "|".join(re.escape(old) for old in sorted(renamed, key=len, reverse=True))
    link = re.compile(rf"(url\(\s*#|^#)({names})(?=\s*\)|$)")
    timing = re.compile(rf"(^|[;\s])({names})(?=\.)")
    for node in scope.iter():
        if node.tag == "style" and renamed:
            css = node.text_content
            if isinstance(css, str) and "#" in css:
                rewritten = _rename_css(css, renamed)
                if rewritten != css:
                    node.text_content = rewritten
        for key, value in list(node.attributes.items()):
            if not isinstance(value, str):
                continue
            if key in ID_LIST_ATTRIBUTES:
                text = " ".join(renamed.get(part, part) for part in value.split())
            else:
                text = link.sub(lambda m: m.group(1) + renamed[m.group(2)], value)
                if key in ("begin", "end"):
                    text = timing.sub(lambda m: m.group(1) + renamed[m.group(2)], text)
            if text != value:
                node.attributes[key] = text


def _rename_css(css: str, renamed: Mapping[str, str]) -> str:
    """*css* with the ``#id`` selectors and ``url(#id)`` references of *renamed* ids pointed at the new names.

    Only selectors (the text before a ``{``) take ``#id``, so a color such as ``#fff`` is left alone.
    """
    import re

    names = "|".join(re.escape(old) for old in sorted(renamed, key=len, reverse=True))
    selector = re.compile(rf"#({names})(?![\w-])")
    url = re.compile(rf"(url\(\s*#)({names})(?=\s*\))")
    parts = re.split(r"([{};])", css)
    out: list[str] = []
    for index, part in enumerate(parts):
        if index + 1 < len(parts) and parts[index + 1] == "{":
            part = selector.sub(lambda m: "#" + renamed[m.group(1)], part)
        elif part not in ("{", "}", ";"):
            part = url.sub(lambda m: m.group(1) + renamed[m.group(2)], part)
        out.append(part)
    return "".join(out)


def _unnumber(subtree: Element, root: Element) -> None:
    """Park the process-numbered generated ids of *subtree* under names no document uses.

    They are about to be numbered within *root*'s document one by one; a number taken from the process-wide
    counter could otherwise be held by a sibling not yet renumbered, which made the result (and swaps of two
    ids) depend on how many ids earlier documents drew.
    """
    for position, node in enumerate(subtree.iter()):
        if node._auto_id and node._id_owner is not root and "id" in node.attributes:
            old = node.attributes["id"]
            write_id(root, node, f"{old}~{position}")
            _rename_result(node, old, node.attributes["id"])


def _localize(element: Element, root: Element) -> None:
    """Number *element*'s generated id within *root*'s document and collect what it references."""
    if element._auto_id and element._id_owner is not root:
        object.__setattr__(element, "_id_owner", root)
        old = element.attributes.get("id")
        write_id(root, element, root._auto_id_for(element.tag or "el", element))
        _rename_result(element, old, element.attributes["id"])
    for target in list(references_of(element)):
        if target.parent is None and target is not root:
            twin = _equal_definition(target, root)
            if twin is not None and _repoint(element, target, twin):
                target.__dict__[SAME_DEFINITION] = twin
                continue
            root.defs.add(target)  # type: ignore[attr-defined]
        elif foreign_definition(target, root):
            _point_at_copy(element, target, root)


_SHAREABLE = frozenset({"marker", "linearGradient", "radialGradient", "pattern", "filter"})
"""The definitions that are written once when equal ones are added: what presets build again for every use."""


def _definition_text(element: Element) -> str:
    """*element* as text with its generated ids and its own name masked, so two equal definitions compare equal.

    The definition's own id is a name, not content: a generated one equals a named one that draws the same
    (a gradient a reopened component rebuilds equals the one the file already holds).
    """
    import re

    text = str(element)
    ids = sorted({str(n.attributes["id"]) for n in element.iter()
                  if "id" in n.attributes and (n._auto_id or n is element)}, key=len, reverse=True)
    if ids:
        text = re.sub(r"(?<![\w-])(?:" + "|".join(map(re.escape, ids)) + r")(?![\w])", "#id", text)
    return text


def _equal_definition(target: Element, root: Element) -> Element | None:
    """The definition already in *root*'s ``<defs>`` that *target* equals, or None.

    Only a shareable definition with a generated id is compared (an id given by hand is kept as asked),
    so the same preset used by three lines is written once. A definition carrying a ``DEFINITION_KEY`` (an
    icon's symbol) is matched by that key, or by its id and text (a reopened file's copy of it).
    """
    key = target.__dict__.get(DEFINITION_KEY)
    if key is not None:
        return _keyed_twin(target, key, root)
    if target.tag not in _SHAREABLE or not target._auto_id:
        return None
    candidates = [c for c in root.defs.children if getattr(c, "tag", None) == target.tag]  # type: ignore[attr-defined]
    if not candidates:
        return None
    wanted = _definition_text(target)
    return next((c for c in candidates if _definition_text(c) == wanted), None)  # type: ignore[arg-type]


def _keyed_twin(target: Element, key: object, root: Element) -> Element | None:
    """The definition in *root*'s ``<defs>`` with *target*'s key, or with its id and text (which then takes the key)."""
    ident = target.attributes.get("id")
    same: list[Element] = []
    for candidate in root.defs.children:  # type: ignore[attr-defined]
        if getattr(candidate, "tag", None) != target.tag:
            continue
        if candidate.__dict__.get(DEFINITION_KEY) == key:
            return candidate  # type: ignore[no-any-return]
        if ident is not None and candidate.attributes.get("id") == ident:
            same.append(candidate)
    wanted = _definition_text(target) if same else ""
    for candidate in same:
        if DEFINITION_KEY not in candidate.__dict__ and _definition_text(candidate) == wanted:
            candidate.__dict__[DEFINITION_KEY] = key
            return candidate
    return None


def _repoint(element: Element, target: Element, twin: Element) -> bool:
    """Point *element*'s attributes at *twin* instead of *target*; whether any attribute referred to *target*."""
    done = False
    for name, value in list(element.attributes.items()):
        if isinstance(value, Mapping):
            continue
        swapped = _swap(value, target, twin)
        if swapped is not value:
            element.attributes[name] = swapped
            done = True
    return done


def adopt_definitions(root: Element) -> None:
    """Point references under *root* at *root*'s own definitions where they point into another document.

    A copy of a document (a baked animation) holds copies of its definitions under the same ids, while the
    elements copied into it can still point at the originals; each such reference moves to the definition
    of the same id and tag in *root*, so it follows when *root* numbers its ids.

    Parameters
    ----------
    root : Element
        The root of the document whose references are checked.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.elements.core import adopt_definitions
    >>> doc = vs.Document(10, 10)
    >>> _ = doc.add(vs.rect(0, 0, 5, 5, fill=vs.LinearGradient.horizontal("red", "blue")))
    >>> copy = doc.root.clone()
    >>> _ = copy.add(doc.root[-1].clone())
    >>> copy[-1].fill.element.root is copy
    False
    >>> adopt_definitions(copy)
    >>> copy[-1].fill.element.root is copy
    True
    """
    for element in root.iter():
        for target in list(references_of(element)):
            if target.root is root or not target.id:
                continue
            twin = root.get_element_by_id(str(target.id))  # type: ignore[attr-defined]
            if twin is not None and twin.tag == target.tag:
                _repoint(element, target, twin)


def document_of(element: Element) -> Element | None:
    """The root ``<svg>`` of the document holding *element*, or None when it is in no document."""
    from ...._internal._tree import cursor_of

    root = element.root
    return root if root.tag == "svg" and cursor_of(root) is not None else None


def check_same_document(element: Element, destination: Element) -> None:
    """Raise when *element* lives in a document other than *destination*'s."""
    home = document_of(element)
    if home is None:
        return
    target = document_of(destination)
    if target is not None and target is not home:
        from ...._internal._errors import OtherDocumentError

        raise OtherDocumentError(
            f"<{element.tag}> is already in another document; add {element.tag}.clone() for a copy, "
            "or remove it from the other document first")


def _swap(value: Any, target: Element, copy: Element) -> Any:
    """*value* pointing at *copy* instead of *target*; other values unchanged."""
    if getattr(value, "element", None) is target and dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.replace(value, element=copy)
    return value


if TYPE_CHECKING:
    from ._host import ElementHost as _Host
else:
    _Host = object


class TreeEditing(_Host):
    """Adding, inserting and removing children; mixed into :class:`~vecscript.model.elements.Element`."""

    __slots__ = ()

    @overload
    def add(self, child: C, /) -> C: ...
    @overload
    def add(self, first: C, second: C, /, *more: C) -> list[C]: ...
    def add(self, *children: Any) -> Any:
        """Add child elements or text nodes at the end and return them.

        Anything :meth:`Document.add <vecscript.Document.add>` accepts is converted the same way
        (documents, matplotlib figures, graphs, numpy arrays, PIL images, ``_repr_svg_`` objects; see
        ``vs.registry.converter``), and the converted element is returned.
        An element that already has a parent is moved within its document. Elements
        referenced by the child but not yet placed are collected into the root ``<defs>``;
        definitions of another document are shared, written in both.

        Parameters
        ----------
        *children : Element or str
            The children to add, in order.

        Returns
        -------
        Element or str or list of Element or str
            The added child for one child (the converted element for a foreign object), or a list
            of the added children for several.

        Raises
        ------
        TypeError
            If no child is given, the content model forbids a child, or no converter reads it.
        OtherDocumentError
            If the child is already in another document; add a ``clone()`` instead.

        See Also
        --------
        insert : Add a child at a given position.
        add_all : Add the children of an iterable.

        Examples
        --------
        >>> import vecscript as vs
        >>> g = vs.group()
        >>> g.add(vs.circle(0, 0, 1)).tag
        'circle'
        >>> [child.tag for child in g.add(vs.rect(0, 0, 1, 1), vs.line(0, 0, 1, 1))]
        ['rect', 'line']
        """
        if len(children) == 1:
            return self._add(children[0])
        if not children:
            raise TypeError("add() needs at least one child")
        return [self._add(child) for child in children]

    def _add(self, child: C) -> C:
        """Add one child at the end and return it; subclasses extend this, not :meth:`add`."""
        from ._element import Element

        if not isinstance(child, (str, Element)):
            from ...._document.ingest import to_element

            child = to_element(child)
        if isinstance(child, str):
            if ContentModel.TEXT not in self.content_model:
                raise TypeError(f"<{self.tag}> cannot contain text")
        else:
            if ContentModel.ELEMENTS not in self.content_model:
                raise TypeError(f"<{self.tag}> cannot contain elements")
            wrapper = child.parent
            if wrapper is not None and wrapper.parent is None and LINK_WRAPPER in wrapper.__dict__:
                self.add(wrapper)
                return child  # type: ignore[return-value]
            if child.parent is not None:
                check_same_document(child, self)  # type: ignore[arg-type]
                child.parent.remove(child)
            child.parent = cast("Element", self)
            from ...._internal._page import adopt_page_lengths, page_unit

            adopt_page_lengths(child, page_unit(cast("Element", self)))
            if PENDING_SPACE in child.__dict__:  # made from points of another element (see _frames)
                settle_space(child)
        _append(self.children, child)  # the tracked list's append, without its extra call
        _CURRENT[0] = _SHAPES[0] = None
        if isinstance(child, Element):
            self._define_references(child)
            for follower in child.__dict__.pop(FOLLOWERS, ()):  # layers isolated before the child had a parent
                self.add(follower)
        return child

    def _define_references(self, subtree: Element) -> None:
        """Move unplaced elements referenced from *subtree* into the root's ``<defs>``."""
        root = self.root
        if root.tag != "svg":
            return
        index = id_index(root)
        _rename_copies(subtree, root, index)
        _warn_shared_ids(subtree, root, index)
        _unnumber(subtree, root)
        note_ids(root, id_index(root), subtree.iter())
        for element in subtree.iter():
            _localize(element, root)
        if THEMED[0]:
            from ...theme.theme import follow_theme

            follow_theme(subtree)

    def add_all(self, children: Iterable[C]) -> list[C]:
        """Add every child in *children* at the end and return them as a list.

        Parameters
        ----------
        children : iterable of Element or str
            The children to add, in order.

        Returns
        -------
        list of Element or str
            The added children (converted elements for foreign objects).

        Examples
        --------
        >>> import vecscript as vs
        >>> g = vs.group()
        >>> len(g.add_all([vs.circle(0, 0, 1), vs.circle(1, 1, 1)])), len(g)
        (2, 2)
        """
        return [self._add(child) for child in children]

    def insert(self, index: int, child: C) -> C:
        """Insert a child at *index* and return it.

        Parameters
        ----------
        index : int
            Position among the children.
        child : Element or str
            The child to insert.

        Returns
        -------
        Element or str
            The inserted child.

        Examples
        --------
        >>> import vecscript as vs
        >>> g = vs.group(vs.circle(0, 0, 1))
        >>> _ = g.insert(0, vs.rect(0, 0, 1, 1))
        >>> [c.tag for c in g]
        ['rect', 'circle']
        """
        followers = child.__dict__.pop(FOLLOWERS, ()) if hasattr(child, "__dict__") else ()
        child = self.add(child)
        self.children.insert(index, self.children.pop())
        for offset, follower in enumerate(followers, 1):
            self.insert(index + offset, follower)
        return child

    def remove(self, child: Child | None = None) -> None:
        """Remove a child, or with no argument remove this element from its parent.

        Parameters
        ----------
        child : Element or str, optional
            The child to remove. Defaults to None, which removes this element from its parent.

        Raises
        ------
        ValueError
            If the child is not present, or this element has no parent.

        Examples
        --------
        >>> import vecscript as vs
        >>> c = vs.circle(0, 0, 1)
        >>> g = vs.group(c)
        >>> g.remove(c)
        >>> len(g)
        0
        >>> _ = g.add(c)
        >>> c.remove()
        >>> c.parent is None
        True
        """
        from ._element import Element

        if child is None:
            parent = cast("Element", self).parent
            if parent is None:
                raise ValueError(f"<{cast('Element', self).tag}> has no parent to remove it from")
            parent.remove(cast("Element", self))
            return
        self.children.remove(child)
        if isinstance(child, Element):
            child.parent = None

    def clear(self) -> None:
        """Remove and detach every child.

        Examples
        --------
        >>> import vecscript as vs
        >>> g = vs.group(vs.circle(0, 0, 1))
        >>> g.clear()
        >>> len(g)
        0
        """
        from ._element import Element

        for child in self.children:
            if isinstance(child, Element):
                child.parent = None
        self.children.clear()

    @property
    def text_content(self) -> str:
        """All character data below this element, in document order (the DOM ``textContent``).

        Assigning replaces every child with the single string.

        Examples
        --------
        >>> import vecscript as vs
        >>> t = vs.text("Hello world")
        >>> t[6:].fill = "red"
        >>> t.text_content
        'Hello world'
        >>> title = vs.Title("Old")
        >>> title.text_content = "New"
        >>> str(title)
        '<title>New</title>'
        """
        return "".join(c if isinstance(c, str) else c.text_content for c in self.children)

    @text_content.setter
    def text_content(self, value: str) -> None:
        self.clear()
        if value:
            self.add(value)  # type: ignore[arg-type]
