"""Clothes and hands. The body under them is only a shape for the cloth to lie on:
folds are settled by cloth.py, and what a tailor would add is laid on top."""
import numpy as np
from sdf import *
from cloth import folds

GOLD, BONE = '#d8b15a', '#cfc5ae'


def around(p, c=(0, 0), z=0.0):
    """Angle about the vertical axis, 0 at the front, and distance from it."""
    x, y = p[:, 0] - c[0], p[:, 2] - z
    return np.arctan2(x, y), np.hypot(x, y)


def groove(s, d, wide=.0016, deep=.0012):
    """A seam along where d(p) is 0."""
    s.bump(lambda p: -deep * np.exp(-(d(p) / wide) ** 2))


def stitches(s, d, off=.005, wide=.0009, high=.0006):
    s.bump(lambda p: high * np.exp(-((d(p) - off) / wide) ** 2) * (np.sin(p[:, 1] * 1500 + p[:, 0] * 900) > -.3))


def button(s, at, r=.0095, col=None, up=(0, 0, 1), mat=None):
    """Four holes and a rim, facing UP."""
    up = np.asarray(up, np.float32)
    up /= np.linalg.norm(up)
    x = np.cross((0, 1, 0), up)
    x /= np.linalg.norm(x)
    y = np.cross(up, x)
    R = np.stack([x, y, up], 1).astype(np.float32)
    at = np.asarray(at, np.float32)
    metal = mat == METAL
    q = lambda p: (p - at) @ R

    def f(p):
        w = q(p)
        rad = np.hypot(w[:, 0], w[:, 1])
        rim = np.hypot(rad - r * .86, w[:, 2] - .0016) - r * .17
        disc = np.maximum(rad - r * .9, np.abs(w[:, 2]) - .0016)
        if metal:
            disc = np.minimum(disc, np.maximum(rad - r * .7, np.abs(w[:, 2]) - .0016 - .0022 * np.clip(1 - (rad / r / .7) ** 2, 0, 1)))
            return np.minimum(rim, disc)
        holes = np.hypot(np.abs(w[:, 0]) - r * .24, np.abs(w[:, 1]) - r * .24) - r * .12
        return np.maximum(np.minimum(rim, disc), -holes)
    s.add(f, col or '#3a2c22', 0, .22 if metal else .35, METAL if metal else HARD)


def links(s, pts, r=.0030, col=GOLD):
    """A fine chain along PTS."""
    P = np.asarray(pts, np.float32)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])

    def f(p):
        best, along = np.full(len(p), 9., np.float32), np.zeros(len(p), np.float32)
        for i, (a, b) in enumerate(zip(P, P[1:])):
            e = b - a
            t = np.clip((p - a) @ e / (e @ e), 0, 1)
            d = np.linalg.norm(p - a - t[:, None] * e, axis=1)
            w = d < best
            best, along = np.where(w, d, best), np.where(w, L[i] + t * (L[i + 1] - L[i]), along)
        return best - r * (.45 + .55 * np.abs(np.sin(along / (r * 3.2) * np.pi)))
    s.add(f, col, 0, .22, METAL)


class Body:
    """The figure under the clothes."""
    def __init__(self, o):
        self.o = o
        W, D, B = o.get('w', 1.0), o.get('d', 1.0), o.get('belly', 0.0)
        self.W, self.D, self.B = W, D, B
        self.R = o.get('nr', .092)                                # round the neck
        c = Sculpt()
        c.add(ell((0, .60, -.01), (.170 * W + B * .5, .17, .140 * D + B)), '#ffffff')
        c.add(ell((0, .76, .01 + B * .25), (.158 * W + B * .8, .19, .128 * D + B)), '#ffffff', .06)
        c.add(ell((0, .955, -.004), (.172 * W, .175, .122 * D)), '#ffffff', .08)
        c.add(mirror(ell((.070 * W, .985, .055 * D), (.085 * W, .070, .066 * D))), '#ffffff', .06)          # chest
        c.add(mirror(ell((.085 * W, .985, -.060 * D), (.075 * W, .095, .060 * D))), '#ffffff', .06)         # shoulder blades
        c.add(mirror(cap((.02, 1.100, -.022), (.150 * W, 1.060, -.014), .054, .050)), '#ffffff', .05)       # up to the neck
        c.add(mirror(ell((.166 * W, 1.030, -.010), (.054, .062, .060))), '#ffffff', .04)
        c.add(cap((0, 1.04, -.012), (0, 1.115, -.006), self.R - .002), '#ffffff', .03)
        self.skin = c

    def __call__(self, p):
        return self.skin(p)

    def front(self, x, y, off=0.0):
        """The point of the front at x, y, and which way it faces."""
        z = .5
        for _ in range(60):
            d = float(self.skin(np.array([[x, y, z]], np.float32))[0]) - off
            z -= d * .8
            if abs(d) < 2e-4: break
        q = np.array([[x, y, z]], np.float32)
        return q[0], self.skin.normal(q)[0]


def loose(body, o, open_=None):
    """How the main cloth falls."""
    W = body.W
    full, reach = o.get('full', 1.0), o.get('reach', .020)

    def extra(p):
        waist = np.exp(-((p[:, 1] - .80) / .10) ** 2)
        return np.stack([.030 + .03 * waist, .042 + .055 * waist], 1) * full

    def free(p):
        f = smooth(1.075, 1.04, p[:, 1]) * smooth(.565, .60, p[:, 1])
        for x, y in o.get('pins', ()): f = f * (np.linalg.norm(np.stack([p[:, 0] - x, p[:, 1] - y, np.minimum(p[:, 2], 0) * 3], 1), axis=1) > .020)
        if open_ is not None: f = f * ((open_(p) > .008) | (p[:, 2] < 0))
        f = f * ((np.abs(p[:, 0]) > .012) | (p[:, 2] < 0) | bool(o.get('shut')))
        return (f > .5).astype(np.float32)
    m = .25 * W + body.B + .05
    return folds(body, (-m, .5, -.32), (m, 1.2, .36), extra, free, reach=reach, stiff=o.get('stiff', .4), most=o.get('most', .013), seed=o.get('seed', 3), size=.0055, steps=110)


