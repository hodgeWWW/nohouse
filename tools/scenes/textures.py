"""Paints every surface in the scenes. All of them repeat without a seam.

    python textures.py OUT [name ...]

Writes NAME_c.png (colour), NAME_n.png (normal, green up) and NAME_m.png
(red: occlusion, green: roughness, blue: metal). SIZE says how many metres
one repeat covers.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates

N = 2048
Y, X = np.mgrid[0:N, 0:N] / N
SIZE = dict(floor=2.4, wood=1.2, brick=1.88, plaster=2.0, leather=.6, brass=.8, steel=2.0, hull=2.0, carpet=1.2, rock=3.0, snow=3.0, deck=2.4, log=1.2, felt=.5, panel=2.0)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def noise(seed, lo, hi, slope=1.0, sx=1.0, sy=1.0):
    """Smooth random field between LO and HI ripples per repeat, 0..1."""
    r = np.random.default_rng(seed)
    fy, fx = np.fft.fftfreq(N, 1 / N)[:, None], np.fft.rfftfreq(N, 1 / N)[None]
    f = np.hypot(fx * sx, fy * sy)
    a = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1e-6) ** (1 + slope), 0)
    v = np.fft.irfft2(a * np.exp(2j * np.pi * r.random(a.shape)), s=(N, N))
    v = (v - v.mean()) / (v.std() + 1e-12)
    return np.clip(.5 + v * .2, 0, 1).astype(np.float32)


def warp(v, dx, dy, amount):
    return map_coordinates(v, [(Y + (dy - .5) * amount) * N, (X + (dx - .5) * amount) * N], order=1, mode='grid-wrap').astype(np.float32)


def blur(v, s):
    return gaussian_filter(v, s, mode='wrap')


def step(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(v, *stops):
    at = [s[0] for s in stops]
    c = np.stack([rgb(s[1]) for s in stops])
    return np.stack([np.interp(v, at, c[:, k]) for k in range(3)], -1).astype(np.float32)


def mix(a, b, t):
    t = np.asarray(t)
    return a + (b - a) * (t[..., None] if np.ndim(a) == 3 or np.ndim(b) == 3 else t)


def cavity(h, s=6):
    d = h - blur(h, s)
    return np.clip(1 + d / (np.abs(d).std() * 6 + 1e-9), 0, 1)


def grain(seed, rings=9, along=1):
    """Wood: long fibres along Y, warped, with darker late wood and pores."""
    a = noise(seed, 1, 6, .8, 1, 6)
    b = noise(seed + 1, 2, 24, .9, 1, 9)
    u = X + (a - .5) * .35 + (b - .5) * .06
    r = np.sin(2 * np.pi * u * rings) * .5 + .5
    late = r ** 3
    fib = noise(seed + 2, 60, 900, .25, 1, 34)
    pore = step(.62, .80, noise(seed + 3, 160, 1000, 0, 1, 26))
    return late, fib, pore


def boards(seed, across, long, gap):
    """Rows of boards running along Y. Returns id, distance to the edge (m-ish) and per-board offsets."""
    r = np.random.default_rng(seed)
    col = np.floor(X * across).astype(int) % across
    shift = r.random(across)[col]
    v = (Y + shift) * long
    row = np.floor(v).astype(int) % long
    e = np.minimum(np.minimum(X * across % 1, 1 - X * across % 1) / across, np.minimum(v % 1, 1 - v % 1) / long)
    k = r.random((across, long))
    return col * long + row, step(0, gap, e), k[col, row]


def planks(seed, across, long, gap, dark, mid, light, wear, gloss):
    ident, edge, tone = boards(seed, across, long, gap)
    late, fib, pore = grain(seed + 10, 14)
    # Every board is cut from another place in the tree.
    r = np.random.default_rng(seed + 5)
    dx, dy = (r.integers(0, N, across * long)[ident] for _ in range(2))
    iy, ix = (np.mgrid[0:N, 0:N][0] + dy) % N, (np.mgrid[0:N, 0:N][1] + dx) % N
    late, fib, pore = late[iy, ix], fib[iy, ix], pore[iy, ix]
    t = np.clip(.52 + (fib - .5) * .55 - late * .30 + (tone - .5) * .50, 0, 1)
    c = ramp(t, (0, dark), (.5, mid), (1, light))
    c = mix(c, c * .45, pore * .7)
    old = noise(seed + 7, 1, 40, .7)
    scratch = step(.80, .92, noise(seed + 8, 30, 700, .1, 1, 40)) * step(.5, .7, old)
    c = mix(c, c * 1.25 + .02, scratch * .5)
    c *= (.12 + .88 * edge)[..., None]
    dirt = step(.45, .8, noise(seed + 9, 2, 90, .8))
    c = mix(c, c * np.array([.62, .56, .5]), dirt * wear)
    h = edge * 1.0 - pore * .10 - late * .05 + fib * .10 + (tone - .5) * .15 - scratch * .06
    rough = gloss + .20 * fib + .30 * dirt * wear + .22 * step(.5, .75, old) + .12 * (1 - edge)
    return c, h, rough, 0, edge * .8 + .2


def t_floor():
    return *planks(1, 16, 2, .0011, '#1c0d06', '#4a2713', '#7a4a26', .7, .30), 6


def t_deck():
    c, h, r, m, ao = planks(41, 16, 1, .0024, '#3a3128', '#75685a', '#a49684', .5, .62)
    frost = step(.55, .8, noise(47, 3, 400, .5)) * .35
    return mix(c, rgb('#dfe7ee') * np.ones_like(c), frost), h, r, m, ao, 9


def t_wood():
    late, fib, pore = grain(21, 10)
    t = np.clip(.55 + (fib - .5) * .6 - late * .42, 0, 1)
    c = mix(ramp(t, (0, '#170a05'), (.5, '#3c1a0c'), (1, '#6b3518')), rgb('#0a0402') * np.ones((N, N, 3)), pore * .5)
    smear = noise(25, 2, 50, .6)
    return c, fib * .3 - pore * .5 - late * .1, .24 + .16 * smear + .12 * fib + pore * .1, 0, 1 - pore * .3, 2.2


def t_log():
    late, fib, pore = grain(31, 12)
    t = np.clip(.6 + (fib - .5) * .7 - late * .5, 0, 1)
    c = ramp(t, (0, '#5a371c'), (.5, '#a06c3a'), (1, '#c9975c'))
    crack = step(.80, .88, noise(36, 6, 300, .5, 1, 30))
    return mix(c, c * .25, crack), fib * .5 - crack * 2 - late * .3, .58 + .2 * fib, 0, 1 - crack * .6, 5


def t_brick():
    rows, cols = 24, 8
    wob, wob2 = noise(51, 8, 200, .5) - .5, noise(52, 8, 200, .5) - .5
    v = Y * rows + wob * .22
    row = np.floor(v).astype(int) % rows
    u = X * cols + .5 * (row % 2) + wob2 * .10
    col = np.floor(u).astype(int) % cols
    ex, ey = np.minimum(u % 1, 1 - u % 1) / cols, np.minimum(v % 1, 1 - v % 1) / rows
    r = np.random.default_rng(53)
    tone, kind, tilt = (r.random((rows, cols))[row, col] for _ in range(3))
    chip = noise(54, 20, 400, .4)
    d = np.minimum(ex, ey) - .0032 - step(.62, .85, chip) * .0035
    m = step(0, .0022, d)
    pit = step(.66, .80, noise(55, 80, 900, .1))
    fine = noise(56, 60, 1000, .3)
    c = ramp(np.clip(tone * .7 + fine * .5 - .1, 0, 1), (0, '#3d1610'), (.35, '#6b2a1b'), (.7, '#8c3e27'), (1, '#a9603f'))
    c = mix(c, ramp(fine, (0, '#1d1614'), (1, '#4a3c36')), (kind > .88) * .8)
    white = step(.60, .85, noise(57, 3, 60, .6)) * .28
    c = mix(c, rgb('#a59888') * np.ones_like(c), white * fine)
    c *= (1 - pit * .45)[..., None]
    mortar = ramp(noise(58, 60, 1000, .2), (0, '#4d463f'), (1, '#8b8176'))
    c = mix(mortar, c, m)
    soot = step(.4, .85, noise(59, 1, 12, .8))
    c *= (1 - soot * .35)[..., None]
    h = m * (1.0 + (tilt - .5) * .35) + fine * .22 * m - pit * .35 * m + (1 - m) * noise(60, 100, 900, .1) * .25
    return c, h, .80 + .15 * fine - white * .1, 0, .45 + .55 * blur(m, 5), 14


def t_plaster():
    big, mid, fine = noise(61, 1, 8, .8), noise(62, 5, 60, .5), noise(63, 90, 900, .2)
    trowel = noise(64, 6, 200, .5, 1, 5)
    c = ramp(np.clip(big * .6 + mid * .4, 0, 1), (0, '#5d6157'), (.5, '#7b7d70'), (1, '#94937f'))
    crack = step(.013, .003, np.abs(warp(noise(65, 2, 26, .9), mid, trowel, .06) - .5)) * step(.55, .7, noise(66, 1, 6, .8))
    return mix(c, c * .4, crack), mid * .5 + trowel * .6 + fine * .12 - crack * .8, .78 + .14 * fine, 0, 1 - crack * .4, 4


def cells(seed, count):
    """Distance to the nearest two of COUNT points, repeating."""
    from scipy.spatial import cKDTree
    p = np.random.default_rng(seed).random((count, 2))
    q = np.concatenate([p + [i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    d, i = cKDTree(q).query(np.stack([X.ravel(), Y.ravel()], 1), k=2, workers=-1)
    return d[:, 0].reshape(N, N), d[:, 1].reshape(N, N), (i[:, 0] % count).reshape(N, N)


def t_leather():
    a, b, i = cells(71, 9000)
    a2, b2, _ = cells(72, 34000)
    k = step(0, .0038, b - a) * .8 + step(0, .0018, b2 - a2) * .3
    worn, crease = noise(73, 1, 10, .8), step(.02, .0, np.abs(noise(74, 2, 40, .7) - .5))
    c = ramp(np.clip(k * .5 + worn * .6, 0, 1), (0, '#160504'), (.5, '#451310'), (1, '#742a1e'))
    return mix(c, c * .5, crease * .5), k - crease * .8, .36 + .22 * (1 - k) + .18 * worn, 0, .6 + .4 * np.clip(k, 0, 1), 2.2


def t_brass():
    s = noise(81, 40, 1000, .1, 1, 60)
    tarnish = step(.52, .95, noise(82, 2, 200, .7)) * .6
    c = mix(rgb('#c89a4c') * np.ones((N, N, 3)), rgb('#5b3f1c') * np.ones((N, N, 3)), tarnish * .75)
    return c * (.88 + .2 * s)[..., None], s * .1 - tarnish * .06, .20 + .14 * s + .34 * tarnish, 1 - tarnish * .25, 1, 1


def t_steel():
    rust = step(.60, .78, noise(91, 2, 400, .6))
    s, dent = noise(92, 30, 900, .1, 1, 20), noise(93, 2, 14, .8)
    c = mix(ramp(s, (0, '#2f3f42'), (1, '#4c6063')), ramp(noise(94, 20, 900, .3), (0, '#2a120a'), (1, '#8a4a22')), rust)
    drip = step(.62, .9, noise(95, 4, 120, .6, 5, 1)) * .4
    return mix(c, c * .55, drip), dent * 1.2 + s * .1 + rust * .5 * noise(96, 60, 900, .2), .42 + .12 * s + rust * .42, .15 * (1 - rust), 1, 4


def lines(at, w):
    d = np.minimum.reduce([np.minimum(np.abs(v - a), 1 - np.abs(v - a)) for v, a in at])
    return step(w, w * .35, d)


def t_hull():
    # White composite panels with seams, bolts and little access hatches.
    d = np.ones((N, N)) * 9
    r = np.random.default_rng(101)
    tone = np.zeros((N, N))
    rects = [(0, 0, .5, .25), (.5, 0, .5, .5), (0, .25, .25, .5), (.25, .25, .25, .25), (.25, .5, .75, .25), (0, .75, .375, .25), (.375, .75, .625, .25)]
    for x, y, w, h in rects:
        q = np.minimum(np.minimum(X - x, x + w - X), np.minimum(Y - y, y + h - Y))
        inside = q >= 0
        d = np.where(inside, q, d)
        tone[inside] = r.random()
    gap = step(.0012, .0030, d)
    bolt = np.zeros((N, N))
    for x, y, w, h in rects:
        for i in (0, 1):
            for j in (0, 1):
                e = np.hypot(X - (x + (.012 if i == 0 else w - .012)), Y - (y + (.012 if j == 0 else h - .012)))
                bolt = np.maximum(bolt, step(.0042, .0034, e) - .8 * step(.0016, .0012, e))
    fine, wear = noise(102, 100, 1000, .1), step(.62, .85, noise(103, 3, 300, .5))
    c = ramp(np.clip(tone * .5 + fine * .2 + .2, 0, 1), (0, '#a9adb0'), (1, '#d6d8d8'))
    c = mix(c, rgb('#7b7f83') * np.ones_like(c), np.clip(bolt, 0, 1) * .7)
    c = mix(c, c * .85, wear * .5) * (.18 + .82 * gap)[..., None]
    return c, gap * 1.4 + bolt * .8 + (tone - .5) * .15, .36 + .14 * fine + .2 * wear, .0, .35 + .65 * gap, 7


def t_panel():
    # Dark ribbed floor of the ship.
    rib = np.abs((X * 64) % 1 - .5) * 2
    ribs = step(.25, .45, rib)
    e = np.minimum(np.minimum(X * 2 % 1, 1 - X * 2 % 1), np.minimum(Y * 2 % 1, 1 - Y * 2 % 1)) / 2
    gap, frame = step(.0010, .0024, e), step(.012, .014, e)
    h = gap * 1.0 + np.where(frame > .5, ribs * .5 - .3, 0)
    wear = step(.5, .85, noise(111, 2, 300, .6))
    c = ramp(np.clip(.35 + .35 * wear + .2 * noise(112, 90, 900, .1), 0, 1), (0, '#15181c'), (1, '#3f444a')) * (.25 + .75 * gap)[..., None]
    return c, h, .38 + .25 * wear, .55, .4 + .6 * gap, 9


def t_carpet():
    # A worn rug: diamonds and a pile of short threads.
    pile = noise(121, 200, 1020, -.2)
    u, v = (X + Y) * 4, (X - Y) * 4
    a, b = np.abs(u % 1 - .5), np.abs(v % 1 - .5)
    pat = np.where(np.maximum(a, b) > .44, 1, np.where(np.maximum(a, b) < .16, 2, 0))
    cols = np.stack([rgb('#4a0f12'), rgb('#a07a35'), rgb('#15303a')])
    c = cols[pat] * (.55 + .75 * pile)[..., None]
    worn = step(.5, .85, noise(122, 1, 12, .8))
    return mix(c, c.mean(-1, keepdims=True) * np.array([1.1, .95, .8]), worn * .4), pile, .95, 0, .6 + .4 * pile, 3


def t_felt():
    pile, big = noise(131, 180, 1020, -.1, 1, 1.6), noise(132, 1, 20, .6)
    return np.repeat((.62 + .5 * pile + .25 * (big - .5))[..., None], 3, -1), pile, .95, 0, .75 + .25 * pile, 1.5


def t_rock():
    a, b, i = cells(141, 60)
    ridge = 1 - np.abs(noise(142, 1, 300, .75) - .5) * 2
    layer = np.sin(2 * np.pi * (Y * 9 + (noise(143, 1, 12, .9) - .5) * 5)) * .5 + .5
    fine = noise(144, 20, 1000, .35)
    h = ridge * 2.2 + layer * .7 + fine * .8 + step(0, .02, b - a) * .5
    h = (h - h.min()) / np.ptp(h)
    c = ramp(np.clip(h * .8 + (fine - .5) * .5, 0, 1), (0, '#1d1c1c'), (.5, '#4c4844'), (1, '#8a847b'))
    return c, h * 6, .82 + .1 * fine, 0, np.clip(cavity(h, 30), .3, 1), 16


def t_snow():
    big, drift, fine = noise(151, 1, 8, .9), noise(152, 3, 60, .7, 1, 2.2), noise(153, 120, 1000, 0)
    h = big * 2 + drift * 1.6 + fine * .18
    c = ramp(np.clip(drift, 0, 1), (0, '#c6d3e2'), (.5, '#e6ecf3'), (1, '#f6f8fa'))
    return c, h, .62 + .3 * fine, 0, .8 + .2 * drift, 7


def normal(h, strength):
    # STRENGTH is the height of 1.0 in millimetres for one metre of texture.
    gy, gx = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2, (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    k = strength * N / 2048 * .62
    n = np.stack([-gx * k, gy * k, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[2:] or SIZE:
        c, h, rough, metal, ao, k = globals()['t_' + name]()
        save = lambda a, s: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(out / f'{name}_{s}.png')
        save(c, 'c')
        save(normal(h.astype(np.float32), k) * .5 + .5, 'n')
        o = np.ones((N, N))
        save(np.stack([o * ao, o * rough, o * metal], -1), 'm')
        print(name, flush=True)
    (out / 'size.json').write_text(json.dumps(SIZE))


if __name__ == '__main__':
    main()
