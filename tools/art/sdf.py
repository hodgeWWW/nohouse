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
        for op, f, col, k, rough, mat in self.ops:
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

    def mesh(self, lo, hi, res=0.004, tris=None, ao=0.05, splits=3):
        lo, hi = np.asarray(lo, np.float32), np.asarray(hi, np.float32)
        # Coarse pass, then fine samples only near the surface.
        step = 6
        n = np.ceil((hi - lo) / res / step).astype(int) * step + 1
        ax = [lo[i] + np.arange(n[i]) * res for i in range(3)]
        cg = np.stack(np.meshgrid(*[a[::step] for a in ax], indexing='ij'), -1).reshape(-1, 3).astype(np.float32)
        cd = self(cg).reshape([(m - 1) // step + 1 for m in n])
        from scipy.ndimage import zoom, minimum_filter
        vol = zoom(cd, [n[i] / cd.shape[i] for i in range(3)], order=1, grid_mode=False).astype(np.float32)
        near = zoom((minimum_filter(np.abs(cd), 3) < res * step * 1.6).astype(np.uint8),
                    [n[i] / cd.shape[i] for i in range(3)], order=0).astype(bool)
        idx = np.argwhere(near)
        for s in range(0, len(idx), 400_000):
            j = idx[s:s + 400_000]
            vol[j[:, 0], j[:, 1], j[:, 2]] = self((lo + j * res).astype(np.float32))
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
            if len(mixed) == 0 or len(mixed) > 60000:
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
        col = np.concatenate([C, A[:, None]], 1).clip(0, 1)
        vis = trimesh.visual.TextureVisuals(uv=np.stack([R, 1 - M], 1))
        m = trimesh.Trimesh(v, f, vertex_normals=nrm, visual=vis, process=False)
        m.vertex_attributes['color'] = (col * 255).round().astype(np.uint8)
        return m

    def normal(self, v, e=0.003):
        g = np.stack([self(v + d) - self(v - d) for d in np.eye(3, dtype=np.float32) * e], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def write(parts, path):
    """parts: {name: mesh}. Raw binary that the Godot importer script reads:
    count, then per part: name, vertex count, index count, pos, normal, colour, uv, index."""
    import struct
    with open(path, 'wb') as o:
        o.write(b'NHM1' + struct.pack('<I', len(parts)))
        for name, m in parts.items():
            b = name.encode()
            o.write(struct.pack('<I', len(b)) + b)
            v = np.asarray(m.vertices, np.float32)
            i = np.asarray(m.faces, np.int32)[:, ::-1]  # Godot front faces are clockwise
            uv = np.asarray(m.visual.uv, np.float32).copy()
            uv[:, 1] = 1 - uv[:, 1]
            o.write(struct.pack('<II', len(v), i.size))
            o.write(v.tobytes() + np.asarray(m.vertex_normals, np.float32).tobytes())
            o.write((m.vertex_attributes['color'].astype(np.float32) / 255).tobytes() + uv.tobytes() + i.tobytes())
