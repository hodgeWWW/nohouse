#ifndef NH_NOISE
#define NH_NOISE
float nh_hash(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17.0; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float3 nh_hash3(float3 p) {
	p = frac(p * float3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return frac((p.xxy + p.yxx) * p.zyx);
}
float nh_noise(float3 x) {
	float3 i = floor(x);
	float3 f = frac(x);
	f = f * f * (3.0 - 2.0 * f);
	return lerp(lerp(lerp(nh_hash(i), nh_hash(i + float3(1, 0, 0)), f.x), lerp(nh_hash(i + float3(0, 1, 0)), nh_hash(i + float3(1, 1, 0)), f.x), f.y),
		lerp(lerp(nh_hash(i + float3(0, 0, 1)), nh_hash(i + float3(1, 0, 1)), f.x), lerp(nh_hash(i + float3(0, 1, 1)), nh_hash(i + float3(1, 1, 1)), f.x), f.y), f.z);
}
float nh_fbm(float3 p, int n) {
	float s = 0.0;
	float a = 0.5;
	for (int i = 0; i < n; i++) { s += a * nh_noise(p); p = p * 2.03 + 7.1; a *= 0.5; }
	return s;
}
// How fast something changes from pixel to pixel.
float nh_wide(float3 p) { return length(abs(DDX(p)) + abs(DDY(p))); }
#endif
