"""
Loading a project's code: imports scoped to its folder, the entry object, its theme and its fonts.
"""

from __future__ import annotations

import functools
import importlib
import os
import sys
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._presets import FONTS
from ..._internal._registry import REGISTRIES
from ...errors import ProjectError
from ...model.theme import Theme
from ...model.theme.theme import themes
from ...motion.video import Scene
from ._config import ProjectConfig
from ._constants import DEFAULT_NOTEBOOK_OBJECT, FONT_SUFFIXES, NOTEBOOK_SUFFIX

if TYPE_CHECKING:
    from ...document import Document
    from ...library.fonts import FontBuilder

__all__ = ["FontPage", "Item", "NamedPage", "active_config", "activated", "entry_parts", "items_of", "load_object", "load_theme",
           "project_scope", "register_fonts", "resolve_theme", "working_directory"]

Item = type[Scene] | Scene | Callable[..., Any]


class NamedPage:
    """A page function under a name of its own, from an entry given as a dict: its outputs are ``<project>-<name>``.

    Calls, signature and declared controls are the function's.
    """

    def __init__(self, name: str, function: Callable[..., Any]) -> None:
        self.page_name = name
        self.function = function
        functools.update_wrapper(self, function)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.function(*args, **kwargs)


class FontPage(NamedPage):
    """A :class:`~vecscript.FontBuilder` of an entry dict, under its key: its page is the font's cheatsheet.

    The font formats (``otf``, ``ttf``, ``woff``, ``woff2``) write the font itself as ``<project>-<name>.otf``; any
    other format writes the cheatsheet, as for a page.
    """

    def __init__(self, name: str, font: FontBuilder) -> None:
        self.page_name = name
        self.font = font
        self.__name__ = self.__qualname__ = name

    def __call__(self, doc: Document) -> Document:
        """The font's cheatsheet, on a page of its own size (*doc* is not used)."""
        return self.font.cheatsheet()


_FONTS: set[tuple[tuple[Path, float], ...]] = set()
_ACTIVE: list[ProjectConfig] = []


@contextmanager
def activated(config: ProjectConfig) -> Generator[None, None, None]:
    """Make *config* the project :meth:`Project.current <vecscript.Project.current>` returns while the block runs."""
    _ACTIVE.append(config)
    try:
        yield
    finally:
        del _ACTIVE[max(i for i, item in enumerate(_ACTIVE) if item is config)]   # by identity: equal configs differ


def active_config() -> ProjectConfig | None:
    """The project being built or previewed, if any."""
    return _ACTIVE[-1] if _ACTIVE else None


def _local_names(root: Path) -> set[str]:
    """Top-level module names that the project folder provides."""
    names = {path.stem for path in root.glob("*.py")}
    names.update(path.name for path in root.iterdir() if path.is_dir() and (path / "__init__.py").is_file())
    return names


def _inside(module: object, root: Path, folders: dict[str, Path]) -> bool:
    """Whether *module*'s file is in *root*; *folders* keeps each folder resolved once, as a file in one only
    resolves elsewhere when it is a link itself."""
    file = getattr(module, "__file__", None)
    if not file:
        return False
    path = Path(file)
    if path.is_symlink():
        return path.resolve().is_relative_to(root)
    folder = str(path.parent)
    real = folders.get(folder)
    if real is None:
        real = folders[folder] = path.parent.resolve()
    return (real / path.name).is_relative_to(root)


@contextmanager
def working_directory(root: Path) -> Generator[None, None, None]:
    """Run the block with *root* as the current folder, so the project's relative paths resolve."""
    previous = Path.cwd()
    os.chdir(root)
    try:
        yield
    finally:
        os.chdir(previous)


@contextmanager
def project_scope(root: Path, entry: str | None = None) -> Generator[None, None, None]:
    """Import from *root* without bytecode caches; afterwards forget its modules and the presets and sizes they registered.

    Cached bytecode is keyed on modification time and size, so an edit within the same second that keeps
    the size would otherwise load the old code. Modules already imported under the names of the folder's
    files, or under the *entry* module's name, are hidden meanwhile, so a ``main`` imported from elsewhere
    never stands in for a project's missing ``main.py``.
    """
    root = root.resolve()
    names = _local_names(root) | ({entry.partition(".")[0]} if entry else set())
    shadowed = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    presets = [(registry, registry.state()) for registry in REGISTRIES]
    writes_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    importlib.invalidate_caches()
    try:
        yield
    finally:
        sys.dont_write_bytecode = writes_bytecode
        sys.path.remove(str(root))
        folders: dict[str, Path] = {}
        for name, module in list(sys.modules.items()):
            if _inside(module, root, folders):
                del sys.modules[name]
        sys.modules.update(shadowed)
        for registry, state in presets:
            registry.restore(state)


