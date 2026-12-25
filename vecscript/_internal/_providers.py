"""
The ops modules behind element methods, reached by name so the model layer never imports ops.
"""

from __future__ import annotations

from importlib import import_module
from types import ModuleType

from ._constants import OPS_PROVIDERS

__all__ = ["provider"]


def provider(name: str) -> ModuleType:
    """The ops module serving *name*, imported on first use.

    Parameters
    ----------
    name : str
        A key of ``OPS_PROVIDERS`` (``"offset"``, ...).

    Returns
    -------
    module
        The module; import it once, later calls return it from ``sys.modules``.

    Raises
    ------
    KeyError
        If *name* has no provider.

    Examples
    --------
    >>> from vecscript._internal._providers import provider
    >>> provider("offset").__name__
    'vecscript.ops.offset'
    """
    return import_module(OPS_PROVIDERS[name])
