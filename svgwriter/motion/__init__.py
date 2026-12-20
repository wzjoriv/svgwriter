"""
Motion over time: scenes, frame rendering and video.

Sub-packages
------------
video
    Scenes, frame rendering through a pluggable renderer, per-frame animations,
    encoding with ffmpeg, and footage read back from video files.

Notes
-----
The top-level package re-exports this, so ``svg.video``, ``svg.video.Scene``, ``svg.video.Footage`` and ``svg.Video``
work without this path. The group itself imports nothing.

Examples
--------
>>> from svgwriter.motion.video import Scene
>>> import svgwriter as svg
>>> Scene is svg.video.Scene
True
"""
