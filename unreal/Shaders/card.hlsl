//! blend masked
//! shading lit
//! in uv
//! tex Face
//! out Rough1 Spec1 Glow3 Alpha1
//! param Tint=0.52,0.505,0.48 Shine=0.0
//! main
Rough = 0.42;
Spec = 0.4;
Alpha = Face.a;
Glow = Face.rgb * Shine;
return Face.rgb * Tint;
