"""
Component data in SVG files: written next to the plain SVG an element draws, read back into the class.

An element whose class is a component (see ``vecscript._internal._component``) is written as the plain SVG it
draws plus four attributes in the vecscript namespace: ``vecscript:component`` (the saved class name),
``vecscript:bases`` (its component ancestors, nearest first), ``vecscript:params`` (the constructor arguments as
JSON) and ``vecscript:hash`` (a fingerprint of the plain content). Saving rebuilds the object from the
parameters first and records nothing when the rebuilt object draws differently (with a warning when its
drawing was edited after it was drawn, other than through ``parts``); opening rebuilds it only
when the fingerprint still matches and the rebuilt object draws exactly what the file shows. Every other
case opens the plain SVG, so the drawing never changes.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import math
import re
import warnings
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, Final

from ..._internal._component import (
    CALL,
    CHILD_STATES,
    COMPONENTS,
    MADE_BY,
    FunctionComponent,
    Maker,
    constructor_signature,
    core_class,
    current_parameters,
    find_maker,
    maker_of,
)
from ..._internal._constants import (
    COMPONENT_ATTRIBUTES,
    COMPONENT_LIMITS,
    COMPONENT_NS,
    COMPONENT_NS_BASE,
    COMPONENT_VERSION,
    DEFAULT_PRECISION,
    FILE_THEME_KEY,
    INK_ROLE,
    KEPT_ATTRIBUTES,
    LETTERING_ROLE,
    NOTEBOOK_FILTER_CLASS_RE,
    NOTEBOOK_SCOPE_RE,
    RESHAPED_KEY,
    ROLE_CLASS_PREFIX,
    ROLE_FILTER_KEY,
    SCOPE_CLASS_PREFIX,
    SCOPE_ROLE,
    SVG_NS,
    URL_REFERENCE_RE,
)
from ..._internal._errors import ComponentWarning, UnknownNameError
from ..._internal._generation import generation, set_generation
from ..._internal._lazy import lazy_numpy
from ..._internal._losses import outside_stacklevel
from ..._internal._numbers import format_number
from ..._internal._parts import OWN_PARTS, PARTS, apply_edits, edited, saved_edits
from ..._internal._tree import resolve
from ...model.attributes.names import PRESENTATION_ATTRIBUTES
from ...model.color import NAMED_COLORS, Color, parse_color
from ...model.color.colormap import Colormap
from ...model.elements.core import Element
from ...model.units import Length
from ._constants import COMPONENT_SAVED, COMPONENT_TOLERANCE
from ._markup import split_name

if TYPE_CHECKING:
    import numpy as np

    from ...model.theme.theme import Theme
else:
    np = lazy_numpy(globals())

__all__ = ["MIGRATIONS", "build", "canonical", "fingerprint", "is_component_uri", "restore", "save_data", "warn_notes"]

MIGRATIONS: dict[int, Callable[[dict[str, str]], dict[str, str]]] = {}
"""Upgrades of one element's component data from format version *n* to *n + 1*, by *n*.

The data is the dict of the element's vecscript attributes (``component``, ``bases``, ``params``, ``hash``). A
file written in an older format is upgraded step by step before it is read; one with no upgrade, or a newer
one, opens as plain SVG.
"""

_KEYS: Final = {f"{{{COMPONENT_NS}}}{name}": name for name in COMPONENT_ATTRIBUTES}
_NAME_RE: Final = re.compile(r"[A-Za-z_][\w.\-<>]*\Z")
_HASH_RE: Final = re.compile(r"[0-9a-f]{16}\Z")
_TOKEN_RE: Final = re.compile(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|([A-Za-z_]+)|([^\s,])")
_REFERENCE_RE: Final = re.compile(r"url\(\s*['\"]?#[^)]*\)")
_FREE: Final = PRESENTATION_ATTRIBUTES | {"class", "style", "transform"}
"""Attributes of the component itself left out of the fingerprint: moving or restyling it keeps it a component."""
_SKIPPED: Final = frozenset({"id", "href"})
_ROLE_CORNERS: Final = frozenset({"rx", "ry"})
"""Corner radii a theme writes on role elements that lack them (a rounded ``card``); a redraw outside the theme
has none, so checking that a redraw matches leaves them out (the fingerprint keeps them)."""
_PAINTS: Final = frozenset({"fill", "stroke"})
_FALLBACK_RE: Final = re.compile(r"(url\([^)]*\))\s+\S+\s*\Z")
"""A paint reference followed by the solid color a notebook output adds for viewers without the paint server."""
_DIGITS: Final = 2
"""Decimals numbers are compared at, so writing at another precision still matches."""
_DTYPES: Final = frozenset("biufM")
"""Array kinds saved as data: numbers, and datetimes (written as ISO text)."""
_MARKUP_DEPTH: ContextVar[int] = ContextVar("component_markup_depth", default=0)


class _Unsupported(Exception):
    """A parameter value that has no data form."""


class _Damaged(Exception):
    """Saved component data that is not valid."""


def is_component_uri(uri: str) -> bool:
    """Whether *uri* is the vecscript namespace (any format version)."""
    return uri.startswith(COMPONENT_NS_BASE)


def _number(text: str) -> str:
    value = round(float(text), _DIGITS)
    if not math.isfinite(value):
        return text
    return format_number(value, _DIGITS)


def _value(name: str, value: str, numbers: list[float] | None) -> str:
    if value.startswith("#"):
        return "#"
    value = _REFERENCE_RE.sub("url(#)", value)
    tokens = []
    for number, word, other in _TOKEN_RE.findall(value):
        if number and numbers is not None and math.isfinite(float(number)):
            numbers.append(float(number))
            tokens.append("0")
        else:
            tokens.append(_number(number) if number else word or other)
    return " ".join(tokens)


def _free(key: str) -> bool:
    """Whether the component's own attribute *key* is left out of the comparison (style, place, metadata)."""
    if ":" in key or key.startswith("{"):
        return True
    return key in _SKIPPED or key in _FREE


