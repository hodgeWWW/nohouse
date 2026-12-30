shader_type spatial;
// Characters. Vertex colour = sRGB albedo + baked occlusion,
// UV.x = roughness, UV.y = material (cloth 0, skin .25, fur .5, hard .75, metal 1).

varying vec3 opos;
varying vec3 onrm;
uniform float hurt = 0.0;

float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float vnoise(vec3 x) {
	vec3 i = floor(x), f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
	opos = VERTEX;
	onrm = NORMAL;
}

float band(float m, float c) { return 1.0 - smoothstep(0.08, 0.13, abs(m - c)); }

// Detail smaller than a pixel only sparkles, so it fades out.
float keep(vec3 p, float f) { return 1.0 - smoothstep(0.35, 1.0, length(fwidth(p)) * f); }

float height(vec3 p, float cloth, float skin, float fur) {
	float h = 0.0;
	if (cloth > 0.01) h += cloth * (sin(p.x * 2600.0 + p.z * 900.0) * sin(p.y * 2600.0) * 0.10 * keep(p, 900.0) + mix(0.5, vnoise(p * 900.0), keep(p, 900.0)) * 0.25);
	if (skin > 0.01) h += skin * (mix(0.5, vnoise(p * 420.0), keep(p, 420.0)) * 0.7 + vnoise(p * 130.0) * 0.6);
	// Fur: noise stretched along the lie of the coat.
	if (fur > 0.01) h += fur * (mix(0.5, vnoise(vec3(p.x * 900.0, p.y * 150.0, p.z * 900.0)), keep(p, 900.0)) * 0.7 + mix(0.5, vnoise(vec3(p.x * 330.0, p.y * 80.0, p.z * 330.0)), keep(p, 330.0)) * 0.9);
	return h;
}

void fragment() {
	float m = UV.y;
	float cloth = band(m, 0.0), skin = band(m, 0.25), fur = band(m, 0.5), metal = smoothstep(0.88, 0.95, m);
	vec3 base = pow(max(COLOR.rgb, vec3(0.0)), vec3(2.2));
	float fade = clamp(1.6 - length(VERTEX) * 0.45, 0.0, 1.0);
	float h = height(opos, cloth, skin, fur);
	// Bump: the slope of the height across the surface.
	if (fade > 0.01) {
		const float e = 0.0004;
		vec3 g = vec3(height(opos + vec3(e, 0, 0), cloth, skin, fur), height(opos + vec3(0, e, 0), cloth, skin, fur), height(opos + vec3(0, 0, e), cloth, skin, fur)) - h;
		g = mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX) * g / e;
		NORMAL = normalize(NORMAL - (g - NORMAL * dot(g, NORMAL)) * (0.0011 - 0.0006 * skin) * fade);
	}
	base *= mix(1.0, 0.72 + 0.5 * h * 0.5, fur * 0.85);
	base *= mix(1.0, 0.94 + 0.09 * h, skin * 0.8);
	base *= 0.93 + 0.12 * vnoise(opos * 34.0);
	ALBEDO = base * mix(1.0, COLOR.a, 0.55);
	AO = COLOR.a;
	AO_LIGHT_AFFECT = 0.55;
	ROUGHNESS = clamp(UV.x, 0.08, 1.0);
	METALLIC = metal;
	SPECULAR = mix(0.5, 0.25, cloth + fur);
	RIM = 0.35 * fur + 0.16 * cloth;
	RIM_TINT = 0.7;
}