def collar(s, o, R, col, mat, high=.050, tips=.052, spread=26, top=1.150, z=.0, thick=.0036):
    """A folded shirt collar: a cone round the neck with two points."""
    tilt = .16

    def q(p):
        a, r = around(p, z=z)
        return np.abs(np.degrees(a)), r, p[:, 1] + tilt * (p[:, 2] - z)

    def leaf(p):
        a, r, y = q(p)
        down = top - y
        at = R + .002 + np.maximum(down, -.004) * .50 + .0045 * np.exp(-(down / .006) ** 2)
        long = .034 + (tips - .034) * smooth(62, 26, a) + .010 * smooth(40, 24, a)
        gap = (3 + spread * np.clip(down / .06, 0, 1.2)) - a
        return np.maximum.reduce([np.abs(r - at) * .89 - thick / 2, down - long, -down - .002, np.radians(gap) * R]) - .0008

    def band(p):
        a, r, y = q(p)
        return np.maximum(np.abs(r - R) - .0022, np.maximum(y - top, top - .055 - y))
    s.add(band, col, 0, .8, mat)
    s.add(leaf, col, 0, .8, mat)

    def edge(p):
        a, r, y = q(p)
        down = top - y
        long = .034 + (tips - .034) * smooth(62, 26, a) + .010 * smooth(40, 24, a)
        gap = np.radians(a - (3 + spread * np.clip(down / .06, 0, 1.2))) * R
        return np.where(np.abs(r - R - down * .5) < .010, np.minimum(long - down, gap), 9)
    stitches(s, edge, .0050)


def tie(s, body, o, bot):
    """Knot with a dimple, and a blade that hangs over the chest."""
    R = body.R
    top = 1.108
    wide = lambda y: np.interp(y, [.70, bot, 1.0, top - .012, top], [.036, .032, .024, .0125, .012])
    blade = lambda p: np.where(p[:, 2] > 0, np.maximum(np.abs(p[:, 0]) - wide(p[:, 1]), np.maximum(p[:, 1] - top, bot + .004 - p[:, 1])), .2)

    def high(p):
        k = p[:, 0] / wide(p[:, 1])
        near = smooth(.95, top, p[:, 1])
        return .0095 - .0035 * k ** 2 + .0022 * near * (np.cos(k * 5.2) - .4) + .008 * smooth(1.02, 1.09, p[:, 1])
    s.layer(blade, high, o['tie'], SILK, .42, .003)
    z = R + .014
    knot = lambda p: squash(cap((0, 1.121, z - .004), (0, 1.098, z + .002), .0215, .0135), (0, 1.11, z), (1, 1, .62))(p) + .0011 * np.sin(p[:, 0] * 260 + p[:, 1] * 120)
    s.add(knot, o['tie'], .001, .42, SILK)
    if o.get('tie2'):
        on = lambda p: (blade(p) < .001) | (np.linalg.norm(p - (0, 1.11, z), axis=1) < .027)
        s.paint(lambda p: smooth(.0052, .0044, np.abs((p[:, 1] + p[:, 0] * .8) % .030 - .015)) * on(p) * (p[:, 2] > .04) * (np.abs(p[:, 0]) < wide(p[:, 1]) + .001), o['tie2'])


def bow(s, body, o):
    z = body.R + .016
    y = 1.106

    def wing(p):
        x = np.abs(p[:, 0])
        k = np.clip((x - .008) / .046, 0, 1)
        half = .0085 + .0185 * k ** .8
        thick = .0062 + .0030 * np.sin(k * np.pi)
        w = p[:, 1] - y
        # Pleats run into the knot.
        ripple = .0017 * np.cos(w / half * 7.5) * (1 - k * .8)
        dz = np.abs(p[:, 2] - z + .10 * x * x / .054 * 2 + .001) - thick - ripple
        return np.maximum.reduce([dz, np.abs(w) - half, .003 - x, x - .055 - .0035 * np.cos(w / half * 3.1)]) * .75
    s.add(wing, o['bow'], .0015, .40, SILK)
    s.add(lambda p: ell((0, y, z + .002), (.0105, .0135, .0095))(p) + .0007 * np.sin(p[:, 0] * 700), o['bow'], .001, .40, SILK)


def roll(s, o, r):
    """A knitted collar, turned down."""
    s.add(lambda p: np.hypot(around(p, z=-.004)[1] - r - .007, (p[:, 1] + .12 * p[:, 2] - 1.128) * .52) - .0125, o['roll'], .002, .9, RIB)
    s.add(lambda p: np.hypot(around(p, z=-.004)[1] - r - .012, (p[:, 1] + .12 * p[:, 2] - 1.098) * .7) - .0095, o['roll'], .003, .9, RIB)


