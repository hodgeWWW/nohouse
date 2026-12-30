//! blend opaque
//! shading lit
//! usage instances
//! use noise
//! in p d3
//! out Rough1 Spec1
// One mesh for every chip; each carries the colour of what it is worth.
//! main
float a = atan2(p.z, p.x);
float r = length(p.xz) / 0.0215;
float spots = smoothstep(0.52, 0.60, abs(frac(a / 6.28318 * 6.0) - 0.5) * 2.0);
float3 cream = float3(0.50, 0.46, 0.37);
float edge = smoothstep(0.70, 0.74, r);
float3 col = lerp(d, cream, (1.0 - spots) * edge);
col = lerp(col, cream, smoothstep(0.60, 0.63, r) * (1.0 - smoothstep(0.67, 0.70, r)));
// A ring of small diamonds, and a darker middle.
float dia = smoothstep(0.55, 0.62, abs(frac(a / 6.28318 * 24.0) - 0.5) * 2.0) * smoothstep(0.76, 0.79, r) * (1.0 - smoothstep(0.90, 0.93, r));
col = lerp(col, d * 0.4, dia * spots);
col = lerp(col, d * 0.55, 1.0 - smoothstep(0.40, 0.43, r));
Rough = 0.38 + 0.12 * nh_noise(p * 900.0);
Spec = 0.5;
return col * (0.92 + 0.12 * nh_noise(p * 300.0));
