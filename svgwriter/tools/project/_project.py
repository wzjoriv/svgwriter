"""
``Project``: a design folder with a manifest, built into its outputs, previewed in notebooks or a browser.
"""

from __future__ import annotations

import functools
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import nullcontext
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._registry import Catalog
from ...document import Document
from ...errors import ProjectError
from ...model.theme import Theme
from ...motion.video import Scene
from ..widgets import Control, Interactive, explore
from ..widgets._infer import controls_of
from ._build import control_arguments, draw_page, write_outputs
from ._config import ProjectConfig, check_formats, read_config
from ._constants import NOTEBOOK_SUFFIX
from ._entry import (
    activated,
    active_config,
    entry_parts,
    items_of,
    load_object,
    load_theme,
    project_scope,
    register_fonts,
    resolve_theme,
    working_directory,
)
from ._gallery import Preview
from ._notebook import headless, kernel_object, run_notebook
from ._presets import Preset as _Preset
from ._presets import SizeChoice, create
from ._presets import presets as _presets

if TYPE_CHECKING:
    from ...types import PathLike

__all__ = ["Project"]

_ACTIVE_PROJECTS: dict[int, Project] = {}


class Project:
    """A design project: a folder with ``svgwriter.toml``, the code that draws it and the files it builds.

    The manifest names the entry (``"main:build"``, a function that draws into a document of the project's
    size and theme), the theme file and the output formats. ``[tool.svgwriter]`` in ``pyproject.toml`` works
    as well, with the same keys. Nothing is read implicitly: importing svgwriter or creating a document never
    looks for a manifest; only :meth:`load` and the ``svgwriter build`` and ``svgwriter preview`` commands do.

    Parameters
    ----------
    config : ProjectConfig
        The settings, usually from :meth:`load`.

    See Also
    --------
    svgwriter.registry.project_preset : Register a starter folder for :meth:`new`.

    Notes
    -----
    The entry may be a function taking a :class:`~svgwriter.Document`, a :class:`~svgwriter.video.Scene` class, or a
    list of either (one slide or page each), or a dict of them (each page's files named after its key), and may
    live in a notebook (``"main.ipynb:build"``). Modules the
    project imports, and the animations and sizes they register, are forgotten after each build, so a build
    always runs the current files.

    Examples
    --------
    >>> import svgwriter as svg, tempfile
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     project = svg.Project.new(f"{folder}/card", preset="blank")
    ...     print([path.name for path in project.build()])
    ['card.svg', 'card.png']
    """

    presets: ClassVar[Catalog[_Preset]] = _presets
    """The starter folders :meth:`new` takes by name (``svg.Project.presets.list()``)."""
    Preset: ClassVar[type[_Preset]] = _Preset
    """A starter folder, as ``svg.registry.project_preset.register(svg.Project.Preset(...))`` takes it."""

    def __init__(self, config: ProjectConfig) -> None:
        self.config = config

    @classmethod
    def current(cls) -> Project:
        """The project being built or previewed; outside a build, the one around the running script or the current folder.

        Code in a project's modules can call it at import time, so ``components/`` reads its data files the
        same way under ``svgwriter build``, ``svgwriter preview``, a notebook in the project folder and
        ``python path/to/project/main.py`` run from anywhere.

        Returns
        -------
        Project
            The active project: the one :meth:`build`, :meth:`controls`, :meth:`preview` or ``svgwriter preview``
            is running, else the nearest manifest above the ``__main__`` script, else above the current folder.

        Raises
        ------
        ProjectError
            If no project is active and no manifest is found.

        Examples
        --------
        >>> import svgwriter as svg, tempfile, os
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     project = svg.Project.new(f"{folder}/card")
        ...     before = os.getcwd()
        ...     os.chdir(project.root)
        ...     try:
        ...         print(svg.Project.current().name)
        ...     finally:
        ...         os.chdir(before)
        card
        """
        config = active_config()
        if config is not None:
            cached = _ACTIVE_PROJECTS.get(id(config))
            if cached is None or cached.config is not config:
                _ACTIVE_PROJECTS.clear()
                cached = _ACTIVE_PROJECTS[id(config)] = cls(config)
            return cached
        script = getattr(sys.modules.get("__main__"), "__file__", None)
        if script:
            try:
                return cls.load(Path(script).resolve().parent)
            except ProjectError:
                pass
        return cls.load()

    def asset(self, *parts: str) -> Path:
        """The path of a file in the project's assets folder (``assets/`` unless ``project.assets`` says otherwise).

        The path is absolute, so it works whatever the current folder is.

        Parameters
        ----------
        *parts : str
            The file's path inside the assets folder, whole (``"data/60.csv"``) or in parts (``"data", "60.csv"``).

        Returns
        -------
        pathlib.Path
            The absolute path.

        Raises
        ------
        ProjectError
            If there is no such file or folder (the message lists what its folder holds).

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     project = svg.Project.new(f"{folder}/card")
        ...     (project.root / "assets" / "data").mkdir(parents=True, exist_ok=True)
        ...     _ = (project.root / "assets" / "data" / "rows.csv").write_text("a,b")
        ...     print(project.asset("data/rows.csv").relative_to(project.root.resolve()).as_posix())
        assets/data/rows.csv
        """
        folder = (self.root / self.config.assets).resolve()
        path = folder.joinpath(*parts)
        if not path.exists():
            parent = path.parent
            held = sorted(p.name for p in parent.iterdir()) if parent.is_dir() else []
            listing = f"; it holds {', '.join(held)}" if held else ""
            raise ProjectError(f"{self.name}: no asset {'/'.join(parts)!r} in {parent}{listing}")
        return path

    @cached_property
    def themes(self) -> dict[str, Theme]:
        """The themes of the manifest's ``[themes]`` table, loaded, by name.

        ``[themes]`` with ``light = "theme.toml"`` and ``dark = "theme-dark.toml"`` names a light and a dark
        look; :class:`~svgwriter.tools.widgets.ThemePicker` offers them as a control. Without a ``[themes]``
        table it holds the project theme alone, under ``"project"``.

        Returns
        -------
        dict of str to Theme
            Name to theme, in manifest order.

        Raises
        ------
        ProjectError
            If a theme file is missing or invalid, or a name is not a registered theme.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     project = svg.Project.new(f"{folder}/card")
        ...     print(list(project.themes))
        ['project']
        """
        if not self.config.themes:
            return {"project": self.theme}
        return {name: resolve_theme(self.config, value, f"themes.{name}") for name, value in self.config.themes.items()}

    @cached_property
    def theme(self) -> Theme:
        """The project theme (``project.theme`` in the manifest), loaded from the project folder and cached.

        With a ``[themes]`` table it is the entry named by :attr:`theme_name` (the default variant);
        ``project.themes["dark"]`` gives the others. Without any theme it is the theme active when first read.

        Returns
        -------
        Theme
            The theme the build applies to every page and scene.

        Raises
        ------
        ProjectError
            If the theme file is missing or invalid, or the name is not a registered theme.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     print(svg.Project.new(f"{folder}/talk", preset="slides").theme.name)
        talk
        """
        if self.config.themes and self.config.theme in self.config.themes.values():
            return self.themes[self.theme_name]
        theme = load_theme(self.config)
        return theme if theme is not None else Theme.current()

    @property
    def theme_name(self) -> str:
        """The name in :attr:`themes` of the project theme (``project.theme``), else the first name.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     print(svg.Project.new(f"{folder}/card").theme_name)
        project
        """
        for name, value in self.config.themes.items():
            if value == self.config.theme:
                return name
        return next(iter(self.config.themes), "project")

    def __enter__(self) -> Project:
        """Make this the project :meth:`current` returns inside a ``with`` block, as a build does.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     with svg.Project.new(f"{folder}/card") as project:
        ...         print(svg.Project.current() is project)
        True
        """
        scope = activated(self.config)
        scope.__enter__()
        self._scopes = [*getattr(self, "_scopes", []), scope]
        _ACTIVE_PROJECTS[id(self.config)] = self
        return self

    def __exit__(self, *details: object) -> None:
        self._scopes.pop().__exit__(None, None, None)

    def __repr__(self) -> str:
        return f"<Project {self.name!r} at {self.root}>"

    @classmethod
    def load(cls, path: PathLike = ".") -> Project:
        """Read the project whose manifest is in *path* or the nearest folder above it.

        ``svgwriter.toml`` comes first; otherwise a ``pyproject.toml`` with a ``[tool.svgwriter]`` table.

        Parameters
        ----------
        path : str or os.PathLike, optional
            Where to start looking. Defaults to the current folder.

        Returns
        -------
        Project
            The project.

        Raises
        ------
        ProjectError
            If no manifest is found, or it has an unknown key or a bad value (the message names the file and key).

        Examples
        --------
        >>> import svgwriter as svg, tempfile, pathlib
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     _ = pathlib.Path(folder, "svgwriter.toml").write_text('[project]\\nname = "demo"\\nsize = "a4"')
        ...     print(svg.Project.load(folder).config.size)
        a4
        """
        return cls(read_config(Path(path)))

    @classmethod
    def new(cls, path: PathLike, preset: str = "blank", *, notebook: bool = False,
            name: str | None = None, theme: str | None = None, size: SizeChoice | None = None) -> Project:
        """Create a project folder from a preset and load it.

        Parameters
        ----------
        path : str or os.PathLike
            The new folder; it must not exist or be empty.
        preset : str, optional
            A name from :data:`svgwriter.tools.project.presets`. Defaults to ``"blank"``.
        notebook : bool, optional
            Write ``main.ipynb`` instead of ``main.py``. Defaults to False.
        name : str, optional
            The project name. Defaults to the folder name.
        theme : str, optional
            A built-in theme name that ``theme.toml`` extends. Defaults to None, the preset's own. Another
            theme replaces the preset's palette too, so its colors stay readable together.
        size : str or sequence of (float or str), optional
            A size name (``"a4"``) or ``[width, height]``, written to ``svgwriter.toml``. Defaults to
            None, the preset's own.

        Returns
        -------
        Project
            The new project, ready to build.

        Raises
        ------
        ProjectError
            If the preset, theme or size is unknown (the message lists the choices) or the folder is
            not empty.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     print(svg.Project.new(f"{folder}/talk", preset="slides").config.formats)
        ('pptx', 'pdf')
        """
        return cls.load(create(path, preset, notebook=notebook, name=name, theme=theme, size=size))

    @property
    def root(self) -> Path:
        """The project folder."""
        return self.config.root

    @property
    def name(self) -> str:
        """The project name; output files are named after it."""
        return self.config.name

    @property
    def output(self) -> Path:
        """The folder the outputs are written to."""
        return self.root / self.config.output

    def build(self, formats: Sequence[str] | None = None, *, values: Mapping[str, Any] | None = None) -> list[Path]:
        """Draw the project and write its outputs into the output folder.

        Fonts in the font folder are registered first, the theme applies to every page and scene (also to
        scenes the entry module makes when it is imported), and the project's code runs in the project folder, so relative paths such as ``assets/data/values.csv`` work.

        Parameters
        ----------
        formats : sequence of str, optional
            Formats to write. Defaults to None, the ``[outputs] formats`` of the manifest.
        values : mapping, optional
            Values for the controls the entry declares (:func:`svgwriter.tools.widgets.controls`), by parameter
            name. Defaults to None, their starting values.

        Returns
        -------
        list of pathlib.Path
            The files written, in format order.

        Raises
        ------
        ProjectError
            If the entry, the theme or a format cannot be found.

        Notes
        -----
        With a notebook entry, a call from inside that notebook uses the notebook's own entry object; any other
        call runs the notebook in a new kernel (the ``notebook`` extra) and builds there, so both write the same
        files.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     project = svg.Project.new(f"{folder}/sheet", preset="poster")
        ...     print([path.name for path in project.build(["svg"])])
        ['sheet.svg']
        """
        if headless():
            return []
        chosen = check_formats("formats", formats) if formats is not None else self.config.output_formats
        register_fonts(self.config)
        theme = load_theme(self.config)
        target, attribute = entry_parts(self.config)
        if target.endswith(NOTEBOOK_SUFFIX):
            value = kernel_object(attribute)
            if value is None:
                return run_notebook(self.config, self.root / target, chosen)
            with activated(self.config), working_directory(self.root):
                return write_outputs(self.config, items_of(self.config, value), theme, chosen, values)
        with activated(self.config), project_scope(self.root, target), working_directory(self.root):
            with theme if theme is not None else nullcontext():
                entry = load_object(self.config)
            return write_outputs(self.config, items_of(self.config, entry), theme, chosen, values)

    def controls(self) -> dict[str, Control]:
        """The controls the entry's page functions declare with :func:`svgwriter.tools.widgets.controls`.

        ``svgwriter preview`` shows them as a form above the outputs; ``svgwriter build`` uses their starting
        values. Notebook entries declare none here.

        Returns
        -------
        dict of str to Control
            One control per parameter name, across the entry's functions.

        Raises
        ------
        ProjectError
            If the entry cannot be found.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     print(svg.Project.new(f"{folder}/card").controls())
        {}
        """
        target = entry_parts(self.config)[0]
        if target.endswith(NOTEBOOK_SUFFIX):
            return {}
        found: dict[str, Control] = {}
        with activated(self.config), project_scope(self.root, target), working_directory(self.root):
            for item in items_of(self.config, load_object(self.config)):
                if not isinstance(item, (Scene, type)):
                    found.update(controls_of(item, infer=False))
        return found

    def draw(self, function: Callable[..., Any], **values: Any) -> Document:
        """Draw page *function* as a build would: on a page of the project's size, in its theme, at *values*.

        Values go through the function's controls as they do in ``svgwriter preview``: a
        :class:`~svgwriter.tools.widgets.ThemePicker` takes a theme name, and controls left out start where
        they would in a build. In a notebook the returned document shows itself.

        Parameters
        ----------
        function : callable
            A page function taking a document, usually the project's entry or one of its pages.
        **values : object
            Values for the function's controls, by parameter name.

        Returns
        -------
        Document
            The drawn page.

        Raises
        ------
        ValueError
            If a value does not fit its control (not an option, out of range).

        See Also
        --------
        explore : The same drawing beside a live panel of its controls.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> @svg.widgets.controls(radius=(1, 20))
        ... def dot(doc, radius=5):
        ...     doc.circle(10, 10, radius).as_role("shape")
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     page = svg.Project.new(f"{folder}/card").draw(dot, radius=8)
        >>> page.root.find("circle").r
        8.0
        """
        with self, self.theme:
            return draw_page(self.config, function, control_arguments(function, values))

    def explore(self, function: Callable[..., Any], **controls: Any) -> Interactive:
        """Show page *function* beside a panel of its controls (:func:`~svgwriter.explore`), drawn as :meth:`draw` does.

        Parameters
        ----------
        function : callable
            A page function taking a document.
        **controls : object
            Further controls or shorthands, as :func:`~svgwriter.explore` takes them; ``backend=`` and
            ``delay=`` pass through too.

        Returns
        -------
        Interactive
            The live view: ``.values``, ``.document``, ``.save(path)`` and ``.code()``.

        Raises
        ------
        ImportError
            Without a backend when ipywidgets is not installed (``pip install pysvgwriter[widget]``).

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> @svg.widgets.controls(radius=(1, 20))
        ... def dot(doc, radius=5):
        ...     doc.circle(10, 10, radius)
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     view = svg.Project.new(f"{folder}/card").explore(dot, backend=svg.widgets.Recorder())
        ...     print(view.update(radius=12).document.root.find("circle").r)
        12.0
        """

        @functools.wraps(function)
        def page(doc: Document | None, **arguments: Any) -> Document:
            with self, self.theme:
                return draw_page(self.config, function, arguments)

        with self:   # controls such as ThemePicker resolve against this project
            declared = {**controls_of(function, infer=False), **controls}
            return explore(page, **declared)

    def preview(self, formats: Sequence[str] | None = None) -> Preview:
        """Build the outputs and show them: in a notebook each file appears inline, and animations play.

        Parameters
        ----------
        formats : sequence of str, optional
            Formats to build and show. Defaults to the manifest's.

        Returns
        -------
        Preview
            Displays as HTML in notebooks; ``preview.paths`` lists the files.

        See Also
        --------
        serve : A browser page that rebuilds on every save.

        Examples
        --------
        >>> import svgwriter as svg, tempfile
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     shown = svg.Project.new(f"{folder}/card").preview(["svg"])
        ...     print("<img" in shown._repr_html_())
        True
        """
        return Preview(self.build(formats), self.name)

    def serve(self, port: int | None = None, *, open_browser: bool | None = None) -> None:
        """Serve a live preview at ``http://127.0.0.1:<port>`` until interrupted (Ctrl+C).

        The page shows every page and scene as SVG, drawn in memory. Controls the entry declares
        (:func:`svgwriter.tools.widgets.controls`) appear in a panel beside or below the drawing, and the drawing
        follows them as they move. Saving a file imports the project again and redraws; once the project has been
        quiet for a moment the output files are written too, as the page's Export button does. A failed
        drawing shows its traceback under the last drawing that worked. The manifest's ``[preview]`` table
        sets the layout, backdrop, port and more.

        Parameters
        ----------
        port : int, optional
            The local port. Defaults to None, ``[preview] port`` (8000).
        open_browser : bool, optional
            Open the page in the default browser. Defaults to None, ``[preview] open`` (True).

        See Also
        --------
        preview : The output files inline in a notebook.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Project.load().serve()  # doctest: +SKIP
        """
        from ._server import LiveProject, LiveServer

        settings = self.config.preview
        server = LiveServer(LiveProject(self.root), settings.port if port is None else port)
        server.serve(settings.open if open_browser is None else open_browser)
