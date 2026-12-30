//! blend translucent
//! shading lit
//! use noise
//! in p v
//! out Alpha1 Rough1 Spec1
//! param Color=0.02,0.05,0.05 Thick=0.05
// A big, thick, clean window.
//! main
Alpha = saturate(Thick + 0.05 * smoothstep(0.55, 0.8, nh_fbm(p * 1.7, 4)));
Rough = 0.03;
Spec = 0.5;
return Color;
