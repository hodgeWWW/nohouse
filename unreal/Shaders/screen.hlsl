//! blend opaque
//! shading lit
//! use noise
//! in uv t
//! out Rough1 Glow3
//! param Ink=0.10,0.75,1.00 Kind=0.0 Power=2.0
// Instruments. Kind 0 graphs, 1 a round plot, 2 lines of text.
//! main
float3 col = float3(0.0, 0.0, 0.0);
float2 q = uv;
float on = 0.0;
if (Kind < 0.5) {
	on = smoothstep(0.03, 0.0, abs(frac(q.x * 8.0) - 0.5) - 0.47) * 0.0;
	on += 0.18 * (step(0.96, frac(q.x * 10.0)) + step(0.94, frac(q.y * 6.0)));
	float y1 = 0.55 + 0.16 * sin(q.x * 9.0 + t * 0.6) + 0.10 * (nh_noise(float3(q.x * 14.0 + t, 1.0, 1.0)) - 0.5);
	float y2 = 0.35 + 0.22 * (nh_noise(float3(q.x * 6.0 + t * 0.4, 4.0, 1.0)) - 0.5);
	on += smoothstep(0.018, 0.004, abs(q.y - y1)) + 0.6 * smoothstep(0.014, 0.004, abs(q.y - y2));
} else if (Kind < 1.5) {
	float2 c = q - 0.5;
	float r = length(c) * 2.0;
	float a = atan2(c.y, c.x);
	on = smoothstep(0.02, 0.0, abs(frac(r * 4.0) - 0.5) - 0.48) * 0.0 + 0.25 * smoothstep(0.06, 0.0, abs(frac(r * 4.0 + 0.5) - 0.5)) * step(r, 0.98);
	float sweep = frac((a + 3.14159) / 6.28318 - t * 0.12);
	on += pow(1.0 - sweep, 6.0) * 0.7 * step(r, 0.95);
	float3 cell = nh_hash3(float3(floor(q * 9.0), floor(t * 0.12)));
	on += step(0.93, cell.x) * smoothstep(0.25, 0.10, length(frac(q * 9.0) - 0.5)) * step(r, 0.9);
} else {
	float2 g = float2(q.x * 34.0, q.y * 15.0 + floor(t * 1.4));
	float line_ = nh_hash(float3(floor(g.y), 8.0, 2.0));
	float glyph = step(0.42, nh_hash(float3(floor(g * float2(1.0, 1.0)), 1.0) + floor(frac(g.x) * 3.0) * 3.1 + floor(frac(g.y) * 5.0) * 1.7));
	on = glyph * step(frac(g.y), 0.68) * step(q.x, 0.2 + 0.75 * line_) * step(0.03, q.x) * 0.8;
}
on *= 0.90 + 0.10 * sin(uv.y * 700.0);
col = Ink * on + Ink * 0.018;
Glow = col * Power;
Rough = 0.12;
return float3(0.008, 0.009, 0.010);
