G6L observation-window scenery
==============================

Source artwork (AI-generated astronomical-style, not NASA imagery) copied from
the supplied space.zip into source/.

Converted raw textures (24-bit RGB, top-down, no alpha) used by the GL renderer:

  planet.rgb      512x256   planet.jpg, 2:1 crop (west-facing window)
  space-wide.rgb  768x256   space-wide.jpg, 3:1 crop (south-facing window)
  space-dust.rgb  768x256   nebula + 42% deep-field blend (north-facing window)

Textures are sampled with GL_CLAMP_TO_EDGE and window-local UV crops; they are
not tiled. The planet image is deliberately used only in one window.