def flightsuit(o):
    """A pressure suit: panels, a neck ring, straps, a patch."""
    body = Body(o)
    W, R = body.W, body.R
    s = Sculpt()
    fall = loose(body, dict(o, shut=True, reach=.024, full=1.3))
    j, a = o['jacket'], o['accent']
    s.add(body, j, rough=.55, mat=RIPSTOP)
    s.mark()
    s.layer(lambda p: np.full(len(p), -.2, np.float32), lambda p: .0050 + fall(p), j, RIPSTOP, .55)
    # Shoulder yoke, side panels
    yoke = lambda p: np.where(p[:, 2] > -.4, 1.015 + .35 * np.abs(p[:, 0]) * (p[:, 2] > 0) - p[:, 1], .2)
    s.layer(yoke, lambda p: .0088 + fall(p), a, RIPSTOP, .5, .003)
    stitches(s, lambda p: -yoke(p), .006)
    s.layer(lambda p: .124 * W + body.B - np.abs(p[:, 0]), lambda p: .0080 + fall(p), '#23262d', RIPSTOP, .5, .003)
    # Zip
    s.layer(lambda p: np.where(p[:, 2] > 0, np.abs(p[:, 0]) - .012, .2), lambda p: .0105 + fall(p), '#1b1d22', RIPSTOP, .5, .002)
    s.layer(lambda p: np.where(p[:, 2] > 0, np.abs(p[:, 0]) - .0036, .2), lambda p: .0125 + .0010 * np.sign(np.sin(p[:, 1] * 1100)), '#9aa0a8', METAL, .3, .001)
    q, nn = body.front(0, 1.030, .016)
    s.add(box(q + (0, -.012, .002), (.0045, .013, .0018), .0015), '#c8ccd2', 0, .25, METAL)
    # Straps over the chest, with a buckle
    for sx in (1, -1):
        st = lambda p, sx=sx: np.where(p[:, 2] > -.4, np.abs(p[:, 0] - sx * (.082 * W + .10 * (p[:, 1] - .85))) - .0125, .2)
        s.layer(st, lambda p: .0128 + fall(p), '#2b2f37', RIPSTOP, .6, .002)
        q, nn = body.front(sx * (.082 * W + .008), .930, .019)
        s.add(shell(box(q, (.0165, .0125, .003), .002, rot(0, sx * 18)), .0016), '#b8bcc4', 0, .25, METAL)
    # Neck ring
    ring = lambda p: p[:, 1] + .20 * p[:, 2] - 1.118
    s.add(lambda p: np.maximum(np.abs(around(p, z=-.004)[1] - R - .012) - .010, np.abs(ring(p)) - .013) - .003, '#c3c7cd', .001, .28, METAL)
    s.add(lambda p: np.hypot(around(p, z=-.004)[1] - R - .012, ring(p) - .016) - .0062, a, 0, .4, RIPSTOP)
    for k in range(10):
        t = 2 * np.pi * k / 10 + .3
        rr = R + .0250
        s.add(ell((rr * np.sin(t), 1.118 - .20 * rr * np.cos(t), -.004 + rr * np.cos(t)), (.0040,) * 3), '#7a7f88', 0, .3, METAL)
    # A patch: a ringed planet
    x, y = .072 * W, .962
    disc = lambda p: np.where(p[:, 2] > 0, np.hypot(p[:, 0] - x, p[:, 1] - y) - .024, .2)
    s.layer(disc, lambda p: .0165 + fall(p), '#0e1a3a', CLOTH, .8, .0015)
    s.paint(lambda p: (np.abs(np.hypot(p[:, 0] - x, p[:, 1] - y) - .0225) < .0016) * (p[:, 2] > .05), o['accent'])
    s.paint(lambda p: (np.hypot(p[:, 0] - x, p[:, 1] - y) < .0105) * (p[:, 2] > .05), '#e8b23a')
    s.paint(lambda p: (np.abs(np.hypot((p[:, 0] - x) * .92 + (p[:, 1] - y) * .4, ((p[:, 1] - y) * .92 - (p[:, 0] - x) * .4) * 3.4) - .0185) < .0022) * (p[:, 2] > .05), '#efe9dd')
    legs(s, o)
    return s


def legs(s, o):
    """Only ever seen on the way down the trapdoor."""
    s.add(mirror(chain([(.085, .52, .02), (.11, .50, .30), (.11, .10, .33)], [.082, .066, .05])), o.get('trousers', o['jacket']), .04, .85, TWEED)
    s.add(mirror(ell((.11, .055, .37), (.05, .05, .10))), '#17110e', .01, .3, LEATHER)


