//! blend opaque
//! shading lit
//! usage nanite instances
//! use noise
//! in p n
//! out Rough1 Spec1 AO1
//! param Frost=1.0
// Needles, darker inside, with snow on what faces up. The trunk is within 12 cm of the middle.
//! main
float r = length(p.xz);
float n1 = nh_noise(p * 14.0);
float n2 = nh_noise(p * 47.0);
float3 col = lerp(float3(0.010, 0.026, 0.014), float3(0.030, 0.062, 0.030), n1) * (0.55 + 0.9 * n2);
if (r < 0.13 && p.y < 1.6) col = float3(0.055, 0.036, 0.024) * (0.6 + 0.8 * n1);
float snow = smoothstep(0.28, 0.62, n.y + (n1 - 0.5) * 0.7) * Frost;
AO = saturate(0.30 + r * 0.55);
Rough = 0.85;
Spec = 0.25;
return lerp(col, float3(0.78, 0.82, 0.88), snow * 0.85);
