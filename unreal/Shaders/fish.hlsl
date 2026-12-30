//! blend opaque
//! shading lit
//! usage instances
//! use noise
//! in p n uv d2
//! out Rough1 Metal1 Spec1 Glow3
//! param Back=0.030,0.090,0.120 Side=0.420,0.470,0.460 Mark=0.600,0.330,0.030 Stripes=0.0 Lift=0.02
// Swims along +Z. uv.x runs from nose to tail; d is its phase and how hard it swims.
//! main
float belly = smoothstep(-0.55, 0.35, n.y);
float3 col = lerp(Side, Back, smoothstep(0.15, 0.75, belly * 0.5 + n.y * 0.6));
float band = smoothstep(0.35, 0.65, 0.5 + 0.5 * sin(uv.x * Stripes * 6.2832 + 0.6));
col = lerp(col, Mark, band * step(0.5, Stripes) * 0.85);
float line_ = exp(-pow(n.y * 6.0 - 0.6, 2.0)) * (1.0 - step(0.5, Stripes));
col = lerp(col, Mark, line_ * 0.7);
float scale_ = nh_noise(float3(uv.x * 90.0, p.y * 420.0, 1.0));
col *= 0.82 + 0.36 * scale_;
if (uv.y > 0.5) col = lerp(col, Mark * 0.6 + Back * 0.4, 0.7);
Rough = 0.32;
Metal = 0.25 * (1.0 - step(0.5, uv.y));
Spec = 0.6;
Glow = col * float3(0.2, 0.9, 1.0) * Lift;
return col;
//! vertex ix uv t d2
float swing = sin(t * (5.0 + 5.0 * d.y) + d.x * 6.2832 - uv.x * 4.2);
return ix * (swing * Sway * (0.12 + uv.x * uv.x) * (0.5 + 0.5 * d.y));
//! param Sway=4.0
