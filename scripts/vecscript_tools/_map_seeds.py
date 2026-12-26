"""The map data shipped with vecscript: each seed request fetched from its provider into ``geo/data``.

``vs.geo.place`` and ``vs.geo.fetch`` read these files as their provider's cache, so the requests below work
offline (the docs and tests use them). Regenerate them with ``python scripts/dev.py vecscript map-seeds``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

SEEDS: Final = (
    {"provider": "osm", "query": "Lawrence, Massachusetts", "dist": 400.0, "network": "walk"},
)
"""The requests shipped: downtown Lawrence, Massachusetts (the Merrimack River, the canals and mills, the
Common), with every walkable street."""


def build() -> list[Path]:
    """Fetch every seed from the network, bypassing the caches, and write it into the package; the files."""
    from vecscript._internal._presets import MAP_PROVIDERS
    from vecscript.library.geo._map_cache import cache_key, encode
    from vecscript.library.geo._providers import LAYERS, SEED_DIR

    written = []
    for seed in SEEDS:
        provider = MAP_PROVIDERS.get(seed["provider"])()
        data = provider.fetch(seed["query"], dist=seed["dist"], network=seed["network"], cache=False)
        key = cache_key(seed["provider"], seed["query"], seed["dist"], LAYERS, seed["network"])
        target = SEED_DIR / seed["provider"] / f"{key}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = encode((seed["query"], seed["dist"], LAYERS, seed["network"]), data)
        target.write_text(json.dumps(raw, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        written.append(target)
    return written
