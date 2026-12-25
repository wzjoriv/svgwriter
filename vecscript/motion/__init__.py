"""
Motion over time: scenes, frame rendering and video.

Sub-packages
------------
video
    Scenes, frame rendering through a pluggable renderer, per-frame animations,
    encoding with ffmpeg, and footage read back from video files.

Notes
-----
The top-level package re-exports this, so ``vs.video``, ``vs.video.Scene``, ``vs.video.Footage`` and ``vs.Video``
work without this path. The group itself imports nothing.

Examples
--------
>>> from vecscript.motion.video import Scene
>>> import vecscript as vs
>>> Scene is vs.video.Scene
True
"""
