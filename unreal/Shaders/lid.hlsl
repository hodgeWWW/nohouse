//! blend opaque
//! shading lit
//! twosided
//! use noise
//! in p ax ay az
//! out Normal3 Rough1 Spec1
//! param Color=0.1,0.1,0.1
// An eyelid: half a ball with its edge at y = 0. Soft folds follow the edge, which is a little darker and wet.
float lid_high(float3 p) {
	float f = p.y + 0.05 * nh_noise(p * 5.0);
	float folds = -exp(-pow((f - 0.30) / 0.030, 2.0)) - 0.7 * exp(-pow((f - 0.42) / 0.024, 2.0)) - 0.5 * exp(-pow((f - 0.19) / 0.020, 2.0));
	return folds * 0.018 + nh_noise(p * 38.0) * 0.006 + nh_noise(p * 90.0) * 0.003;
}
//! main
float h = lid_high(p);
float e = 0.006;
float3 g = (float3(lid_high(p + float3(e, 0, 0)), lid_high(p + float3(0, e, 0)), lid_high(p + float3(0, 0, e))) - h) / e;
float3 s = normalize(p);
g -= s * dot(g, s);
float3 n = normalize(s - g);
Normal = normalize(n.x * ax + n.y * ay + n.z * az);
float rim = 1.0 - smoothstep(0.02, 0.10, p.y);
Rough = lerp(0.55, 0.16, rim);
Spec = 0.4;
float3 col = Color * (0.72 + 0.42 * nh_noise(p * 14.0)) * (1.0 + h * 14.0);
return lerp(col, col * float3(0.50, 0.32, 0.30), rim);
