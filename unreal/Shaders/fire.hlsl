//! blend additive
//! shading unlit
//! twosided
//! use noise
//! in uv p t depth
//! out Alpha1
//! param Power=6.0
// Flames on crossed cards. uv.y is 1 at the bottom.
//! main
float y = 1.0 - uv.y;
float x = (uv.x - 0.5) * 2.0;
float seed = floor(p.x * 9.0 + 40.0) + floor(p.z * 13.0);
float n = nh_fbm(float3(x * 2.4 + seed, y * 2.6 - t * 1.9, t * 0.45 + seed), 5);
float lick = nh_fbm(float3(x * 5.0, y * 4.0 - t * 3.2, seed + t * 0.7), 3);
float shape = (1.0 - abs(x) * (0.95 + y * 0.9)) * (1.05 - y);
float f = saturate((shape + (n - 0.5) * 1.35 + (lick - 0.45) * 0.5 - 0.24) * 2.2) * smoothstep(0.0, 0.06, y);
f *= smoothstep(1.0, 0.75, y) * smoothstep(1.0, 0.8, abs(x));
float3 col = lerp(float3(0.9, 0.10, 0.005), float3(1.0, 0.42, 0.06), smoothstep(0.1, 0.55, f));
col = lerp(col, float3(1.0, 0.80, 0.35), smoothstep(0.55, 1.0, f));
Alpha = f * depth;
return col * f * Power;
