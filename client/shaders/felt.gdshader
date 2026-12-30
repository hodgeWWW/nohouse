shader_type spatial;
uniform sampler2D print_tex : filter_linear_mipmap_anisotropic;
uniform vec3 cloth : source_color = vec3(0.045, 0.17, 0.11);
varying vec3 o;
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n2(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y);
}
void vertex() { o = VERTEX; }
void fragment() {
	vec2 p = o.xz;
	float r = length(vec2(max(abs(p.x) - 0.68, 0.0), p.y));   // distance from the spine of the oval
	float mott = n2(p * 7.0) * 0.5 + n2(p * 19.0) * 0.3 + n2(p * 220.0) * 0.35;
	vec3 c = cloth * (0.62 + 0.62 * mott);
	c = mix(c, cloth * vec3(1.5, 1.25, 1.0) * 0.9, smoothstep(0.35, 0.75, n2(p * 3.1 + 5.0)) * 0.35);  // rubbed thin
	c *= 1.0 - 0.45 * smoothstep(0.60, 0.76, r);
	c *= 1.0 - 0.55 * smoothstep(0.052, 0.046, abs(length(p - vec2(0.92, 0.42)) - 0.0)) * step(0.040, length(p - vec2(0.92, 0.42)));  // glass ring
	float ink = texture(print_tex, p / vec2(3.0, 1.640625) + 0.5).r;
	c = mix(c, vec3(0.55, 0.42, 0.17) * (0.5 + 0.6 * mott), ink * 0.62);
	ALBEDO = c;
	ROUGHNESS = 0.96;
	SPECULAR = 0.15;
	RIM = 0.25;
	RIM_TINT = 0.8;
}
