# Animation export

Scenes, frame rendering, video backends and footage. `svg.video.Scene`, `svg.video.Footage` and `svg.Video` are
exported at the top level as well.

```{eval-rst}
.. autosummary::

   svgwriter.motion.video.Scene
   svgwriter.motion.video.Scene.attach
   svgwriter.motion.video.Scene.bake
   svgwriter.motion.video.Scene.to_video
   svgwriter.motion.video.Footage
   svgwriter.motion.video.Footage.trim
   svgwriter.motion.video.Footage.from_array
   svgwriter.motion.video.Footage.load_async
   svgwriter.motion.video.VideoBackend
   svgwriter.motion.video.VideoBackend.configure
   svgwriter.motion.video.Video
   svgwriter.motion.video.clear_cache
   svgwriter.motion.video.load_scenes
```

```{eval-rst}
.. automodule:: svgwriter.motion.video
   :members:
```

## Per-frame animations

```{eval-rst}
.. automodule:: svgwriter.motion.video.per_frame
   :members:
```
