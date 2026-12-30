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
	return pow(min(a, b), 7.0);
}
//! main
float ripple = 0.5 + 0.5 * sin(p.z * 21.0 + nh_noise(p * 1.4) * 9.0 + p.x * 3.0);
float3 col = Tint * (0.62 + 0.5 * nh_fbm(p * 2.4, 4)) * (0.88 + 0.16 * ripple * smoothstep(0.7, 0.95, n.y));
// Weed, sponge and coral on the hard parts.
float life = smoothstep(0.52, 0.68, nh_fbm(p * 1.1 + 4.0, 4)) * Growth;
float kind = nh_noise(p * 0.9 + 21.0);
float3 weed = kind < 0.40 ? float3(0.022, 0.075, 0.040) : (kind < 0.55 ? float3(0.230, 0.040, 0.055) : (kind < 0.70 ? float3(0.260, 0.110, 0.018) : float3(0.100, 0.055, 0.130)));
col = lerp(col, weed * (0.5 + nh_noise(p * 30.0)), life);
// The net belongs to the sand close by. Further out the water takes first the net, then the colours,
// and leaves nothing but its own blue.
float away = length(p.xz - float2(0.0, -4.0));
float near = 1.0 - smoothstep(5.0, 17.0, away);
float net = nh_net(p.xz * 0.52 + nh_noise(p * 0.7) * 0.35, t) * smoothstep(0.35, 0.95, n.y) * (0.35 + 0.65 * nh_noise(float3(p.xz * 0.22, t * 0.05)));
float water = 1.0 - exp(-max(0.0, away - 6.0) * 0.055);
Glow = col * float3(0.45, 1.0, 0.92) * net * near * 1.1;
Glow += lerp(float3(0.0010, 0.0085, 0.0115), float3(0.0032, 0.0270, 0.0345), saturate(p.y * 0.06 + 0.25)) * water * (0.75 + 0.35 * n.y);
col = lerp(col, dot(col, float3(0.3, 0.5, 0.2)) * float3(0.35, 0.95, 1.0), saturate(away * 0.05)) * (1.0 - 0.92 * water);
Rough = 0.9;
Spec = 0.2;
AO = 0.5 + 0.5 * saturate(n.y * 0.5 + 0.7);
return col;
