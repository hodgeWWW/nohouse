//! blend masked
//! shading lit
//! usage instances
//! use noise
//! in p n c uv d1
//! out Rough1 Spec1 AO1 Alpha1
//! param Cell=0.0010 Clump=0.0065
// One layer of a coat: the surface again, a little further out, with only the
// hairs left standing. d is 0 at the skin and 1 at the tips.
// uv.x is the way the hair is combed, as a part of a full turn; uv.y how long it is, in centimetres.
//! main
// Hairs lean together in tufts, more so towards the tips.
float3 tuft = nh_hash3(floor(p / Clump + 0.35 * nh_noise(p * 210.0)));
float3 pull = (tuft - 0.5) * Clump * 0.30 * d;
float3 q = (p + pull) / Cell;
float3 i = floor(q - 0.5);
float near = 9.0;
float3 own = float3(0.5, 0.5, 0.5);
for (int k = 0; k < 8; k++) {
	float3 g = i + float3(k & 1, (k >> 1) & 1, (k >> 2) & 1);
	float3 h = nh_hash3(g);
	float3 e = g + 0.2 + 0.6 * h - q;
	float up = dot(e, n);
	e -= n * up;
	// Only the roots that lie in the skin count.
	float l = length(e) + 0.7 * max(0.0, abs(up) - 0.55);
	if (l < near) { near = l; own = h; }
}
float tall = 0.42 + 0.38 * own.x + 0.20 * tuft.x;
float a = 0.56 * (1.0 - 0.80 * d / tall) - near;
if (d > tall) a = -1.0;
// Too far away to see single hairs: let them melt into each other.
float far = smoothstep(0.8, 2.6, nh_wide(q));
a = lerp(a, 0.30 - d * 0.42 + (tuft.y - 0.5) * 0.34, far * 0.75);
Alpha = saturate(a / 0.08 + 0.5);
if (uv.y < 0.03) Alpha = 0.0;
float3 col = pow(max(c.rgb, float3(0.0, 0.0, 0.0)), float3(2.2, 2.2, 2.2));
col *= lerp(0.42, 1.22, pow(d, 0.7)) * lerp(0.72 + 0.56 * own.y, 1.0, far * 0.7) * (0.86 + 0.28 * tuft.z);
// Tips are paler, and a few hairs are white.
col = lerp(col, col * 1.25 + 0.012, smoothstep(0.55, 1.0, d) * 0.8);
col = own.z > 0.965 ? col * 1.5 + 0.03 : col;
Rough = 0.50 + 0.16 * own.y;
Spec = 0.34;
AO = c.a * lerp(0.35, 1.0, d);
return col * lerp(1.0, c.a, 0.5);
//! vertex p nw uv ay d1
float3 side = cross(ay, nw);
side = normalize(side + float3(0.0001, 0.0, 0.0));
float3 up = cross(nw, side);
float way = uv.x * 6.2831853;
float3 comb = cos(way) * side + sin(way) * up;
float wild = nh_noise(p * 60.0) - 0.5;
return (nw * d * (0.52 + 0.25 * wild) + (comb + side * wild * 0.5) * pow(d, 1.5) * 0.80) * uv.y;