def _adopt(rebuilt: Element, source: Element) -> None:
    """Give *rebuilt* the style, placement and metadata attributes of *source* (its geometry stays its own)."""
    for key in [key for key in rebuilt.attributes if _free(key)]:
        del rebuilt.attributes[key]
    rebuilt.attributes.update({key: value for key, value in source.attributes.items() if _free(key)})


def _unthemed(node: Element) -> Element:
    """A copy of *node* without the filters role effects gave it for the output being written."""
    copy = node.clone()
    for original, copied in zip(node.iter(), copy.iter(), strict=True):
        if copied.__dict__.pop(ROLE_FILTER_KEY, None) and original.__dict__.get(ROLE_FILTER_KEY):
            copied.attributes.pop("filter", None)
    return copy


def _released(node: Element) -> Element:
    """A copy of a reopened *node* without the filters a theme gave its role elements (the theme adds them again).

    A role's filter is written as the ``filter`` attribute; a filter in the inline ``style`` is the element's
    own (a text effect, say), which beats the role, so it stays.
    """
    copy = node.clone()
    for element in copy.iter():
        if "filter" in element.attributes and any(name.startswith(ROLE_CLASS_PREFIX) for name in element.classes):
            del element.attributes["filter"]
    return copy


def _text(text: str | None) -> str:
    return " ".join(text.split()) if text else ""


_WRITTEN_CLASSES: Final = frozenset(f"{ROLE_CLASS_PREFIX}{role}" for role in (INK_ROLE, LETTERING_ROLE, SCOPE_ROLE))
"""The classes writing gives strokeless lines, unfilled text and theme scopes; write-time defaults, not edits."""


def _classes(node: ET.Element) -> tuple[list[str], bool]:
    """The node's classes without the scope a notebook output adds, and whether the output moved its filter."""
    names, filtered = [], False
    for name in node.attrib.get("class", "").split():
        if NOTEBOOK_FILTER_CLASS_RE.match(name):
            filtered = True
        else:
            plain = NOTEBOOK_SCOPE_RE.sub("", name)
            names.append(plain if plain.startswith(ROLE_CLASS_PREFIX) else name)
    return [name for name in names if name not in _WRITTEN_CLASSES and not name.startswith(SCOPE_CLASS_PREFIX)], filtered


def _has_role(classes: list[str]) -> bool:
    return any(name.startswith(ROLE_CLASS_PREFIX) for name in classes)


def _styled(node: ET.Element, classes: list[str]) -> set[str]:
    """Presentation properties a sheet or the inline style decides for *node*, so the same value as an attribute
    is only a fallback: every property for an element with a theme role, else those its ``style`` sets."""
    if _has_role(classes):
        return set(PRESENTATION_ATTRIBUTES)
    declared = node.attrib.get("style", "")
    return {part.partition(":")[0].strip() for part in declared.split(";") if ":" in part}


def _canonical(node: ET.Element, out: list[str], root: bool, corners: bool, numbers: list[float] | None,
               reshaped: frozenset[str] = frozenset()) -> None:
    classes, filtered = _classes(node)
    if reshaped and not root and reshaped.intersection(classes):
        out.append("<reshaped class=" + " ".join(classes) + ">")
        return
    out.append("<" + split_name(node.tag)[1])
    attributes = []
    styled = set() if root else _styled(node, classes)
    for key, value in node.attrib.items():
        namespace, local = split_name(key)
        if namespace not in (None, SVG_NS) or local in _SKIPPED or (root and local in _FREE):
            continue
        if local == "class":
            if not classes:
                continue
            value = " ".join(classes)
        elif local == "style" and not root and _has_role(classes):
            value = ";".join(part for part in value.split(";") if part.partition(":")[0].strip() != "filter")
            if not value.strip():
                continue
        elif local in styled and local in PRESENTATION_ATTRIBUTES:
            continue
        elif not corners and local in _ROLE_CORNERS and not root and _has_role(classes):
            continue
        elif local in _PAINTS:
            value = _FALLBACK_RE.sub(r"\1", value)
        attributes.append(f"{local}={_value(local, value, numbers)}")
    if filtered and not root and "filter" not in styled:
        attributes.append(f"filter={_value('filter', 'url(#)', numbers)}")
    out.extend(sorted(attributes))
    if _text(node.text):
        out.append('"' + _text(node.text))
    for child in node:
        _canonical(child, out, False, corners, numbers, reshaped)
        if _text(child.tail):
            out.append('"' + _text(child.tail))
    out.append(">")


def canonical(node: ET.Element, *, corners: bool = True) -> str:
    """The plain content of a component, in a form that ignores formatting, ids and its own style.

    With *corners* False, the corner radii of elements with a theme role are left out too, since the theme may
    have written them; comparing a redraw uses that form, the fingerprint the full one.
    """
    out: list[str] = []
    _canonical(node, out, True, corners, None)
    return "\x1f".join(out)


def _shape(node: ET.Element, reshaped: frozenset[str] = frozenset()) -> tuple[str, list[float]]:
    out: list[str] = []
    numbers: list[float] = []
    _canonical(node, out, True, False, numbers, reshaped)
    return "\x1f".join(out), numbers


