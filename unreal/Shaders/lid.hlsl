//! blend opaque
//! shading lit
//! twosided
//! use noise
//! in p
//! out Rough1 Spec1
//! param Color=0.1,0.1,0.1
//! main
Rough = 0.55;
Spec = 0.35;
return Color * (0.75 + 0.45 * nh_noise(p * 14.0)) * (0.7 + 0.3 * smoothstep(0.0, 0.3, p.y));