def suit(o):
    """Shirt, perhaps a waistcoat, jacket with lapels."""
    body = Body(o)
    W, R = body.W, body.R
    j, jm = o['jacket'], o.get('cloth', TWEED)
    bot, top = o.get('vee', .80), 1.118
    hw = o.get('gap', .070) * W
    waist = o.get('waistcoat')
    s = Sculpt()
    half = lambda y: np.clip((y - bot) / (top - bot), 0, 1) ** .85 * hw
    open_ = lambda p: np.where(p[:, 2] > -.02, (np.abs(p[:, 0]) - half(p[:, 1])) * .93 * np.where(p[:, 1] > bot, 1, 1), .2)
    o = dict(o, pins=[(0.012, bot - .02)])
    fall = loose(body, o, open_)
    s.add(body, o['shirt'], rough=.8, mat=o.get('shirtcloth', CLOTH))
    s.mark()
    if waist:
        vb = o.get('vest', bot + .06)
        vest = lambda p: np.where(p[:, 2] > -.02, (np.clip((p[:, 1] - vb) / (top - vb), 0, 1) ** .8 * hw * 1.05 - np.abs(p[:, 0])) * .93, .2)
        s.layer(vest, lambda p: .0042 + .0018 * smooth(-.004, .004, .009 - p[:, 0]), waist, o.get('waistcloth', SILK), .5)
    else:
        # Placket and a few small buttons of the shirt
        s.layer(lambda p: np.where(p[:, 2] > 0, np.abs(p[:, 0]) - .013, .2), .0018, o['shirt'], o.get('shirtcloth', CLOTH), .8, .001)
    if o.get('tie'): tie(s, body, o, bot)
    # The jacket: left over right, with an edge one can see
    t = lambda p: .0062 + fall(p) + .0030 * smooth(-.09, -.02, p[:, 0]) * smooth(.12, .05, p[:, 0]) * (p[:, 2] > 0)
    front = lambda p: np.where((p[:, 2] > 0) & (p[:, 1] < bot + .01), .014 - p[:, 0], -.2)       # the under side ends here
    s.layer(lambda p: np.maximum(open_(p) * -1, -9), lambda p: .0058 + fall(p), j, jm, .88, .003)
    s.layer(lambda p: np.maximum(-open_(p), np.where(p[:, 2] > 0, p[:, 0] - .016 - .22 * np.maximum(0, .70 - p[:, 1]), .2)), lambda p: .0092 + fall(p) * smooth(.0, -.05, p[:, 0]), j, jm, .88, .003)
    # Darts, side seams, yoke
    away = lambda p: np.where(p[:, 2] > 0, 0, 1)
    groove(s, lambda p: np.where((p[:, 2] > .02) & (p[:, 1] < .95), np.abs(np.abs(p[:, 0]) - (.088 * W + .10 * (p[:, 1] - .80) ** 2 * 3)), 1))
    groove(s, lambda p: np.abs(p[:, 2] + .012 - .03 * (p[:, 1] < 0)) + 9 * (np.abs(p[:, 0]) < .09) + 9 * (p[:, 1] > .93))
    groove(s, lambda p: np.where(p[:, 2] < -.03, np.abs(p[:, 0]), 1))
    lap = o.get('lapel', j)
    if lap:
        lm = SILK if o.get('satin') else jm
        lr = .34 if o.get('satin') else .85
        big = o.get('wide', 1.0)
        peak = o.get('peak', False)
        ys = np.linspace(bot + .004, 1.045, 7)
        inner = [(float(half(y)) - .002, y) for y in ys]
        out = np.array([(.006, bot + .002), (.045, bot + .062), (.078, bot + .118), (.098, .972 + (.020 if peak else 0))]) * [W * big, 1]
        notch = (.071 * W * big, .992)
        leaf = poly(inner + [(notch[0] - .012, 1.028), notch] + [tuple(q) for q in out[::-1]])
        fold_ = lambda p: np.abs(np.abs(p[:, 0]) - half(p[:, 1]))
        s.layer(lambda p: np.where(p[:, 2] > 0, leaf(p), .2), lambda p: .0160 + .0060 * np.exp(-(fold_(p) / .012) ** 2) - .16 * np.minimum(0, leaf(p) + .016) * 0 + fall(p) * .7, lap, lm, lr, .0022)
        up = poly([(.004, 1.150), (float(half(1.10)) - .004, 1.105), (float(half(1.03)) + .000, 1.030), (notch[0] - .008, 1.004), (notch[0] + .018 * W, 1.018), (.105 * W, 1.062), (.100 * W, 1.105), (.07, 1.150)])
        s.layer(lambda p: np.maximum(np.where(p[:, 2] > -.005, up(p), .2), p[:, 1] - (1.075 if o.get('roll') else 2)), lambda p: .0185 + .004 * np.exp(-(fold_(p) / .012) ** 2), lap, lm, lr, .0022)
        ring = lambda p: np.maximum.reduce([np.abs(around(p, z=-.008)[1] - R - .016 - (1.118 - p[:, 1]) * .62) * .85 - .0030, p[:, 1] - 1.122, 1.070 - p[:, 1], p[:, 2] - .012])
        if not o.get('roll'): s.add(ring, lap, .003, lr, lm)
        # Buttonhole on the left lapel
        s.bump(lambda p: .0008 * (np.linalg.norm((p[:, :2] - (.080 * W * big, .958)) @ np.array([[.9, .43], [-.43, .9]]) * (1, 4.5), axis=1) < .0085) * (p[:, 2] > 0))
    if o.get('double'):
        groove(s, lambda p: np.where((p[:, 2] > 0) & (p[:, 1] < bot + .02), np.abs(p[:, 0] + .052 * W), 1), .0022, .0030)
        for sx in (-.074 * W, .040 * W):
            for i in range(3):
                q, nn = body.front(sx, bot + .020 - i * .066, .0145)
                button(s, q, .0105, GOLD, nn, METAL)
    n = o.get('buttons', 2)
    where = lambda x, y, off: body.front(x, y, off)
    bc = o.get('button')
    for i in range(n):
        q, nn = where(.002, bot - .022 - i * .072, .0105)
        button(s, q, .0100, bc or '#2a2019', nn, METAL if bc in (GOLD, '#c9a45a') else None)
    if waist:
        for i in range(4):
            y = vb - .012 - i * .036
            if y < bot - .02: break
            q, nn = where(.0, y, .0065)
            button(s, q, .0068, bc or '#2a2019', nn, METAL if bc in (GOLD, '#c9a45a') else None)
    # Breast pocket, and what peeps out of it
    x, y = .106 * W, .950
    welt = poly([(x - .030, y - .010), (x - .028, y + .003), (x + .028, y + .011), (x + .027, y - .002)], False)
    if o.get('square'):
        hank = poly([(x - .022, y), (x - .021, y + .020), (x - .012, y + .034), (x - .004, y + .018), (x + .006, y + .040), (x + .013, y + .021), (x + .021, y + .031), (x + .023, y + .006)], False)
        s.layer(lambda p: np.where(p[:, 2] > 0, hank(p), .2), lambda p: .0215 + .0022 * np.sin((p[:, 0] - x) * 330 + (p[:, 1] - y) * 60), o['square'], SILK, .45, .002)
    s.layer(lambda p: np.where(p[:, 2] > 0, welt(p), .2), lambda p: .0165 + fall(p) * .5, j, jm, .88, .0016)
    for sx in (1, -1):                                                                           # hip pockets
        flap = poly([(sx * .070 * W, .700), (sx * .150 * W, .712), (sx * .153 * W, .668), (sx * .073 * W, .656)], False)
        s.layer(lambda p, f=flap: np.where(p[:, 2] > 0, f(p), .2), lambda p: .0145 + fall(p), j, jm, .88, .002)
    if o.get('collar', True): collar(s, o, R, o['shirt'], o.get('shirtcloth', CLOTH))
    if o.get('roll'): roll(s, o, R)
    if o.get('bow'): bow(s, body, o)
    if o.get('chain'):
        pts = []
        for k in np.linspace(0, 1, 9):
            q, nn = body.front(.006 + k * .098 * W, .752 - .040 * np.sin(np.pi * k), .0125)
            pts.append(q)
        links(s, pts)
    legs(s, o)
    return s


