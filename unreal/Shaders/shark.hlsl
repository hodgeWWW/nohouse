//! blend opaque
//! shading lit
//! usage instances
//! use noise
//! in p n uv
//! out Rough1 Spec1 Glow3
// A great white. uv.x runs from the snout to the tail, uv.y is above a half on the fins.
//! main
float x = uv.x;
float fin = step(0.5, uv.y);
float grain = nh_fbm(p * 6.0, 4);
// Slate above and white below, along a torn line that everyone who has seen one remembers.
float edge = lerp(0.005, -0.075, smoothstep(0.10, 0.30, x)) - 0.05 * sin(x * 9.0) * smoothstep(0.2, 0.4, x);
float up = p.y - edge + (nh_fbm(float3(p.z * 5.0, p.y * 9.0, 2.0), 4) - 0.47) * lerp(0.08, 0.22, smoothstep(0.1, 0.3, x));
float dark = smoothstep(-0.030, 0.030, up);
dark = lerp(dark, 1.0, fin * smoothstep(-0.9, -0.2, n.y * 0.6 + (nh_noise(p * 5.0) - 0.5) * 0.3));
float3 back = lerp(float3(0.022, 0.029, 0.034), float3(0.062, 0.074, 0.080), smoothstep(0.75, -0.1, n.y));
float3 col = lerp(float3(0.42, 0.43, 0.41), back, dark) * (0.80 + 0.40 * grain);
// Old scars along the flanks.
float scar = nh_noise(float3(p.z * 1.3 + p.y * 7.0, p.y * 26.0 - p.z * 3.0, sign(p.x) * 3.0));
col = lerp(col, float3(0.34, 0.35, 0.34), smoothstep(0.86, 0.93, scar) * (1.0 - fin) * 0.55);
// Five gills on either side.
float g = (x - 0.205) / 0.0125;
float slit = (1.0 - smoothstep(0.10, 0.24, abs(frac(g + 0.5) - 0.5 + (p.y + 0.02) * 0.35))) * step(-0.5, g) * step(g, 4.5) * smoothstep(0.24, 0.17, abs(p.y + 0.03)) * smoothstep(0.30, 0.55, abs(n.x)) * (1.0 - fin);
col *= 1.0 - 0.88 * slit;
// The mouth: a bow under the snout with a pale row of teeth.
float bow = p.y + 0.062 + 14.0 * (x - 0.052) * (x - 0.052);
float jaw = step(0.050, x) * (1.0 - smoothstep(0.146, 0.154, x)) * (1.0 - fin);
float lip = (1.0 - smoothstep(0.012, 0.024, abs(bow))) * jaw;
float teeth = smoothstep(0.034, 0.028, bow + abs(frac(p.z * 26.0) - 0.5) * 0.046) * smoothstep(0.004, 0.009, bow) * jaw * step(x, 0.140);
col = lerp(col, float3(0.055, 0.010, 0.010), lip);
col = lerp(col, float3(0.62, 0.60, 0.52), teeth);
// A black eye.
float eye = smoothstep(0.052, 0.040, length(float3(abs(p.x) - 0.240, p.y - 0.085, p.z - 2.321)));
col = lerp(col, float3(0.003, 0.003, 0.004), eye);
Rough = lerp(0.48, 0.06, eye);
Spec = 0.5;
Glow = col * float3(0.12, 0.60, 0.72) * 0.05;
return col;
//! vertex ix uv t d2
// Slow, strong beats that start behind the gills.
float k = max(0.0, uv.x - 0.12);
return ix * sin(t * 2.6 + d.x * 6.2832 - uv.x * 3.6) * (1.5 + 62.0 * k * k);
