"""Ground made of numbers: noise that looks worn by water, and grids to put it on."""
import numpy as np


def _hash(i, j, seed):
    h = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 1442695041) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffffff) / 0xffffff


def noise(x, z, seed=0):
    """Smooth noise in 0..1 and its two slopes."""
    i, j = np.floor(x), np.floor(z)
    f, g = x - i, z - j
    u, v = f * f * f * (f * (f * 6 - 15) + 10), g * g * g * (g * (g * 6 - 15) + 10)
    du, dv = 30 * f * f * (f * (f - 2) + 1), 30 * g * g * (g * (g - 2) + 1)
    a, b, c, d = (_hash(i + p, j + q, seed) for p, q in ((0, 0), (1, 0), (0, 1), (1, 1)))
    k1, k2, k3 = b - a, c - a, a - b - c + d
    return a + k1 * u + k2 * v + k3 * u * v, du * (k1 + k3 * v), dv * (k2 + k3 * u)


def worn(x, z, octaves=9, seed=0):
    """Each finer layer counts for less where it is already steep, as if rain had smoothed the slopes."""
    s, a, dx, dz = 0, 1.0, 0, 0
    for o in range(octaves):
        n, ex, ez = noise(x, z, seed + o)
        dx, dz = dx + ex, dz + ez
        s = s + a * n / (1 + dx * dx + dz * dz)
        a *= .5
        x, z = (.8 * x - .6 * z) * 2.02 + 3.1, (.6 * x + .8 * z) * 2.02 + 1.7
    return s


def ridged(x, z, octaves=7, seed=0):
    s, a, w = 0, .5, 1.0
    for o in range(octaves):
        n = 1 - np.abs(noise(x, z, seed + o)[0] * 2 - 1)
        n = n * n * w
        w = np.clip(n * 1.8, 0, 1)
        s = s + a * n
        a *= .5
        x, z = (.8 * x - .6 * z) * 2.07 + 9.2, (.6 * x + .8 * z) * 2.07 + 5.5
    return s


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ring(near, far, turns, steps, centre=(0, 0), power=2.0):
    """A round grid, finer in the middle: x, z and the faces, seen from above."""
    r = near + (far - near) * np.linspace(0, 1, steps) ** power
    a = np.linspace(0, 2 * np.pi, turns, endpoint=False)
    x, z = centre[0] + np.outer(r, np.sin(a)), centre[1] + np.outer(r, np.cos(a))
    i, j = np.meshgrid(np.arange(steps - 1), np.arange(turns), indexing='ij')
    k = (j + 1) % turns
    f = np.stack([i * turns + j, (i + 1) * turns + j, (i + 1) * turns + k, i * turns + k], -1).reshape(-1, 4)
    return x.ravel(), z.ravel(), f
