//! blend opaque
//! shading lit
//! use noise
//! in p t
//! out Rough1 Glow3
//! param Hot=1.0,0.26,0.04 Power=8.0
// Embers: some parts brighter than others, and never still.
//! main
float n = nh_noise(p * 70.0 + float3(0.0, 0.0, t * 0.35)) * nh_noise(p * 22.0 + float3(t * 0.21, 0.0, 0.0)) * 2.2;
float hot = smoothstep(0.30, 0.95, n);
Glow = lerp(Hot * 0.05, lerp(Hot, float3(1.0, 0.62, 0.22), hot), hot) * Power;
Rough = 1.0;
return lerp(float3(0.10, 0.09, 0.085), float3(0.02, 0.015, 0.01), hot);