def dress(o):
    """One soft piece without a front: gown, jersey."""
    body = Body(o)
    s = Sculpt()
    fall = loose(body, dict(o, shut=True))
    j, jm = o['jacket'], o.get('cloth', VELVET)
    s.add(body, j, rough=.7, mat=jm)
    s.mark()
    s.layer(lambda p: np.full(len(p), -.2, np.float32), lambda p: .0045 + fall(p), j, jm, o.get('gloss', .75))
    W = body.W
    if o.get('drape'):
        # A cowl of loose cloth from shoulder to shoulder
        for y, h, k in ((1.040, .010, 1.6), (1.006, .012, 2.0), (.966, .012, 2.6), (.920, .010, 3.4)):
            arc = lambda p, y=y, k=k: p[:, 1] - y - k * p[:, 0] ** 2 / W + .004 * np.sin(p[:, 0] * 40 + y * 90)
            # Steep below, soft above, as cloth hangs
            s.bump(lambda p, a=arc, h=h: h * np.exp(-(a(p) / np.where(a(p) < 0, .007, .020)) ** 2) * (p[:, 2] > -.02) * smooth(.24 * W, .15 * W, np.abs(p[:, 0])))
    if o.get('roll') and o.get('neck', True): roll(s, o, body.R)
    if o.get('trim'): s.add(lambda p: np.hypot(around(p, z=.004)[1] - body.R - .004 - .010 * np.sin(6.2832 * p[:, 0]) * 0, p[:, 1] + .16 * p[:, 2] - 1.106) - .0068, o['trim'], .002, .5, SILK)
    if o.get('paint'): o['paint'](s, body)
    if o.get('brooch'):
        q, nn = body.front(-.120 * W, 1.026, .012)
        s.add(ell(q, (.019, .023, .008)), GOLD, 0, .22, METAL)
        s.add(ell(q + nn * .004, (.0135, .017, .009)), o['brooch'], 0, .06, HARD)
        for a in range(12):
            t = a * np.pi / 6
            s.add(ell(q + (.0185 * np.cos(t), .0225 * np.sin(t), .003), (.0034,) * 3), '#efe9dd', 0, .12, HARD)
    if o.get('pearls'):
        for row, (rx, y0, n, r) in enumerate(((.122, 1.062, 30, .0092), (.140, 1.030, 36, .0098))):
            for k in range(n):
                a = 2 * np.pi * k / n
                x, y = rx * np.sin(a) * 1.02, y0 - .026 * np.cos(a) - .010 * row * np.cos(a)
                if np.cos(a) < -.2: continue
                q, nn = body.front(x, y, .014 + r * .6) if np.cos(a) > .15 else (np.array([x, y + .02, .02 + .10 * np.cos(a)]), None)
                s.add(ell(q, (r,) * 3), o['pearls'], 0, .10, HARD)
    legs(s, o)
    return s


