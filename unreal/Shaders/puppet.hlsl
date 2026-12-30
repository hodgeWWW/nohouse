//! blend opaque
//! shading lit
//! usage nanite
//! use noise
//! in p n c uv ax ay az v
//! out Normal3 Rough1 Metal1 Spec1 AO1
// Characters. Vertex colour is sRGB albedo with baked shade in alpha. uv.x is
// roughness, uv.y the stuff: cloth 0, skin .25, fur .5, hard .75, metal 1.
float nh_band(float m, float k) { return 1.0 - smoothstep(0.08, 0.13, abs(m - k)); }
// Detail smaller than a pixel only sparkles, so it fades out.
float nh_keep(float w, float f) { return 1.0 - smoothstep(0.35, 1.0, w * f); }
float nh_skinny(float3 p, float w, float cloth, float skin, float fur) {
	float h = 0.0;
	if (cloth > 0.01) {
		float thread = sin(p.x * 2600.0 + p.z * 900.0) * sin(p.y * 2600.0);
		h += cloth * (thread * 0.16 * nh_keep(w, 900.0) + lerp(0.5, nh_noise(p * 900.0), nh_keep(w, 900.0)) * 0.25 + nh_noise(p * 60.0) * 0.8);
	}
	if (skin > 0.01) h += skin * (lerp(0.5, nh_noise(p * 420.0), nh_keep(w, 420.0)) * 0.8 + nh_noise(p * 130.0) * 0.6);
	// Fur: noise stretched along the lie of the coat.
	if (fur > 0.01) h += fur * (lerp(0.5, nh_noise(p * float3(900.0, 150.0, 900.0)), nh_keep(w, 900.0)) * 0.7 + lerp(0.5, nh_noise(p * float3(330.0, 80.0, 330.0)), nh_keep(w, 330.0)) * 0.9);
	return h;
}
//! main
float m = uv.y;
float cloth = nh_band(m, 0.0);
float skin = nh_band(m, 0.25);
float fur = nh_band(m, 0.5);
float metal = smoothstep(0.88, 0.95, m);
float w = nh_wide(p);
float h = nh_skinny(p, w, cloth, skin, fur);
float e = 0.0004;
float3 g = (float3(nh_skinny(p + float3(e, 0, 0), w, cloth, skin, fur), nh_skinny(p + float3(0, e, 0), w, cloth, skin, fur), nh_skinny(p + float3(0, 0, e), w, cloth, skin, fur)) - h) / e;
float3 nw = normalize(n.x * ax + n.y * ay + n.z * az);
g = g.x * ax + g.y * ay + g.z * az;
Normal = normalize(nw - (g - nw * dot(g, nw)) * (0.0011 - 0.0005 * skin) * (1.0 - smoothstep(0.0008, 0.004, w)));
float3 col = pow(max(c.rgb, float3(0.0, 0.0, 0.0)), float3(2.2, 2.2, 2.2));
col *= lerp(1.0, 0.72 + 0.25 * h, fur * 0.85);
col *= lerp(1.0, 0.92 + 0.10 * h, skin * 0.8);
col *= 0.93 + 0.12 * nh_noise(p * 34.0);
col *= lerp(1.0, c.a, 0.55);
// Loose fibres catch the light along the edge.
float edge = pow(1.0 - saturate(dot(nw, v)), 3.0);
col = lerp(col, col * 1.6 + 0.02, edge * (0.8 * fur + 0.6 * cloth));
AO = c.a;
Rough = clamp(uv.x * lerp(1.0, 0.86 + 0.25 * nh_noise(p * 160.0), skin), 0.08, 1.0);
Metal = metal;
Spec = lerp(0.5, 0.25, saturate(cloth + fur));
return col;
