"""
Geometry cases run through skia on desktop and through CanvasKit in Pyodide; each gives text to compare.
"""

from __future__ import annotations

import json

import svgwriter as svg
from svgwriter import ops


def _raw():
    from svgwriter._internal._backend import active

    sk = active("parity check")
    path = sk.Path().moveTo(0, 0).cubicTo(20, -10, 40, 10, 50, 0).lineTo(50, 30).close()
    path.moveTo(60, 0).quadTo(80, 20, 100, 0)
    measure = sk.PathMeasure(path, False, 1)
    lengths = [measure.getLength()]
    while measure.nextContour():
        lengths.append(measure.getLength())
    return {"tight": list(path.computeTightBounds()), "bounds": list(path.getBounds()), "lengths": lengths,
            "contains": [path.contains(25, 10), path.contains(25, 40)]}


CASES = {
    "union": lambda: ops.union(svg.circle(10, 10, 8), svg.rect(5, 5, 20, 10)),
    "union of many": lambda: ops.union(*(svg.circle(5 * index, 0, 4) for index in range(7))),
    "intersection": lambda: ops.intersection(svg.circle(10, 10, 8), "M0 0 L30 30 L0 30 Z"),
    "difference": lambda: ops.difference(svg.rect(0, 0, 20, 20), svg.circle(10, 10, 5)),
    "xor": lambda: ops.xor(svg.rect(0, 0, 20, 20), svg.rect(10, 10, 20, 20)),
    "simplify even-odd": lambda: ops.simplify(svg.Path("M0 0 L10 10 L10 0 L0 10 Z").set("fill-rule", "evenodd")),
    "length": lambda: ops.length(svg.circle(0, 0, 10)),
    "at_length on an arc": lambda: ops.at_length("M0 0 A10 10 0 0 1 20 0", 7),
    "between": lambda: ops.between(svg.ellipse(0, 0, 10, 5), 3, 20),
    "exact_bbox": lambda: ops.exact_bbox("M0 0 C10 -10 20 10 30 0"),
    "contains": lambda: [ops.contains(svg.circle(5, 5, 5), 5, 5), ops.contains(svg.circle(5, 5, 5), 0, 0)],
    "stroked round": lambda: ops.stroked("M0 0 Q10 10 20 0", 2, cap="round", join="round"),
    "stroked square bevel": lambda: ops.stroked("M0 0 L10 0 L10 10", 3, cap="square", join="bevel"),
    "dash": lambda: ops.dash(svg.circle(0, 0, 10), 5, 3, offset=1),
    "dash negative offset": lambda: ops.dash(svg.line(0, 0, 50, 0), 4, 2, offset=-7),
    "roughen": lambda: ops.roughen(svg.rect(0, 0, 40, 20), 4, 1, seed=3),
    "roughen open": lambda: ops.roughen(svg.Path("M0 0 Q30 30 60 0"), 3, 2, seed=11),
    "stamp rotate": lambda: ops.stamp(svg.Path("M0 0 Q50 40 100 0"), svg.circle(0, 0, 2), 10),
    "stamp translate": lambda: ops.stamp(svg.line(0, 0, 100, 0), svg.rect(-1, -1, 2, 2), 10, orient="translate"),
    "stamp morph": lambda: ops.stamp(svg.Path("M0 0 Q50 40 100 0"), svg.rect(0, -1, 8, 2), 10, orient="morph"),
    "taper": lambda: ops.taper(svg.line(0, 0, 100, 0), 0, 10, 0),
    "arc round trip": lambda: ops.from_skia(ops.to_skia(svg.PathData("M0 0 A5 5 0 1 0 10 0 Z"))),
    "sample_frames": lambda: ops.sample_frames(svg.circle(0, 0, 10), 5),
    "element length": lambda: svg.rect(0, 0, 10, 5).length,
    "raw path API": _raw,
}


def results() -> str:
    """Every case's result (or its error) as JSON text."""
    found = {}
    for name, case in CASES.items():
        try:
            found[name] = str(case())
        except Exception as error:  # noqa: BLE001
            found[name] = f"error: {type(error).__name__}: {error}"
    return json.dumps(found)
