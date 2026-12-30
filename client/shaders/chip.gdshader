shader_type spatial;
// One mesh for every chip; the instance colour carries the denomination.
varying vec3 o;
varying vec3 n;
void vertex() { o = VERTEX; n = NORMAL; }
void fragment() {
	float a = atan(o.z, o.x);
	float r = length(o.xz) / 0.0215;
	float spots = smoothstep(0.52, 0.60, abs(fract(a / 6.28318 * 6.0) - 0.5) * 2.0);
	vec3 cream = vec3(0.46, 0.42, 0.33);
	vec3 col = COLOR.rgb;
	float edge = smoothstep(0.70, 0.74, r);
	vec3 c = mix(col, cream, (1.0 - spots) * edge);
	c = mix(c, cream, smoothstep(0.60, 0.63, r) * (1.0 - smoothstep(0.67, 0.70, r)));
	c = mix(c, col * 0.55, 1.0 - smoothstep(0.40, 0.43, r));
	ALBEDO = c;
	ROUGHNESS = 0.42;
	SPECULAR = 0.5;
}
