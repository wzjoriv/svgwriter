"""
Working with drawings: the command line, design projects and widgets.

Sub-packages
------------
clipboard
    Copy drawings to the system clipboard and paste what other applications copied.
cli
    The ``vecscript`` and ``python -m vecscript`` command line.
project
    Design projects: ``vecscript.toml``, presets, building and live preview.
show
    Look at drawings now: inline in notebooks, one live browser tab from scripts.
widgets
    Controls for drawing functions: notebook panels, preview forms and sweeps
    over time.

Notes
-----
The top-level package re-exports ``clipboard``, ``project``, ``show`` and ``widgets``, so
``vs.Project``, ``vs.show`` and ``vs.explore`` work without this path. The group itself
imports nothing.

Examples
--------
>>> from vecscript.tools.project import Project
>>> import vecscript as vs
>>> Project is vs.Project
True
"""


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
