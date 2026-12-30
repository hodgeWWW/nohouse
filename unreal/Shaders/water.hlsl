//! blend opaque
//! shading lit
//! use noise
//! in p t v
//! out Normal3 Rough1 Spec1
//! param Deep=0.006,0.030,0.040 Shore=0.030,0.105,0.110 Wind=1.0
// A cold lake, almost still.
float nh_ripple(float2 q, float t) {
	float h = nh_noise(float3(q * 0.55 + float2(t * 0.10, t * 0.05), t * 0.10)) * 0.55;
	h += nh_noise(float3(q * float2(2.1, 1.5) - float2(t * 0.22, 0.0), t * 0.22)) * 0.20;
	h += nh_noise(float3(q * float2(6.3, 5.1) + float2(0.0, t * 0.5), t * 0.5)) * 0.055;
	h += nh_noise(float3(q * 19.0 - float2(t * 0.9, t * 0.4), t)) * 0.012;
	return h;
}
//! main
float w = nh_wide(p);
float e = 0.03 + w * 0.6;
float h = nh_ripple(p.xz, t);
float2 g = (float2(nh_ripple(p.xz + float2(e, 0.0), t), nh_ripple(p.xz + float2(0.0, e), t)) - h) / e;
float gust = smoothstep(0.35, 0.75, nh_fbm(float3(p.xz * 0.035 + t * 0.012, 3.0), 3));
float calm = (0.05 + 0.15 * gust) * Wind;
// Seen from low down and far away, waves hide each other and flatten out.
calm *= saturate(0.22 + 6.0 * abs(v.z)) ;
g *= calm;
// World axes: x, z of the scene, then up.
Normal = normalize(float3(-g.x, -g.y, 1.0));
float shore = 1.0 - smoothstep(6.0, 26.0, length(p.xz));
Rough = 0.035 + 0.05 * gust + 0.05 * smoothstep(20.0, 260.0, length(p.xz));
Spec = 0.28;
return lerp(Deep, Shore, shore * 0.7);
