Each file here becomes the material `M_<name>`. The lines that start with `//!` say how:

- `blend`: opaque, masked, translucent or additive. `shading`: lit or unlit.
- `in`: what the code may use. `p` is the place on the mesh and `n` its normal, both in the
  scene's axes (metres, Y up). `ax ay az` are those axes in the world. `c` vertex colour,
  `uv`, `t` seconds, `v` towards the camera, `d` the numbers given to each instance.
- `out`: extra results. `param`: what a material instance can change.
- `use noise` pastes in `noise.inc`.
- After `//! vertex` comes code that returns how far to move the vertex, in centimetres of the world.

The main part returns the base colour, or the light given off if `shading` is unlit.
`tools/shaders.py` compiles all of them outside Unreal.
