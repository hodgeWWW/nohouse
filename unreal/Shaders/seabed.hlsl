//! blend opaque
//! shading lit
//! usage nanite instances
//! use noise
//! in p n t
//! out Rough1 Spec1 AO1 Glow3
//! param Tint=0.20,0.185,0.140 Growth=0.5
// Sand and rock under water, with the net of light the waves throw on it.
float nh_net(float2 q, float t) {
	float a = 1.0 - abs(nh_noise(float3(q, t * 0.45)) * 2.0 - 1.0);
	float b = 1.0 - abs(nh_noise(float3(q * 1.37 + 5.2, t * 0.38 + 3.0)) * 2.0 - 1.0);
	return pow(min(a, b), 5.0);
}
//! main
float ripple = 0.5 + 0.5 * sin(p.z * 21.0 + nh_noise(p * 1.4) * 9.0 + p.x * 3.0);
float3 col = Tint * (0.62 + 0.5 * nh_fbm(p * 2.4, 4)) * (0.88 + 0.16 * ripple * smoothstep(0.7, 0.95, n.y));
// Weed, sponge and coral on the hard parts.
float life = smoothstep(0.52, 0.68, nh_fbm(p * 1.1 + 4.0, 4)) * Growth;
float kind = nh_noise(p * 0.9 + 21.0);
float3 weed = kind < 0.40 ? float3(0.022, 0.075, 0.040) : (kind < 0.55 ? float3(0.230, 0.040, 0.055) : (kind < 0.70 ? float3(0.260, 0.110, 0.018) : float3(0.100, 0.055, 0.130)));
col = lerp(col, weed * (0.5 + nh_noise(p * 30.0)), life);
float net = nh_net(p.xz * 0.85, t) * saturate(n.y);
Glow = col * float3(0.35, 1.0, 0.95) * net * 1.5;
Rough = 0.9;
Spec = 0.2;
AO = 0.5 + 0.5 * saturate(n.y * 0.5 + 0.7);
return col;
