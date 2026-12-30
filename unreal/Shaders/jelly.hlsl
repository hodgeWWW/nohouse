//! blend translucent
//! shading unlit
//! usage instances
//! twosided
//! use noise
//! in p n uv v t d1 ax ay az
//! out Alpha1
//! param Color=0.35,0.62,1.00
//! main
float3 nw = normalize(n.x * ax + n.y * ay + n.z * az);
float rim = pow(1.0 - abs(dot(nw, v)), 1.6);
float ribs = 0.5 + 0.5 * cos(atan2(p.z, p.x) * 16.0);
float bell = 1.0 - step(0.5, uv.y);
float pulse = 0.6 + 0.4 * sin(t * 1.3 + d * 6.2832 - p.y * 5.0);
Alpha = saturate(bell * (0.10 + 0.65 * rim + 0.10 * ribs) + (1.0 - bell) * 0.30 * (1.0 - uv.x));
return Color * (0.25 + 1.3 * rim + 0.5 * ribs * bell) * pulse * 0.8;
//! vertex p t d1 nw
float beat = sin(t * 1.3 + d * 6.2832);
float down = max(0.0, -p.y);
return nw * float3(1.0, 1.0, 0.3) * beat * 2.2 * exp(-down * 9.0) + float3(sin(t * 0.9 + p.y * 7.0 + d * 9.0), cos(t * 0.7 + p.y * 6.0), 0.0) * down * 14.0;
