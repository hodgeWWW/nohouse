//! blend opaque
//! shading lit
//! usage nanite
//! use noise
//! in p n c uv ax ay az v
//! out Normal3 Rough1 Metal1 Spec1 AO1
// Characters. Vertex colour is sRGB albedo with baked shade in alpha.
// uv.x is roughness, plus what kind of cloth or skin it is as a whole number.
// uv.y is the stuff: cloth 0, skin .25, fur .5, hard .75, metal 1; two more on sleeves.
// Cloth: 0 cotton, 1 tweed, 2 herringbone, 3 pinstripe, 4 knit, 5 silk, 6 leather, 7 velvet, 8 gabardine, 9 ripstop, 10 check, 11 rib.
// Skin: 0 plain, 1 scales, 2 warts, 3 a wet nose, 4 pads.
// Detail smaller than a pixel only sparkles, so it fades out.
float nh_keep(float w, float size) { return 1.0 - smoothstep(0.30, 0.95, w / size); }
// Threads: how high the cloth is at a place on it, in units of a thread, and which thread is on top.
float2 nh_weave(float2 q, float kind) {
	// kind 0: one over, one under. 1: twill, two over, two under, one further every row.
	float2 i = floor(q);
	float2 f = frac(q) - 0.5;
	float s = kind < 0.5 ? frac((i.x + i.y) * 0.5) * 2.0 : step(0.5, frac((i.x + i.y) * 0.25 + 0.01));
	float warp = 1.0 - 3.2 * f.x * f.x;
	float weft = 1.0 - 3.2 * f.y * f.y;
	float r = s > 0.5 ? i.x * 7.13 + 0.5 : i.y * 3.71 + 100.5;
	return float2(s > 0.5 ? warp - 0.6 * f.y * f.y : weft - 0.6 * f.x * f.x, r);
}
// Cells of irregular size: x is how far the edge is, y a number of the cell's own.
float2 nh_cells(float3 q) {
	float3 i = floor(q);
	float3 f = frac(q);
	float a = 9.0;
	float b = 9.0;
	float id = 0.0;
	for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) for (int z = -1; z <= 1; z++) {
		float3 g = float3(x, y, z);
		float3 h = nh_hash3(i + g);
		float3 e = g + 0.5 + (h - 0.5) * 0.75 - f;
		float l = dot(e, e);
		if (l < a) { b = a; a = l; id = h.x; } else if (l < b) b = l;
	}
	return float2(sqrt(b) - sqrt(a), id);
}
struct NhStuff {
	float kind; float cloth; float skin; float fur; float around; float w;
	// Height in millimetres; x how light or dark, y how much it shines.
	float Look(float3 p, float3 n, out float2 tone) {
		tone = float2(1.0, 0.0);
		float h = 0.0;
		if (cloth > 0.5) {
			float round = atan2(p.x, p.z);
			float2 q = float2(round * around, p.y);
			// Where the cloth faces up or down there is no way round.
			if (abs(n.y) > 0.75) q = p.xz;
			float slub = nh_noise(float3(q * 90.0, 3.0)) - 0.5;
			if (kind < 0.5) {
				float2 t = nh_weave(q * 720.0 + slub * 0.5, 0.0);
				float k = nh_keep(w, 0.0028);
				h = 0.10 * t.x * k + 0.10 * slub;
				tone.x = 1.0 + (0.10 * (t.x - 0.5) + 0.12 * (nh_hash(float3(t.y, 1.0, 2.0)) - 0.5)) * k + 0.06 * slub;
			} else if (kind < 1.5 || (kind > 9.5 && kind < 10.5)) {
				float2 t = nh_weave(q * 480.0 + slub * 0.9, 1.0);
				float k = nh_keep(w, 0.0042);
				float fleck = nh_hash(floor(float3(q * 480.0, 5.0)));
				h = 0.22 * t.x * k + 0.35 * slub;
				tone.x = 1.0 + (0.22 * (t.x - 0.5) + 0.42 * (nh_hash(float3(t.y, 1.0, 2.0)) - 0.5)) * k + 0.30 * slub + (fleck > 0.985 ? 0.9 : 0.0) * k;
				if (kind > 9.0) {
					float2 g = abs(frac(q / 0.034) - 0.5);
					tone.x *= 1.0 + 0.55 * (smoothstep(0.05, 0.03, abs(g.x - 0.25)) + smoothstep(0.05, 0.03, abs(g.y - 0.25))) - 0.25 * (step(0.38, g.x) + step(0.38, g.y));
				}
			} else if (kind < 2.5) {
				float s = q.x / 0.011;
				float side = abs(frac(s * 0.5) - 0.5) * 2.0;
				float2 r = float2(q.y + side * 0.011, side * 0.011);
				float l = frac(r.x / 0.0030);
				float k = nh_keep(w, 0.0030);
				h = 0.16 * (1.0 - 4.0 * (l - 0.5) * (l - 0.5)) * k + 0.12 * slub;
				tone.x = 1.0 + 0.55 * (smoothstep(0.25, 0.4, l) - smoothstep(0.75, 0.9, l) - 0.4) * k + 0.18 * slub;
			} else if (kind < 3.5) {
				float2 t = nh_weave(q * 640.0, 1.0);
				float k = nh_keep(w, 0.0032);
				float gap = round * around;
				float n0 = max(1.0, floor(6.2832 * around / 0.0165 + 0.5));
				float s = abs(frac(round / 6.2832 * n0) - 0.5) / n0 * 6.2832 * around;
				float wide = max(0.00075, w * 0.55);
				float line_ = (1.0 - smoothstep(wide * 0.75, wide * 1.35, s)) * min(1.0, 0.00075 / wide) * lerp(1.0, 0.65 + 0.7 * step(0.35, frac(q.y * 420.0)), k);
				h = 0.12 * t.x * k + 0.10 * slub + 0.06 * line_;
				tone.x = 1.0 + (0.16 * (t.x - 0.5) + 0.20 * (nh_hash(float3(t.y, 1.0, 2.0)) - 0.5)) * k + 0.10 * slub;
				tone.y = -line_;
			} else if (kind < 4.5 || kind > 10.5) {
				// Knitted: rows of little Vs. Ribs are the same, pulled together.
				float2 cell = kind > 10.5 ? float2(0.0048, 0.0040) : float2(0.0066, 0.0054);
				float2 g = q / cell;
				float side = abs(frac(g.x) - 0.5) * 2.0;
				float y = frac(g.y + side * 0.72);
				float yarn = sqrt(saturate(1.0 - pow(abs(y - 0.5) * 2.0, 2.0) * 0.9)) * sqrt(saturate(1.0 - pow(abs(side - 0.52) * 1.9, 2.0)));
				float k = nh_keep(w, 0.0060);
				float ply = sin((g.x * 9.0 + g.y * 5.0) * 6.2832) * 0.06;
				h = (0.85 * yarn + ply) * k + 0.3 * slub;
				if (kind > 10.5) { float rib = 0.5 + 0.5 * cos(g.x * 6.2832 / 2.0); h += rib * 1.3; tone.x *= 0.72 + 0.38 * rib; }
				tone.x *= 1.0 + (0.75 * (yarn - 0.62) + 0.10 * (nh_hash(float3(floor(g), 1.0)) - 0.5)) * k + 0.15 * slub;
			} else if (kind < 5.5) {
				float k = nh_keep(w, 0.0022);
				h = 0.03 * sin(q.x * 5200.0 + q.y * 1500.0) * k + 0.05 * slub;
				tone.x = 1.0 + 0.05 * sin(q.x * 2600.0 + q.y * 2600.0) * k;
			} else if (kind < 6.5) {
				float2 c1 = nh_cells(p * 330.0);
				float2 c2 = nh_cells(p * 130.0 + 7.0);
				float worn = smoothstep(0.55, 0.85, nh_noise(p * 24.0) * 0.6 + nh_noise(p * 71.0) * 0.4);
				h = 0.30 * smoothstep(0.0, 0.30, c1.x) * nh_keep(w, 0.0035) + 0.28 * smoothstep(0.0, 0.22, c2.x) * nh_keep(w, 0.009);
				tone.x = 0.86 + 0.18 * smoothstep(0.0, 0.25, c2.x) + 0.55 * worn;
				tone.y = 0.35 - 0.5 * worn;
			} else if (kind < 7.5) {
				h = 0.35 * nh_noise(p * float3(260.0, 200.0, 260.0)) * nh_keep(w, 0.004) + 0.9 * nh_noise(p * 42.0);
				tone.x = 0.80 + 0.42 * nh_noise(p * float3(30.0, 18.0, 30.0));
			} else if (kind < 8.5) {
				float l = frac((q.x * 0.9 + q.y) / 0.0021);
				float k = nh_keep(w, 0.0021);
				h = 0.14 * (1.0 - 4.0 * (l - 0.5) * (l - 0.5)) * k + 0.20 * slub;
				tone.x = 1.0 + 0.24 * (abs(l - 0.5) * 2.0 - 0.5) * -k + 0.16 * slub;
			} else {
				float2 g = abs(frac(q / 0.0062) - 0.5);
				float grid = smoothstep(0.40, 0.46, max(g.x, g.y));
				float2 t = nh_weave(q * 900.0, 0.0);
				h = 0.16 * grid * nh_keep(w, 0.006) + 0.06 * t.x * nh_keep(w, 0.0022);
				tone.x = 1.0 + 0.16 * grid * nh_keep(w, 0.006);
				tone.y = 0.12;
			}
		}
		if (skin > 0.5) {
			if (kind > 0.5 && kind < 1.5) {
				float2 a = nh_cells(p * float3(105.0, 95.0, 95.0));
				float2 b = nh_cells(p * 330.0 + 3.0);
				float plate = smoothstep(0.02, 0.34, a.x);
				h = (1.55 * plate + 0.35 * a.y) * nh_keep(w, 0.010) + 0.16 * smoothstep(0.0, 0.3, b.x) * nh_keep(w, 0.0035);
				tone.x = lerp(0.50, 0.86 + 0.34 * a.y, plate);
				tone.y = 0.16 * plate;
			} else if (kind > 1.5 && kind < 2.5) {
				float2 a = nh_cells(p * 150.0);
				float2 b = nh_cells(p * 52.0 + 11.0);
				float big = step(0.62, b.y) * smoothstep(0.30, 0.62, b.x);
				h = 0.55 * smoothstep(0.05, 0.55, a.x) * nh_keep(w, 0.007) + 1.1 * big + 0.12 * nh_noise(p * 700.0) * nh_keep(w, 0.002);
				tone.x = (0.80 + 0.22 * smoothstep(0.0, 0.5, a.x)) * lerp(1.0, 0.62, big * 0.8);
				tone.y = 0.10 * nh_noise(p * 60.0);
			} else if (kind > 2.5 && kind < 3.5) {
				float2 a = nh_cells(p * 420.0);
				h = 0.22 * smoothstep(0.0, 0.35, a.x) * nh_keep(w, 0.0028);
				tone.x = 0.8 + 0.25 * smoothstep(0.0, 0.3, a.x);
				tone.y = 0.45;
			} else {
				float2 a = nh_cells(p * 560.0);
				h = 0.10 * smoothstep(0.0, 0.4, a.x) * nh_keep(w, 0.0022) + 0.25 * nh_noise(p * 150.0);
				tone.x = 0.9 + 0.14 * nh_noise(p * 120.0);
			}
		}
		if (fur > 0.5) {
			h = 1.1 * nh_noise(p * float3(900.0, 150.0, 900.0)) * nh_keep(w, 0.0022) + 1.0 * nh_noise(p * float3(330.0, 80.0, 330.0)) * nh_keep(w, 0.006);
			tone.x = 0.70 + 0.30 * nh_noise(p * float3(330.0, 80.0, 330.0));
		}
		return h;
	}
};
//! main
float sleeve = step(1.5, uv.y);
float m = uv.y - 2.0 * sleeve;
NhStuff s;
s.kind = floor(uv.x + 0.002);
s.cloth = 1.0 - step(0.12, m);
s.skin = step(0.12, m) * (1.0 - step(0.37, m));
s.fur = step(0.37, m) * (1.0 - step(0.62, m));
s.around = lerp(0.165, 0.052, sleeve);
s.w = nh_wide(p);
float metal = step(0.88, m);
float2 tone;
float2 other;
float h = s.Look(p, n, tone);
float e = max(0.0003, s.w * 0.6);
float3 g = (float3(s.Look(p + float3(e, 0, 0), n, other), s.Look(p + float3(0, e, 0), n, other), s.Look(p + float3(0, 0, e), n, other)) - h) / e * 0.001;
float3 nw = normalize(n.x * ax + n.y * ay + n.z * az);
g = g.x * ax + g.y * ay + g.z * az;
g -= nw * dot(g, nw);
Normal = normalize(nw - g / max(1.0, length(g) * 0.9));
float3 col = pow(max(c.rgb, float3(0.0, 0.0, 0.0)), float3(2.2, 2.2, 2.2));
col *= max(0.05, tone.x);
// The stripe of a pinstripe
col = lerp(col, float3(0.42, 0.43, 0.45), saturate(-tone.y) * 0.75);
col *= 0.94 + 0.11 * nh_noise(p * 34.0);
// Creases keep a little dirt.
col *= lerp(1.0, c.a, 0.60);
float edge = pow(1.0 - saturate(dot(nw, v)), 3.0);
float velvet = s.cloth * step(6.5, s.kind) * (1.0 - step(7.5, s.kind));
float soft = s.cloth * (1.0 - step(4.5, s.kind) * (1.0 - step(6.5, s.kind)));
// Loose fibres catch the light along the edge, a pile most of all.
col = lerp(col, col * 1.7 + 0.018, edge * (0.8 * s.fur + 0.7 * soft));
col = lerp(col * 0.45, col * 2.4 + 0.006, velvet * smoothstep(0.2, 1.0, 1.0 - saturate(dot(nw, v))) ) * velvet + col * (1.0 - velvet);
AO = c.a;
float rough = frac(uv.x + 0.002) - 0.002;
Rough = clamp(rough * (1.0 - max(0.0, tone.y)), 0.06, 1.0);
Metal = metal;
Spec = lerp(0.5, 0.25, saturate(soft + s.fur));
return col;
