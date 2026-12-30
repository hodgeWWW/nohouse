//! blend opaque
//! shading lit
//! in p ax ay az
//! out Normal3 Rough1 Spec1 Glow3
//! param Pupil=0.0 Iris=0.8,0.6,0.1
// An eyeball that looks along +Z. Pupil: 0 round, 1 slit, 2 wide slot.
//! main
float3 s = normalize(p);
Normal = normalize(s.x * ax + s.y * ay + s.z * az);
float r = acos(clamp(s.z, -1.0, 1.0));
float ang = atan2(s.y, s.x);
float R = Pupil < 0.5 ? 0.62 : 0.80;
float ir = 1.0 - smoothstep(R - 0.05, R, r);
float streak = 0.72 + 0.28 * sin(ang * 34.0 + sin(ang * 13.0) * 2.0) * smoothstep(0.1, 0.5, r);
float vein = smoothstep(0.75, 1.3, r) * (0.5 + 0.5 * sin(ang * 21.0 + sin(r * 30.0 + ang * 5.0) * 1.5));
float3 white = lerp(float3(0.80, 0.76, 0.66), float3(0.72, 0.42, 0.34), vein * 0.35);
float3 col = lerp(white, Iris * streak * lerp(1.7, 0.30, smoothstep(0.1, R, r)), ir);
float2 q = s.xy;
float d = Pupil < 0.5 ? length(q) - 0.27 : (Pupil < 1.5 ? length(float2(q.x * 3.4, q.y * 0.92)) - 0.46 : length(float2(q.x * 0.85, q.y * 2.0)) - 0.36);
col = lerp(float3(0.004, 0.004, 0.004), col, smoothstep(-0.02, 0.03, d));
col *= 1.0 - 0.55 * smoothstep(R - 0.10, R, r) * (1.0 - smoothstep(R, R + 0.07, r));
Rough = 0.05;
Spec = 0.8;
Glow = Iris * ir * 0.03;
return pow(col, float3(1.6, 1.6, 1.6)) * 0.9;
