//! blend opaque
//! shading lit
//! usage nanite
//! use noise
//! in p n v
//! out Normal3 Rough1 Spec1 AO1
//! param Snowline=34.0
// Rock where it is steep, snow where it can lie, scree and frozen grass by the water.
float nh_crag(float3 p) {
	float a = 1.0 - abs(nh_noise(p * 0.11) * 2.0 - 1.0);
	float b = 1.0 - abs(nh_noise(p * float3(0.42, 0.65, 0.42) + 5.0) * 2.0 - 1.0);
	return a * 2.4 + b * 0.75 + nh_fbm(p * 1.7, 4) * 0.55;
}
//! main
float w = nh_wide(p);
float e = 0.05 + w;
float h = nh_crag(p);
float3 g = (float3(nh_crag(p + float3(e, 0, 0)), nh_crag(p + float3(0, e, 0)), nh_crag(p + float3(0, 0, e))) - h) / e;
float3 rough = normalize(n - (g - n * dot(g, n)) * 0.42);
float patchy = nh_fbm(p * 0.05, 4);
float lie = rough.y * 0.65 + n.y * 0.35 + (patchy - 0.5) * 0.35;
float cold = smoothstep(Snowline * 0.10, Snowline, p.y + (patchy - 0.5) * 26.0);
float snow = smoothstep(0.60, 0.72, lie + cold * 0.22 - (1.0 - cold) * 0.42);
float strata = nh_noise(float3(p.x * 0.05, p.y * 0.9 + nh_noise(p * 0.1) * 4.0, p.z * 0.05));
float3 rock = lerp(float3(0.085, 0.080, 0.078), float3(0.205, 0.180, 0.155), strata) * (0.55 + 0.65 * nh_fbm(p * 0.9, 4));
float3 grass = lerp(float3(0.075, 0.070, 0.028), float3(0.120, 0.088, 0.040), nh_fbm(p * 2.0, 3)) * (0.6 + 0.6 * nh_noise(p * 9.0));
float low = (1.0 - smoothstep(2.0, 18.0, p.y + (patchy - 0.5) * 16.0)) * smoothstep(0.62, 0.80, n.y);
float3 col = lerp(rock, grass, low);
float3 white = float3(0.80, 0.84, 0.90) * (0.93 + 0.07 * nh_noise(p * 3.0));
col = lerp(col, white, snow);
float3 nn = normalize(lerp(rough, normalize(n * 1.6 + rough), snow * 0.75));
// From the scene's axes to the world's.
Normal = float3(nn.x, nn.z, nn.y);
Rough = lerp(0.88, 0.62, snow);
Spec = lerp(0.30, 0.45, snow);
AO = saturate(0.45 + 0.30 * h * (1.0 - snow) + snow);
return col;