def waistcoat(o):
    """Shirtsleeves and a waistcoat: loose cotton with something tight over it."""
    body = Body(o)
    W, R = body.W, body.R
    s = Sculpt()
    bot, top = o.get('vee', .93), 1.105
    side = lambda y: (.118 + .040 * smooth(.92, .78, y) + .3 * smooth(.80, .72, y)) * W + body.B
    vest = lambda p: np.where(p[:, 2] > -.02, np.maximum(np.clip((p[:, 1] - bot) / (top - bot), 0, 1) ** .8 * .062 * W - np.abs(p[:, 0]), np.abs(p[:, 0]) - side(p[:, 1])),
                              np.maximum(np.abs(p[:, 0]) - side(p[:, 1]) - .01, p[:, 1] - 1.075)) * .93
    free = loose(body, dict(o, shut=True, full=o.get('full', 1.0) * 1.5, reach=.016), lambda p: vest(p))
    # Whatever is under the waistcoat is held flat by it, front and back.
    fall = lambda p: free(p) * smooth(-.004, .012, vest(p))
    c = o.get('shirtcloth', CLOTH)
    s.add(body, o['shirt'], rough=.8, mat=c)
    s.mark()
    s.layer(lambda p: np.full(len(p), -.2, np.float32), lambda p: .0022 + fall(p), o['shirt'], c, .82)
    s.layer(lambda p: np.where(p[:, 2] > 0, np.abs(p[:, 0]) - .014, .2), .0046, o['shirt'], c, .82, .001)
    if o.get('tie'): tie(s, body, o, bot)
    ripple = folds(body, (-.3, .5, -.32), (.3, 1.2, .36), lambda p: np.stack([np.full(len(p), .012), np.full(len(p), .022) + .02 * np.exp(-((p[:, 1] - .79) / .05) ** 2)], 1),
                   lambda p: ((vest(p) < -.012) & (np.abs(p[:, 0]) > .012) & (p[:, 1] > .58)).astype(np.float32), reach=.024, most=.007, seed=9, size=.0055, steps=110)
    vm = o.get('waistcloth', HERRING)
    s.layer(vest, lambda p: .0082 + ripple(p) + .0026 * smooth(-.05, -.01, p[:, 0]) * (p[:, 0] < .013) * (p[:, 2] > 0), o['waistcoat'], vm, .82, .0026)
    stitches(s, lambda p: -vest(p), .0055)
    groove(s, lambda p: np.where((p[:, 2] > .02) & (p[:, 1] < .92), np.abs(np.abs(p[:, 0]) - .078 * W), 1))
    for sx in (1, -1):
        for y in (.845, .725):
            w = poly([(sx * .050 * W, y), (sx * .102 * W, y + .008), (sx * .102 * W, y - .004), (sx * .050 * W, y - .012)], False)
            s.layer(lambda p, w=w: np.where(p[:, 2] > 0, w(p), .2), lambda p: .0108 + ripple(p), o['waistcoat'], vm, .82, .0014)
    bc = o.get('button', GOLD)
    for i in range(o.get('buttons', 5)):
        q, nn = body.front(.0, bot - .018 - i * .043, .0110)
        button(s, q, .0078, bc, nn, METAL if bc == GOLD else None)
    collar(s, o, R, o['shirt'], c)
    if o.get('bow'): bow(s, body, o)
    if o.get('chain'):
        pts = [body.front(.004 + k * .078 * W, .845 - .028 * np.sin(np.pi * k), .0135)[0] for k in np.linspace(0, 1, 9)]
        links(s, pts, .0026)
    if o.get('tag'):
        q, nn = body.front(-.086 * W, .985, .0105)
        s.add(box(q, (.021, .0075, .0016), .0012, rot(0, float(np.degrees(np.arctan2(nn[0], nn[2]))))), GOLD, 0, .25, METAL)
    legs(s, o)
    return s


# ---------------------------------------------------------------- sleeves

def sleeve(o, upper):
    s = Sculpt()
    j, jm, W = o.get('sleeve', o['jacket']), o.get('sleevecloth', o.get('cloth', TWEED)), o.get('arm', 1.0)
    full, reach = o.get('full', 1.0), o.get('sreach', .017)
    if upper:
        if o.get('accent') and not o.get('patch'):
            o = dict(o, patch=lambda s, W: s.paint(lambda p: smooth(.002, -.002, np.abs(p[:, 1] + .050) - .013), o['accent']))
        L = .27
        base = chain([(0, 0, 0), (0, -L * .45, 0), (0, -L, 0)], [.0655 * W, .0565 * W, .0485 * W])
        # Most of the spare cloth gathers above the elbow.
        f = folds(base, (-.13, -.36, -.13), (.13, .10, .13), lambda p: np.stack([np.full(len(p), .04), .035 + .080 * smooth(-.13, -.25, p[:, 1])], 1) * full,
                  lambda p: ((p[:, 1] < -.012) & (p[:, 1] > -L + .006)).astype(np.float32), reach=reach, most=.012, seed=o.get('seed', 3) + 11)
        s.add(base, j, rough=.88, mat=jm)
        s.bump(f)
        groove(s, lambda p: np.where(p[:, 2] < 0, np.abs(p[:, 0]), 1), .0016, .0010)
        if o.get('garter'):
            s.add(lambda p: np.hypot(around(p)[1] - .0555 * W - .004, (p[:, 1] + .155) * .42) - .0042, o['garter'], .001, .5, SILK)
        if o.get('patch'): o['patch'](s, W)
    else:
        L = .25
        r = [.0485 * W, .0475 * W, .0400 * W]
        base = chain([(0, 0, 0), (0, -L * .5, 0), (0, -L + .016, 0)], r)
        f = folds(base, (-.11, -.31, -.11), (.11, .09, .11), lambda p: np.stack([np.full(len(p), .04), .040 + .075 * smooth(-.09, -.01, p[:, 1]) + .050 * smooth(-.17, -.23, p[:, 1])], 1) * full,
                  lambda p: ((p[:, 1] < .02) & (p[:, 1] > -L + .034)).astype(np.float32), reach=reach, most=.011, seed=o.get('seed', 3) + 17)
        end = o.get('end', 'cuffs')
        s.add(base, j, rough=.88, mat=jm)
        s.bump(f)
        groove(s, lambda p: np.where(p[:, 2] < 0, np.abs(p[:, 0]), 1), .0016, .0010)
        w = r[2]
        if end == 'cuffs':
            tube = lambda p: np.maximum(np.abs(around(p)[1] - w - .0035 - .10 * np.maximum(0, -p[:, 1] - L + .05)) - .0035, np.abs(p[:, 1] + L - .016) - .020)
            s.add(tube, j, .006, .88, jm)
            for i in range(3):
                button(s, ((w + .0085) * .80, -L + .010 + i * .0135, -(w + .0085) * .60), .0056, o.get('cuffbutton', '#2a2019'), (.8, 0, -.6))
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w + .0018) - .0024, np.abs(p[:, 1] + L + .001) - .013) - .0008, o['shirt'], 0, .8, o.get('shirtcloth', CLOTH))
            s.add(ell((w + .0020, -L - .006, 0), (.0038, .0055, .0055)), GOLD, 0, .2, METAL)
        elif end == 'shirt':
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w - .0022) - .0026, np.abs(p[:, 1] + L + .004) - .020) - .001, j, .003, .8, jm)
            stitches(s, lambda p: np.where(around(p)[1] > w, np.minimum(p[:, 1] + L + .025, -p[:, 1] - L + .017), 9), .0045)
            s.add(ell((w + .0060, -L - .006, 0), (.0038, .0060, .0060)), GOLD, 0, .2, METAL)
        elif end == 'rib':
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w - .0030) - .0045, np.abs(p[:, 1] + L - .002) - .026) - .0015, o.get('roll') or j, .006, .9, RIB)
        elif end == 'strap':
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w - .0050 - .05 * np.maximum(0, -p[:, 1] - L + .05)) - .0035, np.abs(p[:, 1] + L - .008) - .030), j, .006, .88, jm)
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w - .0105) - .0022, np.abs(p[:, 1] + L - .012) - .0085) - .0006, o.get('strap', j), .001, .6, LEATHER)
            s.add(shell(box((w * .86 + .0095, -L + .012, .030), (.002, .0115, .0105), .001, rot(0, 40)), .0014), '#8a7a58', 0, .3, METAL)
        elif end == 'ring':
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w - .0045) - .0050, np.abs(p[:, 1] + L - .002) - .012) - .0015, '#c3c7cd', .001, .28, METAL)
            s.add(lambda p: np.hypot(around(p)[1] - w - .0045, p[:, 1] + L - .020) - .0065, o['accent'], .002, .5, RIPSTOP)
        elif end == 'gold':
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w - .0050) - .0035, np.abs(p[:, 1] + L - .020) - .034), j, .004, .88, jm)
            for i in range(o.get('stripes', 4)):
                s.add(lambda p, y=-L + .004 + i * .0125: np.maximum(np.abs(around(p)[1] - w - .0088) - .0014, np.abs(p[:, 1] - y) - .0040) - .0005, '#c99b3a', 0, .35, METAL)
            s.add(lambda p: np.maximum(np.abs(around(p)[1] - w + .0010) - .0022, np.abs(p[:, 1] + L + .008) - .012) - .0008, o['shirt'], 0, .8, CLOTH)
        # What is inside: the wrist
        s.add(cap((0, -L + .01, 0), (0, -L - .03, 0), .0275 * o.get('fw', 1) ** .5, .026 * o.get('fw', 1) ** .5), o['hand'], 0, .6, o['handmat'])
    return s