def _matches(drawn: ET.Element, saved: ET.Element, reshaped: frozenset[str] = frozenset()) -> bool:
    """Whether a rebuilt component draws *saved*, with every number within the tolerance.

    Rounding both sides to fixed decimals would split two values that straddle a rounding boundary (one saved
    at four decimals, the redraw at full precision), so numbers are compared by distance instead. Shapes with a
    class in *reshaped* (roles a theme path effect redraws as it writes) are compared by their classes alone:
    the saved one is the theme's redrawing of the shape the component draws. The corner radii of role elements
    are compared only where the redraw sets them, since the theme may have written the saved ones.
    """
    (form, numbers), (expected, wanted) = _shape(drawn, reshaped), _shape(saved, reshaped)
    return form == expected and all(abs(a - b) <= COMPONENT_TOLERANCE for a, b in zip(numbers, wanted, strict=True)) \
        and _same_corners(drawn, saved, reshaped, True)


def _same_corners(drawn: ET.Element, saved: ET.Element, reshaped: frozenset[str], root: bool) -> bool:
    """Whether every corner radius *drawn* sets on a role element below the top is the one *saved* has."""
    classes = _classes(drawn)[0]
    if reshaped and not root and reshaped.intersection(classes):
        return True
    if not root and _has_role(classes):
        for key in _ROLE_CORNERS:
            mine = drawn.attrib.get(key)
            if mine is None:
                continue
            theirs = saved.attrib.get(key)
            try:
                if theirs is None or abs(float(mine) - float(theirs)) > COMPONENT_TOLERANCE:
                    return False
            except ValueError:
                if mine != theirs:
                    return False
    return all(_same_corners(mine, theirs, reshaped, False) for mine, theirs in zip(drawn, saved, strict=False))


def fingerprint(text: str) -> str:
    """The 16-hex-digit fingerprint of a :func:`canonical` form."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _written(element: Element, precision: int) -> ET.Element:
    """An element already in place (and arranged), parsed as it is being written."""
    from .writer import to_string

    return ET.fromstring(to_string(element, plain=True, xml_declaration=False, pretty=False, precision=precision))


def _rebuilds(cls: Any, element: Element, params: Any, reopened: Callable[[Element], Element], written: ET.Element,
              precision: int) -> bool:
    """Whether *cls* built again from *params* draws *element* as *written*.

    The copy is a check, so what it warns about (a layout overflowing) is not said again: the element itself
    warned when it was drawn.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rebuilt, _ = build(cls, _Decoder(element, reopened).decode(params))
        _adopt(rebuilt, element)
        reshaped = element.root.__dict__.get(RESHAPED_KEY) or frozenset()
        return _matches(_drawn(rebuilt, precision, element.parent), written, reshaped)


def _drawn(element: Element, precision: int, context: Element | None) -> ET.Element:
    """A rebuilt *element* as written, arranged and styled as if it sat under *context*."""
    if context is not None:
        object.__setattr__(element, "parent", context)
    try:
        text = element.to_string(plain=True, xml_declaration=False, pretty=False, precision=precision)
    finally:
        object.__setattr__(element, "parent", None)
    return ET.fromstring(text)


def _descendants(element: Element) -> Iterator[tuple[Element, list[int]]]:
    stack: list[tuple[Element, list[int]]] = [(element, [])]
    while stack:
        node, path = stack.pop()
        if path:
            yield node, path
        kids = [child for child in node.children if isinstance(child, Element)]
        stack.extend((child, [*path, index]) for index, child in enumerate(kids))


def _describe(value: object) -> str:
    if callable(value) and not isinstance(value, type):
        return "functions aren't data"
    return f"{type(value).__name__} values aren't data"


class _Encoder:
    """Turns parameter values into JSON: elements inside the object by position, others as markup, and the
    elements a link parameter names by id (``$ref``)."""

    def __init__(self, element: Element) -> None:
        self.element = element
        self.paths = {id(node): path for node, path in _descendants(element)}

    def link(self, value: Any) -> Any:
        """A link parameter's value: None, or ``{"$ref": id}`` for an element in the object's document."""
        if value is None:
            return None
        if not isinstance(value, Element):
            raise _Unsupported(f"it links to an element, not to {type(value).__name__} values")
        if value.root is not self.element.root:
            raise _Unsupported("the element it links to is not in the same document")
        return {"$ref": str(value.ensure_id())}

    def encode(self, value: Any, depth: int = 0) -> Any:
        if depth > COMPONENT_LIMITS["depth"]:
            raise _Unsupported("it nests too deeply")
        if value is None or isinstance(value, (bool, str)):
            return value
        if isinstance(value, int):
            return int(value)
        if isinstance(value, float):
            if not math.isfinite(value):
                raise _Unsupported(f"{value} is not a finite number")
            return value
        if isinstance(value, np.generic):
            return self.encode(value.item(), depth + 1)
        if isinstance(value, np.ndarray):
            if value.dtype.kind not in _DTYPES or value.size > COMPONENT_LIMITS["array"]:
                raise _Unsupported(f"{value.dtype} arrays aren't data")
            if value.dtype.kind == "f" and not np.isfinite(value).all():
                raise _Unsupported("arrays with NaN or infinity aren't data")
            if value.dtype.kind == "M":
                return {"$array": np.datetime_as_string(value).tolist(), "dtype": str(value.dtype)}
            return {"$array": value.tolist(), "dtype": str(value.dtype)}
        if isinstance(value, tuple):
            return {"$tuple": [self.encode(item, depth + 1) for item in value]}
        if isinstance(value, list):
            return [self.encode(item, depth + 1) for item in value]
        if isinstance(value, dict):
            if not all(isinstance(key, str) for key in value):
                raise _Unsupported("dicts with keys other than strings aren't data")
            body = {key: self.encode(item, depth + 1) for key, item in value.items()}
            return {"$dict": body} if any(key.startswith("$") for key in value) else body
        if isinstance(value, Element):
            path = self.paths.get(id(value))
            found: dict[str, Any] = {"$child": path} if path is not None else                 {"$element": value.to_string(xml_declaration=False, pretty=False)}
            state = {name: read(value) for name, (read, _) in CHILD_STATES.items()}
            state = {name: self.encode(data, depth + 1) for name, data in state.items() if data is not None}
            if state:
                found["state"] = state
            return found
        if isinstance(value, Color):
            if value._icc is not None:
                raise _Unsupported("ICC colors aren't data")
            return {"$color": [float(value.r), float(value.g), float(value.b), float(value.a)], "name": value.name}
        if isinstance(value, Length):
            return {"$length": [value.value, value.unit.value]}
        if isinstance(value, Colormap):
            return {"$colormap": [self.encode(color, depth + 1) for color in value.colors], "stops": list(value.stops),
                    "space": value.space, "name": value.name}
        raise _Unsupported(_describe(value))


