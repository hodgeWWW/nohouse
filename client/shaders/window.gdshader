shader_type spatial;
render_mode unshaded;
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
void fragment() {
	vec2 u = UV;
	float glow = 0.0;
	for (int i = 0; i < 3; i++) {
		float k = float(i);
		vec2 q = u * vec2(26.0 + k * 14.0, 2.0 + k);
		float col = floor(q.x);
		q.y -= TIME * (0.5 + h21(vec2(col, k)) * 0.9);
		float d = h21(vec2(col, floor(q.y) + k * 7.0));
		glow += step(0.72, d) * smoothstep(0.5, 0.0, abs(fract(q.x) - 0.5)) * fract(q.y) * 0.35;
	}
	float lamp = smoothstep(0.55, 0.0, length((u - vec2(0.68, 0.25)) * vec2(1.6, 1.0)));
	ALBEDO = vec3(0.10, 0.17, 0.30) * (0.35 + 0.5 * (1.0 - u.y)) + vec3(0.45, 0.60, 0.85) * lamp * 0.8 + vec3(0.4, 0.55, 0.8) * glow;
}
