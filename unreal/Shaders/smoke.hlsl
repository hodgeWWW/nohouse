//! blend translucent
//! shading unlit
//! usage instances
//! twosided
//! use noise
//! in uv d2 t depth
//! out Alpha1
//! param Color=0.30,0.27,0.24
// A puff on a card. d is how thick it is and which one it is.
//! main
float2 q = uv * 2.0 - 1.0;
float n = nh_fbm(float3(q * 1.3 + d.y * 17.0, t * 0.12 + d.y * 5.0), 3);
// Many thin ones lie over each other, so no single one may show an edge.
float a = saturate(1.0 - dot(q, q) * (0.85 + 0.5 * n));
Alpha = saturate(a * a * (0.8 + 0.4 * n) * d.x) * depth;
return Color * (0.9 + 0.2 * n);