class _Decoder:
    """Turns saved JSON back into parameter values; ``$child`` copies come from *source*'s descendants."""

    def __init__(self, source: Element, make: Callable[[Element], Element] | None = None) -> None:
        self.source = source
        self.make = make or (lambda node: node.clone())

    def child(self, path: Any) -> Element:
        if not isinstance(path, list) or not path or not all(type(index) is int for index in path):
            raise _Damaged("a child reference is not a list of positions")
        node = self.source
        for index in path:
            kids = [child for child in node.children if isinstance(child, Element)]
            if not 0 <= index < len(kids):
                raise _Damaged("a child reference points outside the object")
            node = kids[index]
        return self.make(node)

    def decode(self, value: Any, depth: int = 0) -> Any:
        if depth > COMPONENT_LIMITS["depth"]:
            raise _Damaged("the parameters nest too deeply")
        if isinstance(value, list):
            return [self.decode(item, depth + 1) for item in value]
        if not isinstance(value, dict):
            return value
        tags = [key for key in value if key.startswith("$")]
        if not tags:
            return {key: self.decode(item, depth + 1) for key, item in value.items()}
        tag = tags[0]
        body = value[tag]
        if tag == "$ref":
            found = resolve(self.source, f"#{body}") if isinstance(body, str) and body else None
            if found is None:
                raise _Damaged(f"a link names the id {body!r}, which the file does not have")
            return found
        if tag == "$tuple" and isinstance(body, list):
            return tuple(self.decode(item, depth + 1) for item in body)
        if tag == "$dict" and isinstance(body, dict):
            return {key: self.decode(item, depth + 1) for key, item in body.items()}
        if tag in ("$child", "$element"):
            if tag == "$child":
                element = self.child(body)
            elif isinstance(body, str):
                element = _markup(body)
            else:
                raise _Damaged("element markup is not text")
            state = value.get("state", {})
            if not isinstance(state, dict):
                raise _Damaged("element state is not a set of names")
            for name, data in state.items():
                if name not in CHILD_STATES:
                    raise _Damaged(f"unknown element state {name!r}")
                CHILD_STATES[name][1](element, self.decode(data, depth + 1))
            return element
        if tag == "$array":
            dtype = np.dtype(str(value.get("dtype", "float64")))
            if dtype.kind not in _DTYPES:
                raise _Damaged("an array has a type that isn't numbers or datetimes")
            array = np.array(body, dtype=dtype)
            if array.size > COMPONENT_LIMITS["array"]:
                raise _Damaged("an array is too large")
            return array
        if tag == "$color" and isinstance(body, list) and len(body) == 4:
            name = value.get("name")
            red, green, blue, alpha = (float(channel) for channel in body)
            color = Color(red, green, blue, alpha)
            if isinstance(name, str) and name.lower() in NAMED_COLORS and parse_color(name) == color.opaque:
                return parse_color(name).with_alpha(alpha)
            return color
        if tag == "$length" and isinstance(body, list) and len(body) == 2:
            from ...model.units import length

            return length(float(body[0]), str(body[1]))
        if tag in ("$colormap", "$ramp") and isinstance(body, list):
            try:
                space = {"space": str(value["space"])} if "space" in value else {}
                return Colormap([self.decode(color, depth + 1) for color in body], value.get("stops"),
                            name=value.get("name"), **space)
            except (TypeError, ValueError) as error:
                raise _Damaged(f"a colormap is not valid: {error}") from None
        raise _Damaged(f"unknown value {tag!r}")


def _markup(text: str) -> Element:
    depth = _MARKUP_DEPTH.get()
    if depth >= COMPONENT_LIMITS["markup"] or len(text) > COMPONENT_LIMITS["params"]:
        raise _Damaged("element parameters nest too deeply")
    from .parser import parse

    token = _MARKUP_DEPTH.set(depth + 1)
    try:
        return parse(text).clone()  # a copy: its saved ids give way where the document already uses them
    finally:
        _MARKUP_DEPTH.reset(token)


