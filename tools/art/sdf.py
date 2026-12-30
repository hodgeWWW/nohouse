"""Tiny signed-distance sculpting kit: shapes in, smooth coloured meshes out.

Y is up, characters face +Z, units are metres. Per-vertex output:
COLOR.rgb = sRGB albedo, COLOR.a = ambient occlusion,
UV.x = roughness, UV.y = material (0 cloth, .25 skin, .5 fur/feather, .75 hard, 1 metal).
"""
import numpy as np
from skimage.measure import marching_cubes
import fast_simplification
import trimesh

CLOTH, SKIN, FUR, HARD, METAL = 0.0, 0.25, 0.5, 0.75, 1.0
# What it is woven like, or what kind of skin; puppet.hlsl knows the numbers.
# Ten times the kind is added to the material.
TWEED, HERRING, STRIPE, KNIT, SILK, LEATHER, VELVET, GABARDINE, RIPSTOP, CHECK, RIB = (10.0 * k for k in range(1, 12))
SCALES, WARTY, NOSE, PAD = (10.0 * k + SKIN for k in range(1, 5))


def rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def rot(x=0, y=0, z=0):
    x, y, z = np.radians([x, y, z])
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return (Y @ X @ Z).astype(np.float32)


def local(p, c, r):
    q = p - np.asarray(c, np.float32)
    return q if r is None else q @ r  # inverse rotation of row vectors


def ell(c, s, r=None):
    s = np.asarray(s, np.float32)
    def f(p):
        q = local(p, c, r)
        a = np.linalg.norm(q / s, axis=1)
        b = np.linalg.norm(q / (s * s), axis=1)
        return a * (a - 1) / np.maximum(b, 1e-6)
    return f


def cap(a, b, ra, rb=None):
    """Capsule from a to b, tapering from ra to rb."""
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    rb = ra if rb is None else rb
    ab = b - a
    def f(p):
        t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
        return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)
    return f


def chain(pts, radii):
    fs = [cap(pts[i], pts[i + 1], radii[i], radii[i + 1]) for i in range(len(pts) - 1)]
    return lambda p: np.min([f(p) for f in fs], axis=0)


def box(c, s, round_=0.005, r=None):
    s = np.asarray(s, np.float32) - round_
    def f(p):
        q = np.abs(local(p, c, r)) - s
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - round_
    return f


def torus(c, R, t, r=None, sy=1.0):
    def f(p):
        q = local(p, c, r)
        d = np.hypot(q[:, 0], q[:, 2]) - R
        return np.hypot(d, q[:, 1] / sy) * min(1, sy) - t
    return f


def cyl(c, R, h, round_=0.004, r=None, R2=None):
    R2 = R if R2 is None else R2
    def f(p):
        q = local(p, c, r)
        rad = R + (R2 - R) * np.clip((q[:, 1] + h) / (2 * h), 0, 1)
        d = np.stack([np.hypot(q[:, 0], q[:, 2]) - rad + round_, np.abs(q[:, 1]) - h + round_], 1)
        return np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(1), 0) - round_
    return f


def squash(f, c, s):
    """Scale a shape about a point (approximate distance)."""
    s, c = np.asarray(s, np.float32), np.asarray(c, np.float32)
    return lambda p: f((p - c) / s + c) * float(s.min())


def mirror(f):
    return lambda p: f(np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1))


def both(f, g):
    return lambda p: np.maximum(f(p), g(p))


def minus(f, g):
    return lambda p: np.maximum(f(p), -g(p))


def shell(f, t):
    return lambda p: np.abs(f(p)) - t