# ---------------------------------------------------------------- hands

def hand(o, pose):
    """Left hand, fingers along -Y, palm facing +Z, thumb towards +X."""
    s = Sculpt()
    c, m, F, w = o['hand'], o['handmat'], o.get('finger', 1.0), o.get('fw', 1.0)
    pad = o.get('pads')
    skin = m if m % 10 == SKIN else PAD
    # The bones of the palm: a slab that is arched across, a heel, the ball of the thumb.
    s.add(squash(ell((0, -.040, -.001), (.0385 * w, .047, .0165)), (0, -.04, 0), (1, 1, 1)), c, rough=.62, mat=m)
    s.add(cap((0, .016, 0), (0, -.022, -.001), .0245 * w ** .5, .0235 * w ** .5), c, .016, .62, m)
    s.add(cap((.014 * w, -.018, .006), (.027 * w, -.046, .008), .0165 * w, .0125 * w), c, .012, .62, m)
    s.add(cap((-.020 * w, -.018, .005), (-.024 * w, -.054, .004), .0135 * w, .0115 * w), c, .012, .62, m)
    curls = {'rest': ((9, 20, 14), (6, 16, 12), (11, 24, 17)), 'hold': ((2, 9, 12),) * 3, 'fist': ((73, 88, 58), (77, 90, 62), (80, 92, 62)),
             'cup': ((14, 24, 18), (17, 27, 20), (22, 31, 22)), 'pinch': ((21, 30, 20), (24, 33, 22), (30, 38, 26))}[pose]
    xs = [x * (.72 + .28 * w) for x in (.027, 0, -.027)]
    size = (1.0, 1.06, .93)
    marks, nails = [], []
    for x, curl, z in zip(xs, curls, size):
        base = np.array([x, -.070 - (.004 if x == 0 else 0), -.002], np.float32)
        ang, pts, ways = 0, [base], []
        for seg, a in zip((.031, .0235, .0185), curl):
            ang += a
            r = np.radians(ang)
            d = np.array([x * (-.13 if pose in ('cup', 'pinch') else .09) / .031 * seg, -np.cos(r) * seg, np.sin(r) * seg]) * F * z
            pts.append(pts[-1] + d)
            ways.append(d / np.linalg.norm(d))
        r0 = np.array([.0130, .0117, .0106, .0086]) * w
        # Knuckles stand out, bones between them are slimmer.
        s.add(ell(base + (0, .006, -.0065), (.0118 * w, .0135, .0098 * w)), c, .010, .62, m)
        s.add(cap((x * .45, -.012, -.0125), base + (0, .010, -.0110), .0032, .0040), c, .009, .62, m)
        for i in range(3):
            a, b = pts[i], pts[i + 1]
            mid = a * .5 + b * .5
            s.add(chain([a, mid, b], [r0[i], (r0[i] + r0[i + 1]) / 2 * .925, r0[i + 1]]), c, .005 if i == 0 else .0022, .62, m)
            up = np.array([0, -ways[i][2], ways[i][1]]) * -1                  # out of the back of the finger
            up = -np.array([0, ways[i][2], -ways[i][1]]) if up[2] > 0 and pose != 'fist' else up
            back = np.cross(ways[i], (1, 0, 0))
            back = back / np.linalg.norm(back)
            if back @ np.array([0, ways[i][2], -1 - ways[i][1] * 0]) < 0: back = -back
            if i: marks.append((a, ways[i], back, r0[i]))
            if i == 2: nails.append((b, ways[i], back, r0[3]))
            # Soft side
            s.add(ell(mid - back * r0[i] * .38, (r0[i] * .86, r0[i] * 1.05 if abs(ways[i][1]) > .5 else r0[i] * .8, r0[i] * .80)), c, .004, .62, m)
        if o.get('round'): s.add(ell(pts[-1], (.0140 * w, .0145 * w, .0100 * w)), c, .006, .5, m)
    t0 = np.array([.026 * w, -.026, .006])
    t1, t2 = t0 + (.026, -.020, .010), t0 + ((.036, -.046, .018) if pose != 'fist' else (.010, -.042, .034))
    if pose == 'hold': t1, t2 = t0 + (.014, -.018, .043), t0 + (-.008, -.056, .047)
    if pose == 'fist': t1 = t0 + (.020, -.020, .022)
    if pose == 'cup': t1, t2 = t0 + (.019, -.028, .008), t0 + (.017, -.058, .015)
    if pose == 'pinch': t1, t2 = t0 + (.021, -.024, .016), t0 + (.010, -.052, .028)
    t1, t2 = np.array(t1), np.array(t2)
    s.add(cap(t0, t1, .0165 * w, .0128 * w), c, .012, .62, m)
    s.add(chain([t1, (t1 + t2) / 2, t2], [.0128 * w, .0116 * w, .0094 * w]), c, .003, .62, m)
    d = (t2 - t1) / np.linalg.norm(t2 - t1)
    back = np.cross(d, (0, .3, 1.0) if pose != 'fist' else (-1, 0, .2))
    back = back / np.linalg.norm(back)
    if back[2] > 0 and pose != 'fist': back = -back
    marks.append((t1, d, back, .0122 * w))
    nails.append((t2, d, back, .0092 * w))
    if o.get('web'):
        for a, b in ((0, 1), (1, 2)):
            x0, x1 = xs[a], xs[b]
            s.add(lambda p, x0=x0, x1=x1: np.maximum.reduce([np.abs(p[:, 2] - .004 - .25 * np.maximum(0, -p[:, 1] - .07)) - .0022, x1 - p[:, 0], p[:, 0] - x0, -p[:, 1] - .096 + 38 * (p[:, 0] - (x0 + x1) / 2) ** 2 * -1]) if pose != 'fist' else np.full(len(p), 1.), c, .006, .5, m)

    def lines(p):
        # Creases where fingers bend
        out = np.zeros(len(p), np.float32)
        for a, way, back, r in marks:
            q = p - a.astype(np.float32)
            near = np.linalg.norm(q, axis=1) < r * 1.9
            if not near.any(): continue
            q = q[near]
            t, h = q @ way, q @ back
            d = np.zeros(len(q))
            for k, (o_, g) in enumerate(((-.0036, .6), (0, 1), (.0036, .6))): d += g * np.exp(-((t - o_ - .06 * (h > 0) * 0) / .00095) ** 2) * (h > r * .35)
            d += .9 * np.exp(-(t / .0011) ** 2) * (h < -r * .2)
            out[near] -= d * .00075
        return out
    if m != FUR: s.bump(lines)
    # The palm: its own lines, and pads for those who walk on them
    if m != FUR:
        s.bump(lambda p: -.0009 * (np.exp(-((p[:, 1] + .050 + 5 * (p[:, 0] - .01) ** 2) / .0012) ** 2) + np.exp(-((p[:, 1] + .036 + .35 * p[:, 0]) / .0012) ** 2)) * (p[:, 2] > .006) * (np.abs(p[:, 0]) < .028))
    if pad:
        s.add(squash(ell((0, -.046, .0145), (.0235 * w, .0150, .0070)), (0, -.046, .0145), (1, 1, 1)), pad, .002, .55, PAD)
        for (q, way, back, r) in nails: s.add(ell(q - way * .003 - back * r * .62, (r * .78, r * .95, r * .52)), pad, .0015, .55, PAD)
    claw, nail = o.get('claw'), o.get('nail')
    for q, way, back, r in nails:
        side = np.cross(way, back)
        Rm = np.stack([side, way, back], 1).astype(np.float32)
        q = q.astype(np.float32)
        if claw:
            L = o.get('clawlong', .015)
            tip = q + way * (r * .7 + L) - back * r * .35
            s.add(chain([q + way * r * .35 + back * r * .30, q + way * (r * .7 + L * .45) + back * r * .22, tip], [r * .50, r * .36, .0010]), claw, .0006, .28, HARD)
        elif nail:
            at = q + back * r * .60 - way * r * .15
            plate = lambda p, at=at, Rm=Rm, r=r: ell((0, 0, 0), (r * .66, r * .92, r * .42))((p - at) @ Rm)
            s.cut(lambda p, at=at, Rm=Rm, r=r: ell((0, 0, 0), (r * .74, r * 1.0, r * .40))((p - at) @ Rm), k=.0008)
            s.add(plate, nail, 0, .22, HARD)
    if o.get('ring') and pose:
        x = xs[2]
        q = np.array([x, -.0865, .0005 if pose != 'fist' else .004])
        s.add(torus(q, .0128 * w, .0026, rot(10 if pose != 'fist' else 60)), GOLD, 0, .2, METAL)
        up = q + (0, .001, -.0150 * w) if pose != 'fist' else q + (0, -.0120, -.0085)
        s.add(ell(up, (.0068, .0075, .0048)), GOLD, .001, .2, METAL)
        s.add(ell(up + ((0, 0, -.0028) if pose != 'fist' else (0, -.002, -.002)), (.0050, .0056, .0042)), o['ring'] if isinstance(o['ring'], str) else '#7a1020', 0, .05, HARD)
    return s