def _params_of(element: Element, maker: Maker) -> dict[str, Any] | None:
    """The parameters to save: the function component's call, ``to_params()``, or the recorded constructor call."""
    if isinstance(maker, FunctionComponent):
        _, args, kwargs = element.__dict__[MADE_BY]
        signature = inspect.signature(maker.function)
    else:
        to_params = getattr(element, "to_params", None)
        params = to_params() if callable(to_params) else None
        if params is not None:
            if not isinstance(params, dict):
                raise TypeError(f"{type(element).__name__}.to_params() returned {type(params).__name__}, not a dict")
            return params
        call = element.__dict__.get(CALL)
        if call is None:
            return None
        args, kwargs = call
        signature = constructor_signature(type(element))
    bound = signature.bind_partial(*args, **kwargs)
    params = {}
    for name, value in bound.arguments.items():
        kind = signature.parameters[name].kind
        if kind is inspect.Parameter.VAR_KEYWORD:
            params.update(value)
        elif kind is inspect.Parameter.VAR_POSITIONAL:
            params[name] = list(value)
        else:
            params[name] = value
    if isinstance(maker, FunctionComponent) and PARTS in element.__dict__:
        edits = saved_edits(element)
        if edits or callable(getattr(element, OWN_PARTS, None)):  # an icon also saves that its parts are its own
            params["parts"] = edits
    return params


def build(cls: Maker, params: dict[str, Any], *, exact: bool = True) -> tuple[Element, list[str]]:
    """``cls.from_params(params)``, or a call of *cls* with *params* matched to its signature.

    For an ancestor (*exact* False) only the parameters its signature names are passed, never extra keywords.
    Returns the object and the parameter names left out of the call.
    """
    from_params = getattr(cls, "from_params", None)
    if callable(from_params):
        made = from_params(params)
        if not isinstance(made, Element):
            raise TypeError(f"{cls.__name__}.from_params() did not return an element")
        return made, []
    signature = inspect.signature(cls.function) if isinstance(cls, FunctionComponent) else constructor_signature(cls)
    rest = current_parameters(cls, dict(params))
    edits = rest.pop("parts", None) if isinstance(cls, FunctionComponent) and "parts" not in signature.parameters else None
    positional: list[Any] = []
    named: dict[str, Any] = {}
    keywords = False
    for name, parameter in signature.parameters.items():
        if parameter.kind is inspect.Parameter.VAR_KEYWORD:
            keywords = True
            continue
        if name not in rest:
            continue
        value = rest.pop(name)
        if parameter.kind is inspect.Parameter.POSITIONAL_ONLY:
            positional.append(value)
        elif parameter.kind is inspect.Parameter.VAR_POSITIONAL:
            if not isinstance(value, list):
                raise _Damaged(f"{name} is not a list")
            if value:
                for earlier, other in signature.parameters.items():
                    if earlier == name:
                        break
                    if other.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD and earlier in named:
                        positional.append(named.pop(earlier))
            positional.extend(value)
        else:
            named[name] = value
    if keywords and exact:
        named.update(rest)
        rest = {}
    element = cls(*positional, **named)
    if not isinstance(element, Element):
        raise TypeError(f"{cls.__name__} did not build an element")
    if isinstance(edits, dict):
        apply_edits(element, edits)
    return element, sorted(rest)


def _label(cls: Maker) -> str:
    return cls.__qualname__.rpartition(".")[2]


class _Saved:
    """One component's data while a document is written: its class, parameters and whether it checked out."""

    __slots__ = ("cls", "data", "params", "verified")

    def __init__(self, cls: Maker, data: list[tuple[str, str]], params: Any, verified: bool) -> None:
        self.cls, self.data, self.params, self.verified = cls, data, params, verified


def _encoded(element: Element, cls: Maker, notes: set[str]) -> str | None:
    """The parameters of *element* as JSON text, or None (with a note when the user can act on it)."""
    try:
        params = _params_of(element, cls)
    except Exception as error:  # noqa: BLE001 - any failure means plain SVG
        notes.add(f"{_label(cls)} couldn't list its arguments ({error}); it was saved as plain SVG.")
        return None
    if params is None:
        return None
    encoder = _Encoder(element)
    links = getattr(cls, "_references", frozenset())
    data: dict[str, Any] = {}
    for name, value in params.items():
        try:
            data[name] = encoder.link(value) if name in links else encoder.encode(value)
        except _Unsupported as reason:
            notes.add(f"{_label(cls)}({name}=...) can't be saved as a component ({reason}); it was saved as "
                      f"plain SVG. Give {_label(cls)} a to_params() that returns plain values to keep it a component.")
            return None
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _parents(element: Element) -> Iterator[Element]:
    parent = element.parent
    while parent is not None:
        yield parent
        parent = parent.parent


