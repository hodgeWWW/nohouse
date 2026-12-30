//! blend opaque
//! shading lit
//! usage instances
//! twosided
//! use noise
//! in p uv
//! out Rough1 Spec1 Glow3
//! main
float rib = smoothstep(0.10, 0.02, abs(uv.x - 0.5));
float3 col = lerp(float3(0.060, 0.070, 0.014), float3(0.140, 0.120, 0.022), nh_noise(p * 6.0)) * (0.7 + 0.5 * rib);
Rough = 0.45;
Spec = 0.5;
Glow = col * float3(0.35, 1.0, 0.45) * 0.06;
return col;
//! vertex p t d1
float h = p.y * p.y / (p.y + 2.5);
float a = sin(t * 0.55 + d * 6.2832 + p.y * 0.55);
float b = sin(t * 0.41 + d * 11.0 + p.y * 0.8);
return float3(a, b, -0.10 * abs(a)) * h * 14.0;
