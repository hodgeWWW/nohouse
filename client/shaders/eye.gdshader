shader_type spatial;
// Eyeball looking along +Z. pupil: 0 round, 1 vertical slit, 2 wide slot.
uniform vec3 iris : source_color = vec3(0.8, 0.6, 0.1);
uniform int pupil = 0;
uniform float dilate = 1.0;
varying vec3 p;

void vertex() { p = normalize(VERTEX); }

void fragment() {
	float r = acos(clamp(p.z, -1.0, 1.0));
	float ang = atan(p.y, p.x);
	float R = pupil == 0 ? 0.62 : 0.80;
	float ir = 1.0 - smoothstep(R - 0.05, R, r);
	float streak = 0.75 + 0.25 * sin(ang * 34.0 + sin(ang * 13.0) * 2.0) * smoothstep(0.1, 0.5, r);
	vec3 col = mix(vec3(0.80, 0.76, 0.66), iris * streak * mix(1.5, 0.35, smoothstep(0.1, R, r)), ir);
	vec2 q = p.xy;
	float d = pupil == 0 ? length(q) - 0.27 * dilate : pupil == 1 ? length(vec2(q.x * 3.4 / dilate, q.y * 0.92)) - 0.46 : length(vec2(q.x * 0.85, q.y * 2.0 / dilate)) - 0.36;
	col = mix(vec3(0.004), col, smoothstep(-0.02, 0.03, d));
	ALBEDO = pow(col, vec3(1.6)) * 0.9;
	ROUGHNESS = 0.06;
	SPECULAR = 0.7;
	CLEARCOAT = 1.0;
	CLEARCOAT_ROUGHNESS = 0.03;
	EMISSION = iris * ir * 0.02;
}
