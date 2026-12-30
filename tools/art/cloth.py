"""Real folds. A garment is given a little more cloth than the body under it
needs and is left to settle; what stands off the body becomes a height that a
sculpt can add to its surface."""
import ctypes as C
import os
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
import fast_simplification
import trimesh
from skimage.measure import marching_cubes

HERE = Path(__file__).parent


def _lib():
    so = Path(os.environ.get('TMPDIR', '/tmp')) / 'nohouse_cloth.so'
    if not so.exists() or so.stat().st_mtime < (HERE / 'cloth.cpp').stat().st_mtime:
        t = so.with_suffix(f'.{os.getpid()}')
        subprocess.run(['clang++', '-O3', '-ffast-math', '-march=native', '-std=c++17', '-shared', '-fPIC', str(HERE / 'cloth.cpp'), '-o', str(t)], check=True)
        t.rename(so)
    return C.CDLL(str(so))


def folds(body, lo, hi, extra, free, size=.0045, reach=.014, stiff=.35, most=.016, gravity=.6, steps=140, rounds=14, seed=1):
    """body(p): distance to the body. extra(p) -> (n, 2): how much more cloth there is across and along (y).
    free(p) -> 0..1: where it may move. REACH: how thick the cloth is; folds are never narrower. Returns f(p), the height of the cloth over the body."""
    lo, hi = np.asarray(lo, np.float32), np.asarray(hi, np.float32)
    res = size * 1.5
    n = np.ceil((hi - lo) / res).astype(int) + 1
    g = np.stack(np.meshgrid(*[lo[i] + np.arange(n[i]) * res for i in range(3)], indexing='ij'), -1).reshape(-1, 3).astype(np.float32)
    vol = np.concatenate([body(g[i:i + 400_000]) for i in range(0, len(g), 400_000)]).astype(np.float32).reshape(n)
    v, f, _, _ = marching_cubes(vol, 0, spacing=(res,) * 3)
    v = (v + lo).astype(np.float32)
    f = f.astype(np.int32)
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum() / 2
    v, f = trimesh.remesh.subdivide(v, f)
    v, f = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=int(area / (size * size * .433)))
    v, f = v.astype(np.float32), f.astype(np.int64)
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    opp = np.concatenate([f[:, 2], f[:, 0], f[:, 1]])
    key = e[:, 0] * len(v) + e[:, 1]
    o = np.argsort(key, kind='stable')
    key, e, opp = key[o], e[o], opp[o]
    first = np.concatenate([[True], key[1:] != key[:-1]])
    edges = e[first]
    pair = np.flatnonzero(~first)
    bend = np.stack([opp[pair - 1], opp[pair]], 1)
    # Even the triangles out a little
    for _ in range(6):
        s, c = np.zeros_like(v), np.zeros(len(v), np.float32)
        for a, b in ((0, 1), (1, 0)):
            np.add.at(s, edges[:, a], v[edges[:, b]])
            np.add.at(c, edges[:, a], 1)
        v = v * .5 + s / np.maximum(c, 1)[:, None] * .5
        d = body(v)
        gr = np.stack([body(v + q) - body(v - q) for q in np.eye(3, dtype=np.float32) * .002], 1)
        v = (v - gr / np.maximum(np.linalg.norm(gr, axis=1, keepdims=True), 1e-6) * d[:, None]).astype(np.float32)

    def rest(ix):
        d = v[ix[:, 0]] - v[ix[:, 1]]
        x = extra((v[ix[:, 0]] + v[ix[:, 1]]) / 2)
        up = np.abs(d[:, 1])
        side = np.hypot(d[:, 0], d[:, 2])
        return np.hypot(side * (1 + x[:, 0]), up * (1 + x[:, 1]))
    rng = np.random.default_rng(seed)
    # Thick cloth does not bend sharply: points some way apart keep their distance too.
    near = cKDTree(v)
    far = []
    for r in (reach * .6, reach):
        ring = near.query_pairs(r * 1.12, output_type='ndarray')
        ring = ring[np.linalg.norm(v[ring[:, 0]] - v[ring[:, 1]], axis=1) > r * .88]
        far.append(ring[rng.permutation(len(ring))[:len(v) * 5]])
    both = np.concatenate([edges, bend, *far])
    want = rest(both).astype(np.float32)
    firm = np.concatenate([np.full(len(edges), .9), np.full(len(both) - len(edges), stiff)]).astype(np.float32)
    o = rng.permutation(len(both))
    both, want, firm = both[o].astype(np.int32), want[o], firm[o]
    w = free(v).astype(np.float32)
    x = v + (gr / np.maximum(np.linalg.norm(gr, axis=1, keepdims=True), 1e-6) * (rng.uniform(.0002, .0014, len(v)) * (w > 0))[:, None]).astype(np.float32)
    x = np.ascontiguousarray(x, np.float32)
    P = lambda a, t=C.c_float: np.ascontiguousarray(a).ctypes.data_as(C.POINTER(t))
    dim = np.array(vol.shape, np.int32)
    _lib().settle(len(x), P(x), P(w), len(both), P(both, C.c_int), P(want), P(firm), P(vol), P(dim, C.c_int), P(lo), C.c_float(res), C.c_float(most), C.c_float(gravity), steps, rounds)
    high = np.maximum(body(x), 0)
    for _ in range(4):
        q, c = np.zeros(len(x)), np.zeros(len(x))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(q, edges[:, a], high[edges[:, b]])
            np.add.at(c, edges[:, a], 1)
        high = high * .5 + q / np.maximum(c, 1) * .5
    tree = cKDTree(x)

    # Kept on a grid, because it is asked for a few million times.
    near = np.flatnonzero(np.abs(vol.ravel()) < max(.03, most * 2))
    d, i = tree.query(g[near], 10, workers=1)
    k = np.exp(-(d / (size * .8)) ** 2) + 1e-9
    grid = np.zeros(vol.size, np.float32)
    grid[near] = (high[i] * k).sum(1) / k.sum(1) * (d[:, 0] < .03)
    grid = grid.reshape(vol.shape)
    memo = [None, None]

    def height(p):
        if memo[0] is not p:
            memo[1] = map_coordinates(grid, ((p - lo) / res).T, order=1, mode='nearest', prefilter=False).astype(np.float32)
            memo[0] = p
        return memo[1]
    height.points, height.high = x, high
    return height
