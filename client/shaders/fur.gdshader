shader_type spatial;
render_mode cull_back;
// One layer of the coat: the surface again, a little further out, with only
// the hairs left standing. Drawn several times, innermost first.

uniform float layers = 10.0;
varying flat float layer;        // 0 at the skin, 1 at the tips
uniform float len = 0.010;
uniform float cell = 0.0026;
varying vec3 opos;

vec3 hash3(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.xxy + p.yxx) * p.zyx);
}

void vertex() {
	opos = VERTEX;
	layer = (float(INSTANCE_ID) + 1.0) / layers;
	// Hairs leave the skin upright and then give in to gravity.
	VERTEX += normalize(NORMAL + vec3(0.0, -0.75, 0.0) * layer) * len * layer;
}

void fragment() {
	// Slightly longer cells along the lie of the coat.
	vec3 q = opos * vec3(1.0, 0.72, 1.0) / cell;
	vec3 id = floor(q), f = fract(q) - 0.5;
	vec3 r = hash3(id);
	float tall = 0.45 + 0.55 * r.x;
	float d = length(f - (r - 0.5) * 0.35) * 2.0;
	float a = (1.0 - layer / tall) * 1.25 - d * 0.55 + 0.12;
	// Too far away to see single hairs: let them melt into each other.
	float far = smoothstep(0.5, 1.6, length(fwidth(q)));
	a = mix(a, 0.55 - layer * 0.62, far * 0.6);
	ALPHA = clamp(a / max(fwidth(a), 0.02) + 0.5, 0.0, 1.0);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	vec3 base = pow(max(COLOR.rgb, vec3(0.0)), vec3(2.2));
	base *= mix(0.66, 1.10, layer) * mix(0.86 + 0.28 * r.y, 1.0, far);
	ALBEDO = base * mix(1.0, COLOR.a, 0.55);
	AO = COLOR.a * mix(0.6, 1.0, layer);
	AO_LIGHT_AFFECT = 0.55;
	ROUGHNESS = 0.85;
	SPECULAR = 0.2;
	RIM = 0.30;
	RIM_TINT = 0.75;
}
