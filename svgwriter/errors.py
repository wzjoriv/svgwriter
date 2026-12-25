"""Every error svgwriter raises on purpose, in one place: ``svg.errors.<Name>``.

Each subclasses the built-in exception a caller would expect (``ValueError`` for bad values, ``KeyError``
for failed lookups, ``AttributeError`` and ``TypeError`` for misspelled names), so ``except ValueError``
keeps working.

Examples
--------
>>> import svgwriter as svg
>>> try:
...     svg.themes.get("papr")
... except svg.errors.UnknownNameError as error:
...     print(type(error).__module__, error)
svgwriter.errors unknown theme 'papr'; did you mean 'paper'? (svg.registry.theme adds one)
"""

from __future__ import annotations

from ._internal._errors import (
    ClipboardError,
    ComponentWarning,
    DiagramToolError,
    DuplicateIdWarning,
    ExportLossWarning,
    FFmpegError,
    FFmpegNotFoundError,
    FollowCycleError,
    FollowWarning,
    HostError,
    LayoutOverflowWarning,
    OfficeExtraError,
    OtherDocumentError,
    PathSyntaxError,
    ProjectError,
    RelativeLengthError,
    SceneError,
    SvgParseError,
    ThemeError,
    UnknownAttributeError,
    UnknownKeywordError,
    UnknownMemberError,
    UnknownNameError,
)

__all__ = [
    "ClipboardError",
    "ComponentWarning",
    "DiagramToolError",
    "DuplicateIdWarning",
    "ExportLossWarning",
    "FFmpegError",
    "FFmpegNotFoundError",
    "FollowCycleError",
    "FollowWarning",
    "HostError",
    "LayoutOverflowWarning",
    "OfficeExtraError",
    "OtherDocumentError",
    "PathSyntaxError",
    "ProjectError",
    "RelativeLengthError",
    "SvgParseError",
    "SceneError",
    "ThemeError",
    "UnknownAttributeError",
    "UnknownKeywordError",
    "UnknownMemberError",
    "UnknownNameError",
]


from ._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
