"""
Shading functions rebuilt as sampled functions in another colour space, for those not made of linear pieces.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ._constants import SAMPLED, SAMPLED_BITS, SAMPLED_GRID, SAMPLES_PER_UNIT, SAMPLES_RANGE
from ._pdf_functions import pdf_function
from ._pdf_objects import _resolve
from ._pdf_rewrite import stream_object

__all__ = ["sampled_function"]

Convert = Callable[[np.ndarray], np.ndarray]


def _count(low: float, high: float) -> int:
    return int(np.clip(round(abs(high - low) * SAMPLES_PER_UNIT), *SAMPLES_RANGE))


def sampled_function(objects: dict[int, Any], function: Any, convert: Convert) -> bytes | None:
    """A sampled function stream giving ``convert(function(t))``, or None when *function* cannot be run.

    Repeating and reflecting gradients are written as PostScript calculator functions that fold
    the gradient position back into one period; sampling them densely over their whole domain
    keeps every period and its sharp edges, in any number of output components.

    Parameters
    ----------
    objects : dict of int to object
        The file's objects, for indirect references.
    function : object
        A one-input function, or a two-input one (a function shading's ``x`` and ``y``).
    convert : callable
        Maps an ``(N, 3)`` array of RGB values in ``0..1`` to ``(N, K)`` values in ``0..1``.

    Returns
    -------
    bytes or None
        The body of a ``FunctionType 0`` stream object with 16-bit samples.

    Examples
    --------
    >>> from svgwriter.formats.export._vector._pdf_sampled import sampled_function
    >>> red_to_blue = {"FunctionType": 2, "Domain": [0, 1], "C0": [1, 0, 0], "C1": [0, 0, 1], "N": 1}
    >>> body = sampled_function({}, red_to_blue, lambda rgb: rgb[:, :1])
    >>> b"/FunctionType 0" in body and b"/Size [1024]" in body
    True
    """
    run = pdf_function(objects, function)
    info = _resolve(objects, function)
    info = getattr(info, "info", info)
    if run is None or not isinstance(info, dict):
        return None
    domain = [float(v) for v in _resolve(objects, info.get("Domain", [0, 1]))]
    axes = [np.linspace(domain[i], domain[i + 1], _count(domain[i], domain[i + 1])) for i in range(0, len(domain), 2)]
    if len(axes) == 2:
        middle = (domain[2] + domain[3]) / 2
        probe = axes[0][:: max(1, len(axes[0]) // 64)]
        if all(run([x, domain[2]]) == run([x, y]) for x in probe for y in (middle, domain[3])):
            axes[1] = np.array([domain[2], domain[3]])
        else:
            axes = [np.linspace(low, high, SAMPLED_GRID) for low, high in zip(domain[::2], domain[1::2], strict=True)]
    elif len(axes) != 1:
        return None
    points = np.stack(np.meshgrid(*axes[::-1], indexing="ij")[::-1], axis=-1).reshape(-1, len(axes))
    if len(axes) == 2 and len(axes[1]) == 2:
        row = np.array([run([float(x), domain[2]]) for x in axes[0]], float)
        rgb = np.concatenate([row, row])
    else:
        rgb = np.array([run([float(v) for v in point]) for point in points], float)
    if rgb.ndim != 2 or rgb.shape[1] != 3:
        return None
    values = np.clip(convert(np.clip(rgb, 0.0, 1.0)), 0.0, 1.0)
    samples = np.rint(values * (2 ** SAMPLED_BITS - 1)).astype(">u2")
    head = {"FunctionType": SAMPLED, "Domain": domain, "Range": [0, 1] * values.shape[1],
            "Size": [len(axis) for axis in axes], "BitsPerSample": SAMPLED_BITS}
    return stream_object(head, samples.tobytes(), compress=True)
