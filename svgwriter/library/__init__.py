"""
Ready-made content: composite shapes, graph diagrams, paints, filters, markers, effects, interactions, presets and fonts.

Sub-packages
------------
paths
    Composite shapes (star, gear, arrow) and the ``drawing`` decorator.
graphs
    Node-link diagrams from networkx, igraph and rustworkx graphs (``svg.graphs.draw_graph``).
patterns, gradients, filters, markers, effects
    Ready-made paints, filters, line markers and effects for any element.
interactions
    Ready-made hover and click responses (``el.interact.button()``).
interpolators
    How two values blend when tweening and morphing (``svg.interpolate``).
preset
    Presets of your own by kind (animation, shape, pattern and more).
fonts
    Fonts from drawings: glyphs, icons and kerning written as OTF, TTF, WOFF and WOFF2.

Notes
-----
The top-level package re-exports these, so ``svg.patterns.stripes()`` and
``svg.FontBuilder`` work without this path. The group itself imports nothing.

Examples
--------
>>> from svgwriter.library import patterns
>>> patterns.stripes().tag
'pattern'
"""
