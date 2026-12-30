shader_type spatial;
// Procedural room surfaces, mapped in world space.
// kind: 0 planks, 1 brick, 2 plaster over wainscot, 3 polished wood grain, 4 leather
uniform int kind = 0;
uniform vec3 a : source_color = vec3(0.20, 0.11, 0.06);
uniform vec3 b : source_color = vec3(0.09, 0.045, 0.025);
uniform float gloss = 0.5;
uniform vec4 traps[6];      // x, z, cos, sin of each trapdoor
uniform float trap_open[6];
varying vec3 w;
varying vec3 wn;

float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n2(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { return n2(p) * 0.5 + n2(p * 2.03 + 7.1) * 0.27 + n2(p * 4.1 + 3.7) * 0.15 + n2(p * 8.3) * 0.08; }

void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float grain(vec2 p) { return fbm(vec2(p.x * 38.0 + fbm(p * vec2(6.0, 1.5)) * 6.0, p.y * 1.7)); }

void fragment() {
	vec2 p = abs(wn.y) > 0.6 ? w.xz : abs(wn.x) > 0.6 ? w.zy : w.xy;
	float height = 0.0;
	vec3 col;
	float rough = 1.0 - gloss;
	if (kind == 0) {
		for (int i = 0; i < 6; i++) {
			vec2 q = w.xz - traps[i].xy;
			q = vec2(q.x * traps[i].z - q.y * traps[i].w, q.x * traps[i].w + q.y * traps[i].z);
			if (trap_open[i] > 0.5 && max(abs(q.x), abs(q.y)) < 0.44) discard;
		}
		float bw = 0.145;
		float id = floor(p.x / bw);
		float x = fract(p.x / bw);
		float y = p.y + h21(vec2(id, 3.0)) * 5.0;
		float cell = floor(y / 1.9);
		float seam = min(min(x, 1.0 - x) * bw, abs(fract(y / 1.9) - 0.0) * 1.9);
		float g = grain(vec2(p.x + id * 3.7, y + cell * 9.0));
		col = mix(b, a, clamp(g * 1.2 - 0.1 + (h21(vec2(id, cell)) - 0.5) * 0.7, 0.0, 1.0));
		float gap = smoothstep(0.0, 0.004, seam);
		col *= mix(0.12, 1.0, gap);
		height = gap * 0.6 + g * 0.3;
		float worn = fbm(w.xz * 1.6 + 4.0);
		rough = mix(rough, 0.92, smoothstep(0.42, 0.68, worn));
		col *= 0.8 + 0.4 * worn;
	} else if (kind == 1) {
		vec2 s = p / vec2(0.235, 0.078);
		s.x += 0.5 * mod(floor(s.y), 2.0) + (n2(p * 20.0) - 0.5) * 0.02;
		vec2 id = floor(s), f = fract(s);
		vec2 e = min(f, 1.0 - f) * vec2(0.235, 0.078);
		float m = smoothstep(0.003, 0.010, min(e.x, e.y) + (n2(p * 60.0) - 0.5) * 0.004);
		float r = h21(id);
		vec3 brick = mix(b, a, r) * (0.65 + 0.7 * fbm(p * 26.0 + r * 9.0));
		brick = mix(brick, vec3(0.10, 0.09, 0.085), step(0.90, r) * 0.6);
		col = mix(vec3(0.085, 0.078, 0.07) * (0.6 + 0.6 * n2(p * 90.0)), brick, m);
		col *= 0.65 + 0.6 * fbm(p * 0.9);
		height = m * 2.2 + fbm(p * 45.0) * 0.9 + r * 0.6;
		rough = 0.88;
	} else if (kind == 2) {
		float y = w.y;
		if (y < 1.05) {
			float x = fract(p.x / 0.11);
			float g = grain(p * vec2(1.0, 1.0));
			float gap = smoothstep(0.0, 0.06, min(x, 1.0 - x));
			col = b * (0.5 + 0.9 * g) * mix(0.25, 1.0, gap);
			height = gap;
			rough = 0.5;
		} else {
			float st = fbm(p * 2.3);
			col = a * (0.55 + 0.6 * st) * (0.85 + 0.15 * fbm(p * 30.0));
			height = fbm(p * 30.0) * 0.5;
			rough = 0.9;
		}
	} else if (kind == 3) {
		float g = grain(p.yx * vec2(0.8, 1.0));
		col = mix(b, a, clamp(g * 1.3 - 0.1, 0.0, 1.0));
		height = g * 0.12;
		rough = mix(rough, rough + 0.2, g);
	} else {
		float c = fbm(p * 70.0);
		col = mix(b, a, 0.4 + 0.6 * c) * (0.75 + 0.5 * fbm(p * 6.0));
		height = c * 0.6;
		rough = mix(rough, 0.75, smoothstep(0.45, 0.7, fbm(p * 5.0)));
	}
	vec3 dx = dFdx(VERTEX), dy = dFdy(VERTEX);
	float hx = dFdx(height), hy = dFdy(height);
	vec3 r1 = cross(dy, NORMAL), r2 = cross(NORMAL, dx);
	float det = dot(dx, r1);
	float amt = 0.0025 * clamp(1.5 - length(VERTEX) * 0.16, 0.15, 1.0);
	NORMAL = normalize(abs(det) * NORMAL - sign(det) * (hx * r1 + hy * r2) * amt);
	ALBEDO = col;
	ROUGHNESS = clamp(rough, 0.05, 1.0);
	SPECULAR = 0.45;
}