def save_data(found: list[Element], precision: int) -> dict[int, list[tuple[str, str]]]:
    """The vecscript attributes of each component in *found* (document order), by element id.

    Each object is rebuilt from its parameters the way opening the file will rebuild it (components
    inside it from their own parameters) and kept only when it draws the same. A class whose own attributes
    reopen it (``_opens_from_attributes``, Inkscape's stars and arcs) needs none. One that differs only
    because a layout component around it sizes it is kept when that layout checks out with it.
    """
    from ...model.theme.theme import document_theme, scope_theme, scoped_side

    notes: set[str] = set()
    component_ids = {id(node) for node in found}
    saved: dict[int, _Saved] = {}
    marker = generation()
    opening: list[Theme] = []

    def reopened(node: Element) -> Element:
        entry = saved.get(id(node))
        if entry is None:
            return _unthemed(node)
        rebuilt, _ = build(entry.cls, _Decoder(node, reopened).decode(entry.params))
        _adopt(rebuilt, node)
        return rebuilt

    for element in reversed(found):
        cls = maker_of(element)
        if cls is None or type(element).__dict__.get("_opens_from_attributes"):
            continue
        text = _encoded(element, cls, notes)
        if text is None:
            continue
        params = json.loads(text)
        if not opening:
            opening.append(_opening_theme(document_theme(element.root)))
        scope = scope_theme(element)
        target = scoped_side(element, opening[0] if scope is None else _opening_scope(scope))
        try:
            written = _written(element, precision)
            original = canonical(written)
            key = (cls, text, original, precision)
            cached = element.__dict__.get(COMPONENT_SAVED)
            if cached is not None and cached[0] == key:
                verified = cached[1]
            else:
                with target:
                    verified = _rebuilds(cls, element, params, reopened, written, precision)
                element.__dict__[COMPONENT_SAVED] = (key, verified)
        except Exception as error:  # noqa: BLE001 - a class that cannot rebuild itself is saved plain
            notes.add(f"{_label(cls)} couldn't be rebuilt from its arguments ({type(error).__name__}: {error}); "
                      "it was saved as plain SVG.")
            continue
        finally:
            set_generation(marker)  # the rebuilt copies are thrown away; the tree itself did not change
        if not verified and not any(id(parent) in component_ids for parent in _parents(element)):
            if edited(element):
                notes.add(_edited_note(_label(cls), core_class(type(element)).__name__))
            continue
        names = COMPONENTS.lineage(cls)
        data: list[tuple[str, str]] = [("component", names[0])]
        if len(names) > 1:
            data.append(("bases", " ".join(names[1:])))
        data += [("params", text), ("hash", fingerprint(original))]
        saved[id(element)] = _Saved(cls, data, params, verified)
    warn_notes(notes)
    by_id = {id(node): node for node in found}
    kept: dict[int, list[tuple[str, str]]] = {}
    for key, entry in saved.items():
        if entry.verified or any(saved[id(parent)].verified for parent in _parents(by_id[key])
                                 if id(parent) in saved):
            kept[key] = entry.data
    return kept


def _opening_theme(theme: Theme | None) -> Theme:
    """The theme opening a file written in *theme* here finds from its sheet: the first of
    :func:`~vecscript.model.theme.sheet.sheet_families` with the same palette, fonts and roles (*theme* itself when it
    is one), else the theme in effect."""
    from ...model.theme.sheet import sheet_families
    from ...model.theme.theme import Theme

    current = Theme.current()
    if theme is not None:
        look = (theme.palette, theme.fonts.to_dict(), theme.roles.sources)
        for family in sheet_families(theme.name):
            for side in (family, family.side("light" if family.is_dark else "dark")):
                if side is theme or (side.palette, side.fonts.to_dict(), side.roles.sources) == look:
                    return side
    return current


def _opening_scope(theme: Theme) -> Theme:
    """The theme opening a file finds for a scope written in *theme*: the registered theme of its name (*theme* when
    it is one side of it), else the theme in effect with *theme*'s roles."""
    from ...model.theme.theme import THEMES, Theme

    found = THEMES.find(theme.name)
    if found is None:
        return Theme.current().replace(name=theme.name, roles=theme.roles.sources)
    return theme if theme in (found.side("light"), found.side("dark")) else found


def _edited_note(label: str, core: str) -> str:
    return (f"{label} was edited after it was drawn (a drawn child changed), so it no longer matches its "
            f"parameters; it was saved as plain SVG with the edits kept and opens as a plain {core}. Edit its "
            "named parts through .parts to keep it a component, or save .plain() to make it plain on purpose.")


def warn_notes(notes: set[str] | Counter[str]) -> None:
    """Emit each collected note once as a :class:`ComponentWarning` (with a count when several)."""
    counts = notes if isinstance(notes, Counter) else Counter(notes)
    for message, count in sorted(counts.items()):
        suffix = f" ({count} objects)" if count > 1 else ""
        warnings.warn(message + suffix, ComponentWarning, stacklevel=outside_stacklevel())


def _version(uri: str) -> int | None:
    tail = uri[len(COMPONENT_NS_BASE):]
    return int(tail) if tail.isdigit() else None


def _read(node: ET.Element) -> tuple[int | None, dict[str, str]]:
    version: int | None = None
    data: dict[str, str] = {}
    for key, value in node.attrib.items():
        namespace, local = split_name(key)
        if namespace is not None and is_component_uri(namespace):
            version = _version(namespace)
            data[local] = value
    return version, data


def _strip(element: Element, prefixes: set[str]) -> None:
    """Drop *element*'s component data; the attributes of a theme scope and a layer's operation stay."""
    for key in [key for key in element.attributes
                if (key.partition(":")[0] in prefixes or (key.startswith("{") and is_component_uri(key[1:])))
                and split_name(key)[1] not in KEPT_ATTRIBUTES]:
        del element.attributes[key]


def _parse_data(data: dict[str, str]) -> tuple[list[str], dict[str, Any], str]:
    name = data.get("component", "")
    bases = data.get("bases", "").split()
    text = data.get("params", "{}")
    digest = data.get("hash", "")
    names = [name, *bases]
    if len(bases) > COMPONENT_LIMITS["bases"] or not all(
            len(item) <= COMPONENT_LIMITS["name"] and _NAME_RE.match(item) for item in names):
        raise _Damaged("the saved class name is not valid")
    if len(text) > COMPONENT_LIMITS["params"]:
        raise _Damaged("the saved parameters are too long")
    if not _HASH_RE.match(digest):
        raise _Damaged("the saved fingerprint is not valid")

    def constant(value: str) -> Any:
        raise _Damaged(f"{value} is not a number")

    try:
        params = json.loads(text, parse_constant=constant)
    except (ValueError, RecursionError) as error:
        raise _Damaged("the saved parameters are not valid") from error
    if not isinstance(params, dict):
        raise _Damaged("the saved parameters are not a set of names")
    return names, params, digest


