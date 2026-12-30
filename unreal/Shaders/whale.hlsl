//! blend opaque
//! shading lit
//! usage instances
//! use noise
//! in p n uv
//! out Rough1 Spec1 Glow3
// As the fish, but its tail goes up and down.
//! main
float n1 = nh_fbm(p * 1.3, 4);
float pale = smoothstep(0.05, -0.45, n.y + (n1 - 0.5) * 0.4);
float3 col = lerp(float3(0.030, 0.040, 0.048), float3(0.28, 0.30, 0.29), pale);
float groove = smoothstep(0.6, 1.0, sin(p.x * 60.0)) * pale * (1.0 - smoothstep(0.35, 0.5, uv.x));
col *= 1.0 - 0.5 * groove;
col = lerp(col, float3(0.30, 0.30, 0.27), smoothstep(0.70, 0.78, nh_noise(p * 7.0)) * 0.35);
Rough = 0.5;
Spec = 0.4;
Glow = col * float3(0.10, 0.55, 0.70) * 0.12;
return col;
//! vertex iy uv t
return iy * (sin(t * 0.75 - uv.x * 2.6) * 95.0 * uv.x * uv.x);
