//! blend masked
//! shading lit
//! usage instances
//! use noise
//! in p c d1
//! out Rough1 Spec1 AO1 Alpha1
//! param Len=1.0 Cell=0.0030
// One layer of a coat: the surface again, a little further out, with only the
// hairs left standing. d is 0 at the skin and 1 at the tips.
//! main
float3 q = p * float3(1.0, 0.72, 1.0) / Cell;
float3 r = nh_hash3(floor(q));
float3 f = frac(q) - 0.5;
float tall = 0.45 + 0.55 * r.x;
float a = (1.0 - d / tall) * 1.25 - length(f - (r - 0.5) * 0.35) * 1.1 + 0.12;
// Too far away to see single hairs: let them melt into each other.
float far = smoothstep(0.9, 2.6, nh_wide(q));
a = lerp(a, 0.55 - d * 0.62 + (r.z - 0.5) * 0.3, far * 0.6);
Alpha = saturate(a / 0.06 + 0.5);
float3 col = pow(max(c.rgb, float3(0.0, 0.0, 0.0)), float3(2.2, 2.2, 2.2));
col *= lerp(0.55, 1.15, d) * lerp(0.84 + 0.32 * r.y, 1.0, far);
Rough = 0.62;
Spec = 0.3;
AO = c.a * lerp(0.5, 1.0, d);
return col * lerp(1.0, c.a, 0.55);
//! vertex p nw d1
float lie = 0.75 * d + 0.12 * nh_noise(p * 45.0);
return normalize(nw + float3(0.0, 0.0, -1.0) * lie) * Len * d;
