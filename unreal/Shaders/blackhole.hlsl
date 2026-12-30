//! blend opaque
//! shading unlit
//! twosided
//! use noise
//! in p t
//! param Power=1.0 Dist=15.0 Tilt=0.21 Speed=1.0
// The sky round a black hole. Light is followed step by step as it bends past;
// lengths are in units of the hole's own radius. The hole is at -Z.
float3 nh_stars(float3 d) {
	float3 col = float3(0.0, 0.0, 0.0);
	for (int k = 0; k < 2; k++) {
		float f = k == 0 ? 90.0 : 210.0;
		float3 q = d * f;
		float3 id = floor(q);
		float3 r = nh_hash3(id + float(k) * 31.0);
		float3 at = (id + 0.25 + r * 0.5) / f;
		float far = length(cross(d, normalize(at)));
		float size = k == 0 ? 0.00085 : 0.00055;
		float on = step(k == 0 ? 0.955 : 0.93, frac(r.x * 91.7 + r.y * 13.3));
		float bright = pow(frac(r.z * 57.3), 6.0) * 9.0 + 0.35;
		float3 tint = lerp(float3(1.0, 0.72, 0.48), float3(0.62, 0.78, 1.0), frac(r.y * 23.1));
		col += tint * on * bright * exp(-far * far / (size * size));
	}
	// A band of dust and far suns.
	float band = exp(-pow(dot(d, normalize(float3(0.35, 0.86, 0.30))) * 2.6, 2.0));
	float n = nh_fbm(d * 5.0 + 3.0, 5);
	float dust = nh_fbm(d * 11.0 + 9.0, 4);
	col += band * lerp(float3(0.020, 0.026, 0.060), float3(0.110, 0.070, 0.055), n) * smoothstep(0.30, 0.75, n) * (1.3 - dust);
	col += float3(0.05, 0.012, 0.045) * smoothstep(0.52, 0.85, nh_fbm(d * 2.3 + 17.0, 4)) * 0.5;
	return col;
}
float4 nh_disc(float3 at, float r, float3 dir, float t) {
	float a = atan2(at.z, at.x);
	float turn = t * 2.2 / pow(r, 1.5);
	float inner = smoothstep(2.6, 3.3, r);
	float outer = 1.0 - smoothstep(8.0, 13.5, r);
	// Streaks drawn out along the way round. Two, faded into each other, so that they never wind up.
	float dens = 0.0;
	for (int k = 0; k < 2; k++) {
		float ph = frac(t * 0.012 + 0.5 * float(k));
		float ang = a - turn - (ph - 0.5) * 60.0 / pow(r, 1.5);
		float3 q = float3(cos(ang) * 1.3, sin(ang) * 1.3, r * 2.7 + float(k) * 9.0);
		float n = nh_fbm(q * float3(1.4, 1.4, 1.0), 4) * 0.62 + nh_noise(float3(q.xy * 2.5, r * 11.0)) * 0.38;
		dens += n * (1.0 - abs(ph * 2.0 - 1.0));
	}
	dens = smoothstep(0.24, 0.74, dens) * inner * outer;
	// Hotter near the edge, and brighter where it comes towards us.
	float3 way = normalize(float3(-at.z, 0.0, at.x));
	float v = 0.62 / sqrt(max(r - 1.0, 0.4));
	float boost = pow(1.0 / (1.0 + v * dot(way, dir)), 3.4);
	float heat = pow(3.0 / r, 1.7) * boost;
	float3 col = lerp(float3(1.0, 0.24, 0.045), float3(1.0, 0.62, 0.26), saturate(heat * 1.2));
	col = lerp(col, float3(0.92, 0.95, 1.0), saturate(heat * 0.55 - 0.35));
	return float4(col * heat * 5.5, saturate(dens * 1.25));
}
//! main
float3 d = normalize(p);
// Tip the disc, so that one looks a little down on it.
float ct = cos(Tilt);
float st = sin(Tilt);
float3 pos = float3(0.0, st * Dist, ct * Dist);
float3 dir = float3(d.x, d.y * ct + d.z * st, d.z * ct - d.y * st);
float lean = 0.14;
dir = float3(dir.x * cos(lean) - dir.y * sin(lean), dir.x * sin(lean) + dir.y * cos(lean), dir.z);
pos = float3(pos.x * cos(lean) - pos.y * sin(lean), pos.x * sin(lean) + pos.y * cos(lean), pos.z);
float3 light = float3(0.0, 0.0, 0.0);
float see = 1.0;
float fell = 0.0;
float past = dot(-pos, dir);
float miss = length(pos + dir * past);
if (past > 0.0 && miss < 22.0) {
	float3 hh = cross(pos, dir);
	float h2 = dot(hh, hh);
	for (int i = 0; i < 120; i++) {
		float r = length(pos);
		if (r < 1.0) { fell = 1.0; break; }
		if (r > 40.0 && dot(pos, dir) > 0.0) break;
		float s = clamp((r - 0.9) * 0.16, 0.03, 1.2);
		if (abs(pos.y) < 1.0) s = min(s, 0.06 + abs(pos.y) * 0.55 + r * 0.03);
		float3 next = pos + dir * s;
		dir = dir - pos * (1.5 * h2 / pow(r, 5.0)) * s;
		if (pos.y * next.y < 0.0) {
			float3 hit = lerp(pos, next, pos.y / (pos.y - next.y));
			float rh = length(hit);
			if (rh > 2.5 && rh < 13.6) {
				float4 g = nh_disc(hit, rh, normalize(dir), t * Speed);
				light += g.rgb * g.a * see;
				see *= 1.0 - g.a * 0.85;
			}
		}
		// A thin glow hangs over the disc.
		float flat_ = length(pos.xz);
		light += float3(1.0, 0.36, 0.12) * (0.018 * s * see * exp(-abs(pos.y) * 5.0) * smoothstep(2.4, 4.0, flat_) * (1.0 - smoothstep(6.0, 13.0, flat_)));
		pos = next;
	}
}
light += nh_stars(normalize(dir)) * pow(see, 4.0) * (1.0 - fell);
return light * Power;
