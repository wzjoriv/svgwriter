"""Timing the colour hot paths: single colours, colour arrays and profile conversions."""

from __future__ import annotations

import time
from collections.abc import Callable

import numpy as np

import svgwriter as svg

REPEAT = 5
ARRAY = 1_000_000


def _per_call(function: Callable[[], object], calls: int) -> float:
    """Best microseconds per call over :data:`REPEAT` rounds of *calls* calls."""
    best = float("inf")
    for _ in range(REPEAT):
        start = time.perf_counter()
        for _ in range(calls):
            function()
        best = min(best, time.perf_counter() - start)
    return 1e6 * best / calls


def run(count: int = ARRAY) -> list[tuple[str, float, str]]:
    """Each benchmark as ``(name, value, unit)``; *count* colours in the array benchmarks."""
    from svgwriter._internal._color._icc import coated_cmyk, srgb_to_values, values_to_srgb

    found: list[tuple[str, float, str]] = []
    single = svg.Color(1, 0.5, 0)
    found.append(("scalar construct", _per_call(lambda: svg.Color(1, 0.5, 0), 20_000), "us"))
    found.append(("scalar parse cached", _per_call(lambda: svg.Color.from_string("#ff8000"), 20_000), "us"))
    found.append(("scalar construct + hex", _per_call(lambda: svg.Color(1, 0.5, 0).hex, 20_000), "us"))
    found.append(("scalar hex warm", _per_call(lambda: single.hex, 20_000), "us"))
    found.append(("scalar svg_value", _per_call(single.svg_value, 20_000), "us"))
    found.append(("scalar lighten", _per_call(lambda: single.lighten(0.1), 5_000), "us"))
    found.append(("scalar to oklch", _per_call(lambda: single.to("oklch"), 5_000), "us"))
    found.append(("scalar == ", _per_call(lambda: single == single, 20_000), "us"))
    rgb = np.random.default_rng(0).uniform(0, 1, (count, 3))
    colors = svg.Color(rgb)
    found.append((f"array {count} construct", _per_call(lambda: svg.Color(rgb), 3) / 1e3, "ms"))
    found.append((f"array {count} to oklch", _per_call(lambda: colors.to("oklch"), 3) / 1e3, "ms"))
    found.append((f"array {count} lighten", _per_call(lambda: colors.lighten(0.1), 3) / 1e3, "ms"))
    found.append((f"array {count} rgb", _per_call(lambda: colors.rgb, 3) / 1e3, "ms"))
    found.append((f"array {count} times 0.5", _per_call(lambda: colors * 0.5, 3) / 1e3, "ms"))
    found.append((f"array {count} == colour", _per_call(lambda: colors == single, 3) / 1e3, "ms"))
    coated = coated_cmyk()
    ink = np.array([0.0, 0.8, 1.0, 0.0])
    values_to_srgb(coated, ink)
    found.append(("cmyk to srgb 1 colour", _per_call(lambda: values_to_srgb(coated, ink), 200), "us"))
    found.append(("srgb to cmyk 1 colour", _per_call(lambda: srgb_to_values(coated, ink[:3]), 200), "us"))
    inks = np.random.default_rng(1).uniform(0, 1, (count, 4))
    found.append((f"cmyk to srgb {count}", _per_call(lambda: values_to_srgb(coated, inks), 2) / 1e3, "ms"))
    return found