class Sculpt:
    def __init__(self):
        self.ops = []
        self.hairs = []

    def add(self, f, col, k=0.0, rough=0.8, mat=CLOTH):
        self.ops.append(('add', f, rgb(col) if isinstance(col, str) else col, k, rough, mat))
        return self

    def cut(self, f, col=None, k=0.0):
        self.ops.append(('cut', f, None if col is None else rgb(col), k, 0.5, SKIN))
        return self

    def paint(self, mask, col, rough=None, mat=None):
        """mask(p) -> 0..1 blend weight."""
        self.ops.append(('paint', mask, rgb(col), 0, rough, mat))
        return self

    def mark(self):
        """What is there now is the body that layers lie on."""
        self.ops.append(('mark', None, None, 0, None, None))
        return self

    def layer(self, region, high, col, mat=CLOTH, rough=.85, edge=.0022, k=.0):
        """Cloth lying HIGH above the body wherever region(p) < 0, with a rounded edge."""
        self.ops.append(('layer', (region, high, edge), rgb(col) if isinstance(col, str) else col, k, rough, mat))
        return self

    def hair(self, pts, r0, r1, col, rough=.4, mat=HARD):
        """Something too thin to sculpt: a tube through PTS."""
        self.hairs.append((np.asarray(pts, np.float32), r0, r1, rgb(col), rough, mat))
        return self

    def bump(self, f):
        """f(p) -> outward displacement."""
        self.ops.append(('bump', f, None, 0, None, None))
        return self

    def __call__(self, p, colour=False):
        n = len(p)
        d = np.full(n, 9.0, np.float32)
        if colour:
            C = np.zeros((n, 3), np.float32)
            R = np.zeros(n, np.float32)
            M = np.zeros(n, np.float32)
        D0 = d
        for op, f, col, k, rough, mat in self.ops:
            if op == 'mark':
                D0 = d
                continue
            if op == 'paint':
                if colour:
                    w = np.clip(f(p), 0, 1)
                    C += (col - C) * w[:, None]
                    if rough is not None:
                        R += (rough - R) * w
                    if mat is not None:
                        M = np.where(w > 0.5, mat, M)
                continue
            if op == 'bump':
                d = d - f(p).astype(np.float32)
                continue
            if op == 'layer':
                region, high, edge = f
                a, b = D0 - (high(p) if callable(high) else high), region(p)
                h = np.clip(0.5 + 0.5 * (a - b) / edge, 0, 1)
                e = (b + (a - b) * h + edge * h * (1 - h)).astype(np.float32)
            else:
                e = f(p).astype(np.float32)
            if op == 'cut':
                if k > 0:
                    h = np.clip(0.5 - 0.5 * (d + e) / k, 0, 1)
                    d = d + (-e - d) * h + k * h * (1 - h)
                else:
                    h = (-e > d).astype(np.float32)
                    d = np.maximum(d, -e)
                if colour and col is not None:
                    w = h > 0.5
                    C[w], M[w], R[w] = col, mat, rough
                continue
            if k > 0:
                h = np.clip(0.5 + 0.5 * (d - e) / k, 0, 1)
                d = d + (e - d) * h - k * h * (1 - h)
            else:
                h = (e < d).astype(np.float32)
                d = np.minimum(d, e)
            if colour:
                # Colour seams stay tighter than the geometric blend.
                w = np.clip((h - 0.5) * 3 + 0.5, 0, 1)
                C += (col - C) * w[:, None]
                R += (rough - R) * w
                M = np.where(h > 0.5, mat, M)
        return (d, C, R, M) if colour else d

    def mesh(self, lo, hi, res=0.004, tris=None, ao=0.05, splits=3, most=60000):
        lo, hi = np.asarray(lo, np.float32), np.asarray(hi, np.float32)
        # Coarse to fine: each pass only looks near the surface that the last one found.
        from scipy.ndimage import zoom, minimum_filter, binary_dilation
        n = (np.ceil((hi - lo) / res / 9).astype(int) * 9 + 1)
        vol = None
        for step in (9, 3, 1):
            size = (n - 1) // step + 1
            if vol is None:
                ask = np.ones(size, bool)
                vol = np.zeros(size, np.float32)
            else:
                near = binary_dilation(np.abs(vol) < res * step * 3 * (1.35 if step == 1 else 1.6), iterations=1)
                ask = np.repeat(np.repeat(np.repeat(near, 3, 0), 3, 1), 3, 2)[1:-1, 1:-1, 1:-1]
                a = [np.arange(m) / 3 for m in size]
                i0 = [np.minimum(x.astype(int), k - 2) for x, k in zip(a, vol.shape)]
                w = [(x - k).astype(np.float32) for x, k in zip(a, i0)]
                for ax_ in range(3):
                    sh = [1, 1, 1]
                    sh[ax_] = -1
                    lo_, hi_ = np.take(vol, i0[ax_], ax_), np.take(vol, i0[ax_] + 1, ax_)
                    vol = lo_ + (hi_ - lo_) * w[ax_].reshape(sh)
            idx = np.argwhere(ask)
            for s in range(0, len(idx), 200_000):
                j = idx[s:s + 200_000]
                vol[j[:, 0], j[:, 1], j[:, 2]] = self((lo + j * (res * step)).astype(np.float32))
        v, f, _, _ = marching_cubes(vol, 0, spacing=(res,) * 3)
        v = (v + lo).astype(np.float32)
        f = f[:, ::-1].astype(np.int32)
        if tris and len(f) > tris:
            v, f = fast_simplification.simplify(v, f, target_count=tris)
            v = v.astype(np.float32)
        nrm = self.normal(v, res)
        v -= nrm * np.clip(self(v), -res, res)[:, None]
        # Split triangles that straddle a colour edge. New points stay on the old
        # edges, so no cracks open up.
        for _ in range(splits):
            _, C, R, M = self(v, True)
            key = np.concatenate([C, M[:, None]], 1)[f]
            mixed = np.flatnonzero((np.abs(key - np.roll(key, 1, axis=1)).max(2) > .10).any(1))
            size = np.linalg.norm(v[f[mixed, 0]] - v[f[mixed, 1]], axis=1)
            mixed = mixed[size > res * .3]
            if len(mixed) == 0 or len(mixed) > most:
                break
            v, f = trimesh.remesh.subdivide(v, f, face_index=mixed)
            v = v.astype(np.float32)
        nrm = self.normal(v, res)
        _, C, R, M = self(v, True)
        occ = np.zeros(len(v), np.float32)
        w = 0
        for t in (0.15, 0.35, 0.65, 1.0):
            h = ao * t
            occ += np.clip(self(v + nrm * h) / h, 0, 1) / t ** 0.5
            w += 1 / t ** 0.5
        A = 0.25 + 0.75 * occ / w
        # Make winding agree with the outward normals.
        fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        if (fn * nrm[f[:, 0]]).sum() < 0:
            f = f[:, ::-1]
        # Every triangle is of one stuff only.
        pick = M[f]
        one = np.where((pick[:, 1] == pick[:, 2]), pick[:, 1], pick[:, 0])
        key = np.stack([f.ravel(), np.repeat(np.round(one * 100), 3)], 1).astype(np.int64)
        _, at, back = np.unique(key[:, 0] * 100000 + key[:, 1], return_index=True, return_inverse=True)
        old = f.ravel()[at]
        v, nrm, C, R, A, M = v[old], nrm[old], C[old], R[old], A[old], np.repeat(one, 3)[at]
        f = back.reshape(-1, 3).astype(np.int32)
        col = np.concatenate([C, A[:, None]], 1).clip(0, 1)
        kind = np.floor(M / 10 + 1e-3)
        for pts, r0, r1, c, rough, mat in self.hairs:
            t = np.linspace(0, 1, 13)
            at_ = np.linspace(0, 1, len(pts))
            # A smooth way through the points
            from scipy.interpolate import PchipInterpolator
            line_ = PchipInterpolator(at_, pts)(t).astype(np.float32)
            way = np.gradient(line_, axis=0)
            way /= np.linalg.norm(way, axis=1, keepdims=True)
            side = np.cross(way, (.31, .9, .3))
            side /= np.linalg.norm(side, axis=1, keepdims=True)
            up = np.cross(way, side)
            a = np.arange(7) * 2 * np.pi / 7
            out = (side[:, None] * np.cos(a)[None, :, None] + up[:, None] * np.sin(a)[None, :, None]).astype(np.float32)
            vv = (line_[:, None] + out * (r0 + (r1 - r0) * t)[:, None, None]).reshape(-1, 3)
            i, j = np.meshgrid(np.arange(12), np.arange(7), indexing='ij')
            q = np.stack([i * 7 + j, i * 7 + (j + 1) % 7, (i + 1) * 7 + (j + 1) % 7, (i + 1) * 7 + j], -1).reshape(-1, 4)
            ff = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
            nn = out.reshape(-1, 3)
            w = np.cross(vv[ff[:, 1]] - vv[ff[:, 0]], vv[ff[:, 2]] - vv[ff[:, 0]])
            if (w * nn[ff[:, 0]]).sum() < 0: ff = ff[:, ::-1]
            f = np.concatenate([f, ff + len(v)]).astype(np.int32)
            v, nrm = np.concatenate([v, vv]), np.concatenate([nrm, nn])
            col = np.concatenate([col, np.tile([*c, 1.0], (len(vv), 1))]).astype(np.float32)
            R, M, kind = np.concatenate([R, np.full(len(vv), rough)]), np.concatenate([M, np.full(len(vv), mat)]), np.concatenate([kind, np.full(len(vv), np.floor(mat / 10 + 1e-3))])
        return dict(v=v, f=f, n=nrm, c=col, uv=np.stack([kind + R.clip(0, .98), M - 10 * kind], 1))

    def normal(self, v, e=0.003):
        g = np.stack([self(v + d) - self(v - d) for d in np.eye(3, dtype=np.float32) * e], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def poly(pts, fold=True):
    """Signed distance to a polygon seen from the front, in x and y. FOLD: the same on both sides."""
    P = np.asarray(pts, np.float32)
    def f(p):
        q = np.stack([np.abs(p[:, 0]) if fold else p[:, 0], p[:, 1]], 1)
        best, inside = np.full(len(q), 1e9, np.float32), np.ones(len(q), np.float32)
        for i in range(len(P)):
            a, b = P[i], P[i - 1]
            e, w = b - a, q - a
            t = np.clip((w @ e) / (e @ e), 0, 1)
            best = np.minimum(best, ((w - t[:, None] * e) ** 2).sum(1))
            c = np.stack([q[:, 1] >= a[1], q[:, 1] < b[1], e[0] * w[:, 1] > e[1] * w[:, 0]])
            inside = np.where(c.all(0) | (~c).all(0), -inside, inside)
        return inside * np.sqrt(best)
    return f


def line(pts, fold=True):
    """Distance to a line drawn on the front."""
    P = np.asarray(pts, np.float32)
    def f(p):
        q = np.stack([np.abs(p[:, 0]) if fold else p[:, 0], p[:, 1]], 1)
        best = np.full(len(q), 1e9, np.float32)
        for a, b in zip(P, P[1:]):
            e, w = b - a, q - a
            t = np.clip((w @ e) / (e @ e), 0, 1)
            best = np.minimum(best, ((w - t[:, None] * e) ** 2).sum(1))
        return np.sqrt(best)
    return f


def write(m, path):
    """One part as people.py reads it: counts, places, normals, colours, uv, corners.
    u is roughness plus the kind of stuff, v the stuff."""
    v, i = np.asarray(m['v'], np.float32), np.asarray(m['f'], np.uint32)
    with open(path, 'wb') as o:
        o.write(np.array([len(v), i.size], np.uint32).tobytes())
        for k in ('v', 'n', 'c', 'uv'): o.write(np.asarray(m[k], np.float32).tobytes())
        o.write(i.tobytes())
