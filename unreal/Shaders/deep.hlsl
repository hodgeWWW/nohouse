//! blend opaque
//! shading unlit
//! twosided
//! use noise
//! in p t
//! param Power=1.0 High=0.040,0.300,0.360 Low=0.0008,0.0060,0.0140
// The sea far away: light from above, darkness below, and slow beams.
//! main
float3 d = normalize(p);
float up = saturate(d.y * 0.5 + 0.5);
float3 col = lerp(Low, High, pow(up, 3.6));
float a = atan2(d.x, -d.z);
float beam = nh_fbm(float3(a * 7.0 + d.y * 1.6, t * 0.035, 2.0), 4);
col += High * smoothstep(0.52, 0.80, beam) * smoothstep(-0.25, 0.65, d.y) * 0.55;
return col * Power;