def _installed(package: str) -> bool:
    """Whether the top-level module *package* can be imported (looked up, never run)."""
    try:
        return importlib.util.find_spec(package) is not None
    except (ImportError, ValueError):
        return False


def _missing(name: str, fallback: str) -> str:
    module, _, label = name.rpartition(".")
    package = module.partition(".")[0]
    if module == "__main__" or package in ("__main__", "builtins"):
        return f"{label} isn't defined; opened as {fallback}. Run the script or cell that defines {label} before " \
               "opening to get it back."
    if module and "<" not in module and package.isidentifier():
        if not _installed(package):
            return f"{label} comes from the {package} package, which isn't installed; opened as {fallback}. " \
                   f"Install the package that provides {package} and open the file again to get {label} back."
        return f"{label} isn't loaded; opened as {fallback}. Import {module} before opening to get {label} back."
    return f"the component {label!r} isn't loaded; opened as {fallback}. Import the package that defines it " \
           "before opening to get it back."


class _Reopened:
    """The outcome of rebuilding one element: the object (or None), whether it checked out, and a note."""

    __slots__ = ("note", "rebuilt", "verified")

    def __init__(self, rebuilt: Element | None, verified: bool, note: str | None) -> None:
        self.rebuilt, self.verified, self.note = rebuilt, verified, note


def _rebuild(element: Element, node: ET.Element, version: int | None, data: dict[str, str],
             reshaped: frozenset[str] = frozenset()) -> _Reopened:
    plain = f"a plain {type(element).__name__}"
    if version is None or version > COMPONENT_VERSION:
        return _Reopened(None, False, "This file was saved by a newer vecscript; its components open as plain "
                                      "SVG. Update vecscript to edit them.")
    if any(MIGRATIONS.get(step) is None for step in range(version, COMPONENT_VERSION)):
        return _Reopened(None, False, "This file was saved by an older vecscript; its components open as plain "
                                      "SVG.")
    try:
        while version < COMPONENT_VERSION:
            data, version = MIGRATIONS[version](dict(data)), version + 1
        names, params, digest = _parse_data(data)
    except Exception:  # noqa: BLE001 - any damage opens the plain SVG
        return _Reopened(None, False, f"A component's saved data is damaged; it opened as {plain}, exactly as "
                                      "drawn.")
    exact = find_maker(names[0])
    label = _label(exact) if exact is not None else names[0].rpartition(".")[2]
    shown = canonical(node)
    if fingerprint(shown) != digest:
        return _Reopened(None, False, f"{label} was changed by another program after vecscript saved it; it "
                                      f"opened as {plain} so nothing changes.")
    candidates = [(name, cls) for name, cls in ((name, find_maker(name)) for name in names) if cls is not None]
    if not candidates:
        return _Reopened(None, False, _missing(names[0], plain))
    first: _Reopened | None = None
    gone: str | None = None
    for name, cls in candidates:
        try:
            rebuilt, _ = build(cls, _Decoder(element, _released).decode(params), exact=name == names[0])
            _adopt(rebuilt, element)
            same = _matches(_drawn(rebuilt, DEFAULT_PRECISION, element.parent), node, reshaped)
        except UnknownNameError as error:
            gone = gone or str(error)
            continue
        except Exception:  # noqa: BLE001 - damaged or foreign data: try the next ancestor, then plain
            continue
        note = _missing(names[0], f"its base {_label(cls)}") if name != names[0] else None
        if same:
            return _Reopened(rebuilt, True, note)
        if first is None:
            first = _Reopened(rebuilt, False, note)
    if gone is not None and first is None:
        return _Reopened(None, False, f"{label} names something this program does not have ({gone}); it opened as "
                                      f"{plain}, exactly as drawn.")
    differs = (f"{label} draws differently in this program than when it was saved; it opened as {plain}, "
               "exactly as drawn.")
    return _Reopened(first.rebuilt if first else None, False, differs)


def _pointed(node: Element, *, named: bool = False) -> Iterator[str]:
    """The ids *node*'s attributes point at, written (``url(#id)``, ``#id``) or as element references.

    With *named*, element references with a generated id (not numbered in this document yet) are left out.
    """
    for key, value in node.attributes.items():
        for item in value.values() if isinstance(value, dict) else (value,):
            target = getattr(item, "element", None)
            if target is not None:
                if target.id and not (named and target._auto_id):
                    yield str(target.id)
            elif isinstance(item, str):
                yield from URL_REFERENCE_RE.findall(item)
                if key.endswith("href") and item.startswith("#"):
                    yield item[1:]


class _References(Counter[str]):
    """How many elements of a tree point at each id, kept up to date as components are swapped in."""

    def __init__(self, root: Element) -> None:
        super().__init__(ref for node in root.iter() for ref in _pointed(node))

    def count(self, subtree: Element, sign: int) -> set[str]:
        """Add (*sign* 1) or take away (*sign* -1) what *subtree* points at; returns those ids."""
        found: set[str] = set()
        for node in subtree.iter():
            for ref in _pointed(node):
                self[ref] += sign
                found.add(ref)
        return found


