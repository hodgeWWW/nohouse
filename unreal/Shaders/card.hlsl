//! blend masked
//! shading lit
//! in p uv ax ay az
//! tex Face
//! out Normal3 Rough1 Spec1 Glow3 Alpha1
//! param Tint=0.52,0.505,0.48 Shine=0.0
// The card lies face down and its owner lifts the edge nearest to them (+Z on the mesh). BEND tells how far:
// the last REACH metres roll up round a cylinder, a little more at the corner than along the edge.
#ifndef NH_CARD
#define NH_CARD
float nh_past(float3 p, float reach) {
	float2 lift = float2(0.08716, 0.99619);
	return dot(p.xz, lift) - (0.0375 * lift.x + 0.0525 * lift.y - reach);
}
#endif
//! main
float a = max(0.0, nh_past(p, Reach)) / Reach * Bend * 2.234;
float side = p.y > 0.0 ? 1.0 : -1.0;
Normal = normalize((ax * 0.08716 + az * 0.99619) * sin(a) + ay * cos(a)) * side;
// Matt: a shine from the lamp overhead would wash the pips out.
Rough = 0.85;
Spec = 0.12;
Alpha = Face.a;
Glow = Face.rgb * Shine;
return Face.rgb * Tint;
//! vertex p ix iy iz
float s = nh_past(p, Reach);
float turn = max(Bend, 0.0001) * 2.234;
float r = Reach / turn, a = s / r, h = -p.y;
float2 move = s > 0.0 ? float2((r - h) * sin(a) - s, r - (r - h) * cos(a) - h) : float2(0.0, 0.0);
return ((ix * 0.08716 + iz * 0.99619) * move.x - iy * move.y) * 100.0;
//! param Bend=0.0 Reach=0.062