def entry_parts(config: ProjectConfig) -> tuple[str, str]:
    """``(module or notebook, object name)`` of the entry; the object defaults to ``build``."""
    target, _, attribute = config.entry.rpartition(":") if ":" in config.entry else (config.entry, "", "")
    return target, attribute or DEFAULT_NOTEBOOK_OBJECT


def load_object(config: ProjectConfig) -> object:
    """Import the entry module (inside :func:`project_scope`) and return the entry object."""
    target, attribute = entry_parts(config)
    where = f"{config.source}: project.entry {config.entry!r}"
    if target.endswith(NOTEBOOK_SUFFIX):
        raise ProjectError(f"{where}: notebooks run through vecscript.tools.project, not import")
    try:
        module = importlib.import_module(target)
    except ModuleNotFoundError as error:
        if error.name != target.partition(".")[0] and error.name != target:
            raise
        raise ProjectError(f"{where}: no module {target!r} in {config.root}") from None
    try:
        return getattr(module, attribute)
    except AttributeError:
        raise ProjectError(f"{where}: {Path(module.__file__ or target).name} has no {attribute!r}") from None


def items_of(config: ProjectConfig, value: object) -> list[Item]:
    """The entry object as a list of page functions and scenes; a dict names each page (:class:`NamedPage`), each
    font (:class:`FontPage`) and each scene (its outputs and ``[outputs.pages]`` name are the key)."""
    from ...library.fonts import FontBuilder

    if isinstance(value, Mapping):
        items: list[Any] = [FontPage(str(name), item) if isinstance(item, FontBuilder)
                            else _named_scene(str(name), item) if _is_scene(item)
                            else NamedPage(str(name), item) if callable(item) and not isinstance(item, type) else item
                            for name, item in value.items()]
    else:
        items = list(value) if isinstance(value, (list, tuple)) else [value]
    for item in items:
        scene = isinstance(item, Scene) or (isinstance(item, type) and issubclass(item, Scene))
        if not scene and not callable(item):
            raise ProjectError(f"{config.source}: project.entry {config.entry!r} gives {type(item).__name__}; "
                               "expected a function taking a Document, a Scene class, or a list or dict of them "
                               "(a dict may also hold a vs.FontBuilder)")
    return items


def resolve_theme(config: ProjectConfig, value: str, where: str) -> Theme:
    """The theme *value* names: a TOML file in the project, or a registered theme name; *where* names the key."""
    path = config.root / value
    if path.suffix == ".toml" or path.is_file():
        if not path.is_file():
            raise ProjectError(f"{config.source}: {where}: no file {value!r} in {config.root}")
        try:
            return Theme.open(path)
        except ValueError as error:
            raise ProjectError(f"{path}: {error}") from None
    try:
        return themes.get(value)
    except KeyError as error:
        raise ProjectError(f"{config.source}: {where}: {error.args[0]}") from None


def load_theme(config: ProjectConfig) -> Theme | None:
    """The project's theme: a TOML file in the project, or a registered theme name."""
    return None if config.theme is None else resolve_theme(config, config.theme, "project.theme")


def register_fonts(config: ProjectConfig) -> list[str]:
    """Register the families in the project's font folder (again when a file changes); return their names."""
    folder = config.root / config.fonts
    files = sorted(path for path in folder.glob("*") if path.suffix.lower() in FONT_SUFFIXES) if folder.is_dir() else []
    key = tuple((path.resolve(), path.stat().st_mtime) for path in files)
    if not files or key in _FONTS:
        return []
    _FONTS.add(key)
    return FONTS(files, replace=True)


def _is_scene(item: object) -> bool:
    return isinstance(item, Scene) or isinstance(item, type) and issubclass(item, Scene)


def _named_scene(name: str, item: Scene | type[Scene]) -> Scene | type[Scene]:
    """*item* going by *name*: a scene renamed, or a scene class subclassed under that name."""
    if isinstance(item, Scene):
        item.name = name
        return item
    return type(item)(name, (item,), {"__module__": item.__module__, "__qualname__": name})