def _swap(old: Element, new: Element, references: _References, *, final: bool = False) -> Element | None:
    """Put *new* where *old* is in its parent; returns *new* when *old* was the root.

    With *final*, the definitions in ``<defs>`` that only *old* pointed at go before *new*'s join: a rebuilt
    component draws its own clip paths and gradients, and they take the ids the old ones had, so saving the
    opened file writes it unchanged. A definition *new* still points at by name (plain markup it carries
    over, such as a layout's children) stays.
    """
    parent = old.parent
    if parent is None:
        return new
    gone = references.count(old, -1)
    index = next(i for i, child in enumerate(parent.children) if child is old)
    parent.children[index] = new
    object.__setattr__(new, "parent", parent)
    object.__setattr__(old, "parent", None)
    place: tuple[Element, int, set[int]] | None = None
    if final:
        kept = {ref for node in new.iter() for ref in _pointed(node, named=True)}
        orphans = {ref for ref in gone if references[ref] <= 0 and ref not in kept}
        for defs in [child for child in parent.root.children if isinstance(child, Element) and child.tag == "defs"]:
            for target in [child for child in defs.children if isinstance(child, Element) and str(child.id) in orphans]:
                at = defs.children.index(target)
                defs.remove(target)
                if place is None or place[0] is defs and at < place[1]:
                    place = (defs, at, set())
        if place is not None:
            place[2].update(id(child) for child in place[0].children)
    parent._define_references(new)  # gradients and markers the rebuilt object made join the file's <defs>
    if place is not None:
        defs, at, before = place
        added = [child for child in defs.children if id(child) not in before]
        for offset, child in enumerate(added):  # the rebuilt definitions take the place of the ones they replace
            defs.children.remove(child)
            defs.children.insert(at + offset, child)
    references.count(new, 1)
    return None


def restore(root: Element, found: list[tuple[Element, ET.Element]], prefixes: set[str], *,
            plain: bool = False) -> Element:
    """Rebuild the components of a parsed tree (or, with *plain*, only drop their data); returns the root.

    *found* lists each element carrying vecscript data with its source node, in document order. Objects are
    rebuilt in the theme of the file's sheet, which the root then carries as its theme. Inner objects
    are rebuilt first, and an object another one links to (a callout's target) before the one linking to it.
    One that draws differently only because a layout component around it sizes it stays rebuilt while that
    layout is rebuilt and checks out with it; otherwise it goes back to plain SVG.
    """
    notes: Counter[str] = Counter()
    component_ids = {id(element) for element, _ in found}
    pending: dict[int, list[tuple[Element, Element, str]]] = {}
    references = _References(root)
    from ...model.theme.theme import Theme, document_theme, scope_theme, set_document_theme

    reshaped: frozenset[str] | None = None
    sheet: Theme | None = None
    named = root.attributes.pop(FILE_THEME_KEY, None)
    if named is not None:
        root.__dict__[FILE_THEME_KEY] = str(named)
    for element, node in (reversed(found) if plain else _rebuild_order(root, found)):
        _strip(element, prefixes)
        if plain:
            continue
        if reshaped is None:
            from ...model.theme.sheet import reshaped_classes, sheet_theme

            sheet = sheet_theme(root)
            reshaped = reshaped_classes(sheet)
        version, data = _read(node)
        with scope_theme(element) or sheet or Theme.current():
            outcome = _rebuild(element, node, version, data, reshaped)
        inner = pending.pop(id(element), [])
        outer = next((id(parent) for parent in _parents(element) if id(parent) in component_ids), None)
        if outcome.rebuilt is not None and outcome.verified:
            root = _swap(element, outcome.rebuilt, references, final=True) or root
            if outcome.note is not None:
                notes[outcome.note] += 1
            continue
        if outcome.rebuilt is not None and outer is not None:
            root = _swap(element, outcome.rebuilt, references) or root
            pending.setdefault(outer, []).extend([*inner, (element, outcome.rebuilt, outcome.note or "")])
            continue
        for original, tentative, note in reversed(inner):
            root = _swap(tentative, original, references) or root
            notes[note] += 1
        if outcome.note is not None:
            notes[outcome.note] += 1
    if sheet is not None and document_theme(root) is None:
        set_document_theme(root, sheet, chosen=False)
    warn_notes(notes)
    return root


def _rebuild_order(root: Element, found: list[tuple[Element, ET.Element]]) -> list[tuple[Element, ET.Element]]:
    """*found* in the order to rebuild it: each object after the objects inside it and after the objects it links
    to (or that hold what it links to), so a linking object is checked against them as rebuilt; a loop of links
    falls back to document order, last first."""
    ids = {id(element) for element, _ in found}
    needs: dict[int, set[int]] = {id(element): set() for element, _ in found}
    for element, node in found:
        holder = next((id(parent) for parent in _parents(element) if id(parent) in ids), None)
        if holder is not None:
            needs[holder].add(id(element))
        names = _linked_ids(node)
        if not names:
            continue
        own = {id(element), *(id(parent) for parent in _parents(element))}
        for name in names:
            target = root.get_element_by_id(name)
            for item in () if target is None else (target, *_parents(target)):
                if id(item) in ids and id(item) not in own:
                    needs[id(element)].add(id(item))
    order: list[tuple[Element, ET.Element]] = []
    done: set[int] = set()
    waiting = list(reversed(found))
    while waiting:
        rest = []
        for entry in waiting:
            if needs[id(entry[0])] <= done:
                order.append(entry)
                done.add(id(entry[0]))
            else:
                rest.append(entry)
        if len(rest) == len(waiting):
            order.append(rest[0])
            done.add(id(rest[0][0]))
            rest = rest[1:]
        waiting = rest
    return order


def _linked_ids(node: ET.Element) -> list[str]:
    """The ids the saved parameters of *node* link to (``{"$ref": id}``); none when they are unreadable."""
    text = _read(node)[1].get("params", "")
    if "$ref" not in text:
        return []
    try:
        params = json.loads(text)
    except ValueError:
        return []
    found: list[str] = []
    stack = [params]
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            if isinstance(value.get("$ref"), str):
                found.append(value["$ref"])
            stack.extend(value.values())
        elif isinstance(value, list):
            stack.extend(value)
    return found
