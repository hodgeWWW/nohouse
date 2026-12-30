// Lets cloth settle on a body: position based dynamics on a triangle mesh.
// Built and called by cloth.py.
#include <algorithm>
#include <cmath>
#include <vector>
struct V { float x, y, z; };
static V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static float len(V a) { return std::sqrt(a.x * a.x + a.y * a.y + a.z * a.z); }

extern "C" void settle(int n, float* X, const float* W,            // places, and how freely each may move (0: pinned)
	int m, const int* E, const float* L, const float* K,           // pairs, how long each wants to be, how firmly (0..1)
	const float* vol, const int* dim, const float* lo, float res,  // distance to the body on a grid
	float most, float gravity, int steps, int rounds)
{
	V* x = (V*)X;
	std::vector<V> old(x, x + n), was(x, x + n);
	auto at = [&](V p, V* g) {
		float f[3] = {(p.x - lo[0]) / res, (p.y - lo[1]) / res, (p.z - lo[2]) / res};
		int i[3];
		for (int k = 0; k < 3; ++k) { i[k] = std::clamp((int)f[k], 0, dim[k] - 2); f[k] = std::clamp(f[k] - i[k], 0.f, 1.f); }
		const float* q = vol + ((long)i[0] * dim[1] + i[1]) * dim[2] + i[2];
		const long A = (long)dim[1] * dim[2], B = dim[2];
		float c[8] = {q[0], q[1], q[B], q[B + 1], q[A], q[A + 1], q[A + B], q[A + B + 1]};
		auto mix = [](float a, float b, float t) { return a + (b - a) * t; };
		float x0 = mix(mix(c[0], c[1], f[2]), mix(c[2], c[3], f[2]), f[1]), x1 = mix(mix(c[4], c[5], f[2]), mix(c[6], c[7], f[2]), f[1]);
		float y0 = mix(mix(c[0], c[1], f[2]), mix(c[4], c[5], f[2]), f[0]), y1 = mix(mix(c[2], c[3], f[2]), mix(c[6], c[7], f[2]), f[0]);
		float z0 = mix(mix(c[0], c[2], f[1]), mix(c[4], c[6], f[1]), f[0]), z1 = mix(mix(c[1], c[3], f[1]), mix(c[5], c[7], f[1]), f[0]);
		*g = {(x1 - x0) / res, (y1 - y0) / res, (z1 - z0) / res};
		return mix(x0, x1, f[0]);
	};
	const float dt = 1.f / 60;
	for (int s = 0; s < steps; ++s) {
		// Towards the end it comes to rest.
		const float keep = s < steps * 2 / 3 ? .97f : .90f;
		for (int i = 0; i < n; ++i) {
			V p = x[i];
			if (W[i] > 0) {
				x[i].x += (p.x - old[i].x) * keep;
				x[i].y += (p.y - old[i].y) * keep - gravity * dt * dt;
				x[i].z += (p.z - old[i].z) * keep;
			}
			old[i] = p;
		}
		for (int r = 0; r < rounds; ++r) {
			for (int k = 0; k < m; ++k) {
				const int a = E[2 * k], b = E[2 * k + 1];
				const float w = W[a] + W[b];
				if (w <= 0) continue;
				const V d = x[a] - x[b];
				const float l = len(d) + 1e-9f, c = (l - L[k]) / l / w * K[k];
				x[a].x -= d.x * c * W[a]; x[a].y -= d.y * c * W[a]; x[a].z -= d.z * c * W[a];
				x[b].x += d.x * c * W[b]; x[b].y += d.y * c * W[b]; x[b].z += d.z * c * W[b];
			}
			for (int i = 0; i < n; ++i) {
				if (W[i] <= 0) continue;
				V g;
				const float d = at(x[i], &g);
				const float push = d < 0 ? -d : d > most ? (most - d) * .5f : 0;
				if (push != 0) {
					const float l = len(g) + 1e-6f;
					x[i].x += g.x / l * push; x[i].y += g.y / l * push; x[i].z += g.z / l * push;
					// Cloth does not slide freely.
					if (d < 0) { old[i].x += (x[i].x - old[i].x) * .3f; old[i].y += (x[i].y - old[i].y) * .3f; old[i].z += (x[i].z - old[i].z) * .3f; }
				}
			}
		}
	}
}
