//! blend opaque
//! shading lit
//! use noise
//! in p uv t
//! out Rough1 Glow3 Spec1
//! param Power=1.0
// A cellar window: a wet street at night, out of focus, and rain on the glass.
float3 nh_bokeh(float2 q, float t) {
	float3 col = lerp(float3(0.020, 0.030, 0.055), float3(0.006, 0.010, 0.022), saturate(q.y * 1.4 + 0.2));
	for (int i = 0; i < 26; i++) {
		float3 r = nh_hash3(float3(float(i) * 7.3 + 1.7, 4.1, 9.2));
		float2 at = float2(r.x * 2.4 - 1.2, r.y * 0.46 - 0.05);
		float size = 0.016 + 0.036 * frac(r.z * 7.7);
		float3 tint = r.z < 0.45 ? float3(1.0, 0.50, 0.16) : (r.z < 0.65 ? float3(0.95, 0.12, 0.08) : (r.z < 0.85 ? float3(0.75, 0.85, 1.0) : float3(0.10, 0.75, 0.55)));
		float flick = i == 5 ? 0.6 + 0.4 * step(0.2, nh_hash(float3(floor(t * 9.0), 1.0, 2.0))) : 1.0;
		col += tint * (smoothstep(size, size * 0.80, length(q - at)) * (0.16 + 0.34 * smoothstep(size * 0.3, size, length(q - at))) * flick);
		// On the wet ground below.
		float2 low = q - float2(at.x, -0.30 - at.y * 0.35);
		col += tint * 0.18 * flick * exp(-abs(low.x) / (size * 0.7)) * exp(-abs(low.y) * 7.0);
	}
	// A car goes by now and then.
	float car = frac(t * 0.045) * 9.0 - 2.0;
	for (int k = 0; k < 2; k++) col += float3(1.0, 0.92, 0.75) * 0.7 * smoothstep(0.045, 0.034, length(q - float2(car + float(k) * 0.16, -0.14)));
	return col;
}
//! main
float2 q = float2(p.z + 0.5, p.y - 2.05);
// Running drops bend what is behind them.
float2 bend = float2(0.0, 0.0);
float wet = 0.0;
for (int j = 0; j < 2; j++) {
	float k = 9.0 + 7.0 * float(j);
	float2 g = q * float2(k, k * 0.35);
	float id = nh_hash(float3(floor(g.x), 3.0, float(j)));
	g.y += t * (0.25 + 0.5 * id) + id * 9.0;
	float id2 = nh_hash(float3(floor(g.x), floor(g.y), 7.0 + float(j)));
	float2 f = frac(g) - 0.5;
	f.x += (id2 - 0.5) * 0.5 + 0.08 * sin(q.y * 40.0 + id * 9.0);
	float drop = step(0.45, id2) * smoothstep(0.17, 0.05, length(f * float2(1.0, 0.45)));
	float trail = step(0.45, id2) * smoothstep(0.09, 0.0, abs(f.x)) * smoothstep(0.0, 0.5, f.y) * 0.5;
	bend += f * drop * 0.9 + float2(f.x * trail, 0.0);
	wet = max(wet, drop + trail);
}
float2 gs = q * 110.0;
float3 dr = nh_hash3(float3(floor(gs), 5.0));
float2 df = frac(gs) - 0.5 - (dr.xy - 0.5) * 0.6;
float dot_ = step(0.55, dr.z) * smoothstep(0.30, 0.12, length(df));
bend += df * dot_ * 0.25;
Glow = nh_bokeh(q - bend * 0.5, t) * Power * (1.0 + wet * 0.5);
Rough = 0.08;
Spec = 0.5;
return float3(0.01, 0.012, 0.015);
