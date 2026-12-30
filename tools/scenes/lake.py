"""An open lodge on the shore of a mountain lake. python lake.py TEXTURES OUT [preview|export]"""
import math

from kit import *
from fixtures import pub_shade
from land import noise, ridged, ring, smooth, worn

W, D, H = 4.3, 3.9, 3.2
WATER = -1.05

wood = mat('l_wood', 'wood', (1.5, 1.25, 1.02))
trim = mat('l_trim', 'wood', (1.0, .80, .66), 1.1)
deck = mat('l_deck', 'floor', (1.5, 1.36, 1.22))
logs = mat('l_log', 'wood', (2.0, 1.58, 1.2), 1.15, scale=1.3)
bark = mat('l_bark', 'log', (.50, .42, .36), 1.1)
stone = mat('l_stone', 'rock', (.95, .93, .90), scale=1.4)
iron = mat('l_iron', 'steel', (.16, .15, .145), 1.15, scale=2)
brass = mat('l_brass', tint=(.62, .43, .17), rough=.28, metal=1)
rug = mat('l_rug', 'carpet', (.95, .60, .46), scale=1.7)
wool = mat('l_wool', 'felt', (.85, .80, .70), scale=2)
red = mat('l_red', 'felt', (.50, .035, .03), scale=2)
navy = mat('l_navy', 'felt', (.04, .07, .14), scale=2)
snow = mat('l_snow', tint=(.80, .84, .90), rough=.6)
black = mat('l_soot', tint=(.012, .011, .010), rough=.6)
paper = mat('l_paper', tint=(.70, .62, .46), rough=.9)
clear = mat('l_glass', tint=(.4, .42, .42), rough=.05, glass=.92)
glow = mat('l_glow', tint=(1, .8, .5), glow=(7, 3.5, 1.1))
bulbs = mat('l_bulb', tint=(1, .8, .5), glow=(8, 4.4, 1.6))
ember = mat('ember', tint=(.02, .01, .01), rough=1, glow=(2.6, .6, .08), shader='flicker', Power=5.0)
flame = mat('flame', tint=(0, 0, 0), glow=(3, 1, .2), glass=.6, shader='fire', Power=5.0)
hill = mat('mountain', tint=(.13, .115, .10), rough=.9, shader='mountain', Snowline=34.0)
lake = mat('water', tint=(.01, .035, .045), rough=.05, shader='water')
pine = mat('pine', tint=(.02, .05, .025), rough=.85, shader='pine')
books = [mat('b%d' % i, 'leather', hexa(c, 3), scale=2) for i, c in enumerate(['#8a3a28', '#3f6a55', '#48587f', '#a8843f', '#6b3350'])]

# ---------------------------------------------------------------- the land


def height(x, z):
    """Metres above the floor of the lodge."""
    wob = (noise(x / 60, z / 60, 40)[0] - .5) * 60 + (noise(x / 17, z / 17, 41)[0] - .5) * 12
    # Away from the shore, up is positive. The water begins just in front of the lodge.
    e = np.hypot((x + 14) / 205, (z + 214) / 212)
    d = (e - 1) * 208 + wob * smooth(6, 60, np.hypot(x, z))
    base = np.where(d < 0, WATER + d * .16, WATER + 1.45 * smooth(0, 9, d) + .045 * np.maximum(0, d - 6))
    base = np.maximum(base, WATER - 14)
    far = smooth(20, 330, d)
    ax, az = np.arctan2(x, -z), np.hypot(x, z)
    big = 150 * np.exp(-((ax + .16) / .30) ** 2) + 95 * np.exp(-((ax - .62) / .26) ** 2) + 75 * np.exp(-((ax + .95) / .30) ** 2) + 46
    wx, wz = x / 235 + (noise(x / 150, z / 150, 50)[0] - .5) * .5, z / 235 + (noise(x / 150, z / 150, 51)[0] - .5) * .5
    rock = ridged(wx, wz, 8, 60) * 1.15 + worn(x / 150, z / 150, 9, 70) * .42
    peak = smooth(110, 520, d) * (1 - .55 * smooth(620, 1150, d))
    top = far * 26 * worn(x / 70, z / 70, 8, 80) + peak * big * (.42 + 1.15 * rock)
    rough = smooth(1, 14, d) * (worn(x / 9, z / 9, 6, 90) - .6) * .9
    y = base + top + rough
    # Flat and lower under the lodge and along the way to it.
    near = smooth(5.2, 10.0, np.maximum(np.abs(x) * .95, np.abs(z - 1.0)))
    return y * near + np.minimum(y, -.42) * (1 - near)


x, z, f = ring(1.0, 1500, 620, 300, (0, -40), 2.6)
y = height(x, z)
with thing('mountain'): put(hill, np.stack([x, y, z], 1).tolist(), f.tolist(), [(0, 0)] * f.size)
x, z, f = ring(1.0, 460, 96, 24, (-14, -214))
with thing('water'): put(lake, np.stack([x, np.full_like(x, WATER), z], 1).tolist(), f.tolist(), [(0, 0)] * f.size)
# Stones along the water
for k in range(150):
    a = rng.uniform(-1, 1)
    px, pz = a * 26, rng.uniform(-9, 3)
    h = float(height(np.array([px]), np.array([pz]))[0])
    if abs(px) < 5.4 and pz > -5 or not WATER - .4 < h < WATER + .7: continue
    r = rng.uniform(.12, .55) * (1.6 if rng.random() < .1 else 1)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
    s = rng.random() * 90
    for v in bm.verts:
        n1 = float(noise(np.array([v.co.x * 1.6 + s]), np.array([v.co.y * 1.6 + v.co.z * 1.3]), 5)[0][0])
        v.co *= .72 + .5 * n1
        v.co = Vector((v.co.x * r * 1.25, v.co.y * r * .72, v.co.z * r))
    with thing('boulder'), at((px, h + r * .1, pz), (0, rng.uniform(0, 360), 0)): from_bm(bm, stone)


def tree(name, tall, seed):
    r2 = random.Random(seed)
    with thing(name):
        lathe(pine, [(.10 * tall / 6, -.4), (.085 * tall / 6, .6), (.012, tall)], segs=7)
        levels = int(tall * 3.6)
        for l in range(levels):
            t = l / levels
            y0 = .55 + (tall - .65) * t ** .92
            reach = (tall * .235) * (1 - t) ** .85 + .06
            n = max(5, int(12 - 6 * t))
            for b in range(n):
                a = 2 * math.pi * (b + r2.random() * .7) / n + l * 1.7
                L = reach * r2.uniform(.78, 1.12)
                wide = L * .30 + .05
                droop = r2.uniform(.20, .38) + .14 * (1 - t)
                vs = []
                for i, (q, w_) in enumerate(((.0, .25), (.35, .9), (.7, 1.0), (1.0, .12))):
                    c = Vector((math.sin(a), 0, math.cos(a))) * (L * q)
                    side = Vector((math.cos(a), 0, -math.sin(a))) * (wide * w_)
                    dy = y0 - droop * L * q * q + r2.uniform(-.02, .02)
                    vs += [(c + side * -1 + Vector((0, dy - .10 * w_ * L, 0)))[:], (c + Vector((0, dy + .03, 0)))[:], (c + side + Vector((0, dy - .10 * w_ * L, 0)))[:]]
                fs = []
                for i in range(3):
                    for j in range(2): fs += [[i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1][::-1]]
                put(pine, vs, fs + [q[::-1] for q in fs], [(0, 0)] * (len(fs) * 8))


trees = [('pine_a', 9.5, 1), ('pine_b', 7.0, 2), ('pine_c', 4.2, 3)]
for t in trees: tree(*t)
spots = {t[0]: [] for t in trees}
g = np.random.default_rng(5)
n = 26000
r = 7 + 520 * g.random(n) ** 1.5
a = g.random(n) * 2 * math.pi
px, pz = np.sin(a) * r, np.cos(a) * r - 30
py = height(px, pz)
slope = np.hypot(height(px + 1.5, pz) - py, height(px, pz + 1.5) - py) / 1.5
wood_ = noise(px / 42, pz / 42, 33)[0]
keep = (py > WATER + .75) & (py < 62 + 25 * wood_) & (slope < .95) & (wood_ + g.random(n) * .35 > .56) & ~((np.abs(px) < 6.5) & (pz > -9) & (pz < 7.5)) & ~((np.abs(px) < 3) & (pz > 4) & (pz < 26))
for i in np.flatnonzero(keep)[:3600]:
    k = trees[int(g.choice(3, p=[.45, .35, .20]))][0]
    spots[k].append([round(float(v), 2) for v in (px[i], py[i] - .1, pz[i], g.random() * 360, g.uniform(.7, 1.35) * (1 - .35 * max(0, (py[i] - 25) / 60)))])
for k, v in spots.items(): scatter.append(dict(object=k + '_001', places=v))
print('trees', sum(map(len, spots.values())))

# ---------------------------------------------------------------- the lodge
grid(deck, 1, 1, lambda u, v: ((u - .5) * 2 * W, 0, (.5 - v) * 2 * D))
box(trim, (2 * W + .16, .26, .10), (0, -.15, -D - .02), bevel=.01)
for s in (-1, 1): box(trim, (.10, .26, 2 * D), (s * (W + .02), -.15, 0), bevel=.01)
for x in np.linspace(-W + .1, W - .1, 6):
    for z in (-D + .15, -1.2, 1.4): lathe(bark, [(.12, -2.6), (.105, 0)], (x, -.02, z), segs=18)
# A landing stage out over the water, with a boat
for k in range(13): box(deck, (1.5, .045, .17), (0, -.16, -D - .16 - k * .182), (0, rng.uniform(-.7, .7), 0), bevel=.006)
for x in (-.70, .70):
    pipe(trim, [(x, -.24, -D), (x, -.24, -D - 2.5)], .05, 10)
    for z in (-1.3, -2.5): lathe(bark, [(.06, -2.6), (.055, .30), (.001, .31)], (x * 1.05, 0, -D + z), segs=14)
with thing('boat'), at((1.75, WATER + .02, -D - 1.8), (0, 12, 2)):
    def hull(k):
        def f(u, v):
            t = v * 2 - 1
            w = .56 * (1 - abs(t) ** 2.6) ** .75 * (1 if t < 0 else .98)
            a = (u - .5) * math.pi
            return (math.sin(a) * w * k, .36 - math.cos(a) * (.40 - .10 * t * t) * k + .16 * t ** 4, t * 1.75 * k)
        return f
    grid(wood, 20, 40, hull(1.0))
    grid(trim, 20, 40, hull(.955), flip=True)
    for z in (-.75, .1, .85): box(wood, (.96 - abs(z) * .22, .03, .22), (0, .30, z), bevel=.008)
    for s in (-1, 1): pipe(wood, [(s * .2, .40, -.95), (s * .32, .42, .95)], .016, 10)

logs_y = [.13 + i * .235 for i in range(int(H / .235) + 1)]


def log_wall(a, b, top, gaps=()):
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized()
    L = (b - a).length
    for i, y in enumerate(logs_y):
        if y > top: break
        runs, at_ = [], 0.0
        for lo, hi, y0, y1 in gaps:
            if y0 < y < y1: runs.append((at_, lo)); at_ = hi
        runs.append((at_, L))
        for lo, hi in runs:
            if hi - lo < .1: continue
            p, q = a + t * (lo - (.18 if lo == 0 else 0)), a + t * (hi + (.18 if hi == L else 0))
            pipe(logs, [(p + Vector((0, y, 0)))[:], (q + Vector((0, y, 0)))[:]], .128, 18)


# Behind the player: a wall of logs with the hearth and two windows. A short return on each side.
log_wall((-W, 0, D), (W, 0, D), H, gaps=[(.95, 2.15, .95, 2.05), (2 * W - 2.15, 2 * W - .95, .95, 2.05)])
log_wall((-W, .117, D), (-W, .117, D - 1.7), H)
log_wall((W, .117, D), (W, .117, D - 1.7), H)
for s in (-1, 1):
    c = s * (W - 1.55)
    with thing('window'), at((c, 1.5, D)):
        for x in (-.61, 0, .61): box(trim, (.07, 1.16, .30 if x else .06), (x, 0, 0), bevel=.008)
        for y in (-.56, .0, .56): box(trim, (1.28, .07, .30 if y else .06), (0, y, 0), bevel=.008)
        box(clear, (1.2, 1.1, .008), (0, 0, .02), bevel=0)
        box(trim, (1.44, .05, .36), (0, -.62, -.02), bevel=.008)
        box(snow, (1.30, .05, .16), (0, -.57, .16), bevel=.02, seg=3)
        for x in (-.72, .72): cushion(red, (.30, 1.36, .02), (x, -.04, -.17), (0, 180, 0), puff=.035)
for s in (-1, 1): box(trim, (.26, .30, 1.95), (s * W, .10, D - .85), bevel=.02, seg=3)
box(trim, (2 * W, .26, .26), (0, .0, D), bevel=.02, seg=3)
# Posts, rails and snow on them round the open sides
posts = [(-W, -D), (-W / 2.9, -D), (W / 2.9, -D), (W, -D), (-W, 0), (W, 0)]
for x, z in posts:
    lathe(logs, [(.125, 0), (.115, H + .1)], (x, 0, z), segs=24)
    lathe(iron, [(.135, .02), (.135, .10), (.12, .10)], (x, 0, z), segs=24)
    # Braces under the beams
    for s in (-1, 1):
        if abs(x + s * .7) < W + .1: pipe(trim, [(x, H - .75, z), (x + s * .62, H - .08, z)], .055, 10) if z == -D else None
    if abs(x) == W: pipe(trim, [(x, H - .75, z), (x, H - .08, z + (.62 if z < 0 else -.62))], .055, 10)
runs = [((-W, -D), (-W / 2.9, -D)), ((W / 2.9, -D), (W, -D)), ((-W, -D), (-W, 0)), ((W, -D), (W, 0)), ((-W, 0), (-W, D - 1.7)), ((W, 0), (W, D - 1.7))]
for (x0, z0), (x1, z1) in runs:
    pipe(trim, [(x0, .92, z0), (x1, .92, z1)], .055, 14)
    pipe(trim, [(x0, .20, z0), (x1, .20, z1)], .04, 12)
    L = math.hypot(x1 - x0, z1 - z0)
    yaw = math.degrees(math.atan2(x1 - x0, z1 - z0))
    m = int(L / .30)
    for k in range(1, m):
        t = k / m
        pipe(trim, [(x0 + (x1 - x0) * t, .20, z0 + (z1 - z0) * t), (x0 + (x1 - x0) * t, .90, z0 + (z1 - z0) * t)], .021, 10)
    with thing('snowcap'), at(((x0 + x1) / 2, .965, (z0 + z1) / 2), (0, yaw, 0)):
        grid(snow, 6, 40, lambda u, v: (math.sin((u - .5) * 2.6) * .062, math.cos((u - .5) * 2.6) * (.045 + .018 * math.sin(v * 31) * math.sin(v * 13 + 1)) - .012, (v - .5) * (L - .3)), flip=True)

# The roof: beams, purlins, boards and a ridge. Its eaves stand out over the rail.
for x in (-W, -W / 2.9, W / 2.9, W): pipe(logs, [(x, H, -D - .5), (x, H, D + .3)], .12, 18)
for z in (-D, 0, D): pipe(logs, [(-W - .5, H + .02, z), (W + .5, H + .02, z)], .13, 18)
RISE = 1.55
for z in np.linspace(-D - .35, D + .3, 9):
    for s in (-1, 1): pipe(trim, [(s * (W + .75), H - .06, z), (0, H + RISE, z)], .062, 12)
pipe(logs, [(0, H + RISE - .02, -D - .6), (0, H + RISE - .02, D + .4)], .11, 18)
for s in (-1, 1):
    a, b = Vector((s * (W + .85), H - .02, 0)), Vector((0, H + RISE + .10, 0))
    n = 26
    for k in range(n):
        p = a.lerp(b, (k + .5) / n)
        ang = math.degrees(math.atan2(b.y - a.y, -s * (b.x - a.x))) * s
        box(wood, ((b - a).length / n - .004, .025, 2 * D + 1.3), p[:], (0, 0, -ang), bevel=.003, along=2)
    grid(snow, 24, 24, lambda u, v: ((a.lerp(b, u)).x, a.lerp(b, u).y + .06 + .13 * min(1, 9 * min(u + .03, v, 1 - v)) + .02 * math.sin(v * 19 + u * 7), (v - .5) * (2 * D + 1.4)), flip=s < 0)
    # Icicles along the eaves
    with thing('icicles'):
        for k in range(46):
            zz = -D - .55 + k * (2 * D + 1.1) / 45
            l = rng.uniform(.05, .28)
            lathe(clear, [(.0005, -l), (.007, -l * .4), (.014, 0)], (s * (W + .84), H - .035, zz), segs=7)
# The gable over the hearth
for i in range(7):
    y = H + .2 + i * .22
    w = (W + .4) * (1 - (y - H) / RISE)
    if w > .2: pipe(logs, [(-w, y, D), (w, y, D)], .118, 16)

# The hearth: a chimney of round stones
with thing('stones'):
    for row in range(17):
        y = .10 + row * .21
        half, deep = (1.0, .56) if y < 1.25 else (max(.52, .92 - (y - 1.25) * .34), .40)
        x = -half
        while x < half:
            w = rng.uniform(.17, .34)
            cx = x + w / 2
            if not (abs(cx) < .52 and .12 < y < .92):
                bm = bmesh.new()
                bmesh.ops.create_cube(bm, size=1)
                bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
                sd = rng.random() * 99
                for v in bm.verts:
                    c = v.co * 2
                    c = Vector((c.x * math.sqrt(max(0, 1 - c.y * c.y / 3.1 - c.z * c.z / 3.1 + c.y * c.y * c.z * c.z / 9)), c.y * math.sqrt(max(0, 1 - c.x * c.x / 3.1 - c.z * c.z / 3.1 + c.x * c.x * c.z * c.z / 9)), c.z))
                    k = .97 + .10 * math.sin(c.x * 3 + sd) * math.sin(c.y * 4 + sd * 2)
                    v.co = Vector((c.x * w * .56 * k, c.y * .125 * k, c.z * deep * .5 * k))
                with at((cx, y, D - .13 - deep / 2), (0, 0, rng.uniform(-3, 3))): from_bm(bm, stone)
            x += w
box(black, (1.90, 1.9, .30), (0, .95, D - .22), bevel=0)
box(wood, (2.35, .10, .62), (0, 1.30, D - .44), bevel=.02, seg=3)
box(stone, (2.3, .06, 1.25), (0, .03, D - .72), bevel=.02)
with at((0, 0, D - .18), (0, 180, 0)):
    for x in (-.25, 0, .25): pipe(iron, [(x, .06, .44), (x, .17, .44), (x, .17, .14)], .011, 8)
    for a, b, r in (((-.33, .24, .20), (.31, .22, .24), .058), ((-.29, .23, .34), (.33, .25, .33), .050), ((-.2, .33, .30), (.24, .34, .25), .048)): pipe(bark, [a, b], r, 14)
    for k in range(34): ball(ember, rng.uniform(.012, .026), (rng.uniform(-.3, .3), rng.uniform(.07, .20), rng.uniform(.14, .38)), segs=8)
    with thing('flames'):
        for x, zz, w, h, yaw in ((-.02, .30, .70, .70, 0), (-.20, .26, .44, .52, 24), (.20, .25, .46, .56, -21), (.03, .36, .36, .40, 8)):
            with at((x, .15 + h / 2, zz), (0, yaw, 0)): picture(flame, w, h)
    lamp('omni', (0, .45, .75), (1, .44, .14), 3.2, .16, 7.0, fog=.6, name='fire')
    # On the mantel: lanterns, a clock of brass, a row of books
    for s in (-.95, .95):
        with thing('lantern'), at((s, 1.35, .27)):
            lathe(iron, [(.001, 0), (.075, 0), (.075, .015), (.055, .03), (.001, .03)], segs=24)
            lathe(clear, [(.046, .03), (.058, .10), (.046, .18)], segs=24)
            lathe(iron, [(.055, .18), (.055, .195), (.03, .225), (.03, .24), (.001, .245)], segs=24)
            for k in range(4): pipe(iron, [(.058 * math.sin(k * math.pi / 2), .02, .058 * math.cos(k * math.pi / 2)), (.058 * math.sin(k * math.pi / 2), .19, .058 * math.cos(k * math.pi / 2))], .003, 6)
            lathe(glow, [(.001, .06), (.010, .075), (.006, .11), (.0005, .13)], segs=12)
    lamp('omni', (.95, 1.45, .50), (1, .60, .28), .7, .03, 3.5, shadow=False, fog=.2, name='sconce', spec=0)
    lamp('omni', (-.95, 1.45, .50), (1, .60, .28), .7, .03, 3.5, shadow=False, fog=.2, name='sconce', spec=0)
    x = -.55
    while x < -.1:
        w, h = rng.uniform(.02, .045), rng.uniform(.17, .25)
        box(rng.choice(books), (w, h, .15), (x + w / 2, 1.35 + h / 2, .26), bevel=.004)
        x += w + .002
    lathe(brass, [(.001, .11), (.075, .10), (.09, .06), (.09, 0), (.001, 0)][::-1], (.35, 1.45, .26), (90, 0, 0), 40)
    lathe(paper, [(.001, .004), (.072, 0)], (.35, 1.45, .372), (90, 0, 0), 36)

# Crossed skis over the mantel, snowshoes beside it
with thing('skis'), at((0, 2.18, D - .62)):
    for s in (-1, 1):
        with at((0, 0, -.012 * (s + 1)), (0, 0, s * 38)):
            box(red if s > 0 else navy, (.075, 1.55, .010), (0, 0, 0), bevel=.003)
            pipe(red if s > 0 else navy, [(0, .77, 0), (0, .86, -.03), (0, .93, -.09)], .022, 8)
            box(iron, (.065, .11, .03), (0, -.05, -.015), bevel=.005)
for s in (-1, 1):
    with thing('snowshoe'), at((s * 1.42, 1.95, D - .17), (0, 180, s * 6)):
        ring_ = [(math.sin(a) * .14 * (1 - .35 * max(0, -math.cos(a))), math.cos(a) * .33, 0) for a in (2 * math.pi * i / 24 for i in range(25))]
        pipe(wood, ring_, .011, 8, bend=.02, caps=False)
        for k in range(-5, 6):
            y_ = k * .055
            w = .14 * math.sqrt(max(0, 1 - (y_ / .33) ** 2)) * (1 - .35 * max(0, -y_ / .33))
            pipe(paper, [(-w, y_, 0), (w, y_ + .03, 0)], .003, 5)
# Firewood stacked both sides of the hearth
for s in (-1, 1):
    with thing('woodpile'):
        for row in range(6):
            for k in range(7 - row % 2):
                r = rng.uniform(.050, .064)
                pipe(bark, [(s * 1.66 + (k - 3 + (row % 2) * .5) * .125, .06 + row * .108, D - .52), (s * 1.66 + (k - 3 + (row % 2) * .5) * .125, .06 + row * .108, D - .16)], r, 12)


def bench(x, z, yaw, m):
    with at((x, 0, z), (0, yaw, 0)):
        with thing('bench'):
            for s in (-.72, .72):
                pipe(logs, [(s, .0, .22), (s, .42, .20)], .045, 12)
                pipe(logs, [(s, .0, -.22), (s, .95, -.27)], .045, 12)
            box(wood, (1.75, .05, .52), (0, .42, 0), bevel=.012, seg=3)
            for y in (.62, .84): box(wood, (1.66, .14, .035), (0, y, -.245 - (y - .6) * .08), (-6, 0, 0), bevel=.01, seg=3)
        with thing('cushion'): cushion(m, (1.55, .46, .03), (0, .45, .02), (-90, 0, 0), puff=.06)
        with thing('throw'):
            grid(wool, 14, 30, lambda u, v: (.38 + (u - .5) * .52 + .02 * math.sin(v * 9), [.53, .98][0] + (0 if v < .45 else min(.44, (v - .45) * 1.1)) + .012 * math.sin(u * 17 + v * 5) - (max(0, .12 - v) * 2.2), .30 - min(v, .45) * 1.12 - max(0, v - .45) * .05), flip=False)


bench(-W + .62, -1.95, 90, red)
bench(W - .62, -1.95, -90, navy)
grid(rug, 50, 40, lambda u, v: ((u - .5) * 4.9, .006 + .0025 * math.sin(u * 23) * math.sin(v * 17), (.5 - v) * 3.7))

# A string of small lights along the beams
with thing('lights'):
    for (x0, z0), (x1, z1) in (((-W, -D), (0, -D)), ((0, -D), (W, -D)), ((-W, -D), (-W, 0)), ((W, -D), (W, 0)), ((-W, 0), (-W, D)), ((W, 0), (W, D))):
        pts = [(x0 + (x1 - x0) * t, H - .16 - .34 * (1 - (2 * t - 1) ** 2), z0 + (z1 - z0) * t) for t in (i / 12 for i in range(13))]
        pipe(iron, pts, .004, 5)
        for p in pts[1:-1]:
            ball(bulbs, .017, (p[0], p[1] - .030, p[2]), 10)
            lathe(iron, [(.008, 0), (.008, .022)], (p[0], p[1] - .016, p[2]), segs=8)
for x, z in ((-3.2, -3.0), (3.2, -3.0), (-3.3, .6), (3.3, .6)): lamp('omni', (x, 2.55, z), (1, .64, .34), .85, .03, 5.0, shadow=False, fog=.1, name='string', spec=0)

for x in (-1.9, 1.9): lamp('omni', (x, 2.35, .4), (1, .80, .62), .75, .05, 5.0, shadow=False, fog=0, name='fill', spec=0)

pub_shade(2.30, H + 1.4)
extra.update(title=['The lake lodge', '雪山湖畔'], fog=dict(density=.0022, glow=[.045, .060, .085], volumetric=True),
             sky=dict(sun=[.80, .24, .42], lux=7.5, color=[1.0, .70, .44], fill=1.7, clouds=True),
             nanite=['mountain_001'] + [t[0] + '_001' for t in trees], weather='snow')
eye = (0, 1.52, 1.16)


def dusk(t):
    b = t.nodes['Background']
    n = t.nodes.new('ShaderNodeTexSky')
    n.sun_elevation, n.sun_rotation, n.sun_disc = math.radians(14), math.radians(118), False
    t.links.new(n.outputs[0], b.inputs[0])
    b.inputs[1].default_value = .12
    s = bpy.data.lights.new('sun', 'SUN')
    s.energy, s.color, s.angle = 7.5, (1, .70, .44), .009
    o = bpy.data.objects.new('sun', s)
    o.rotation_euler = up((.80, .24, .42)).to_track_quat('Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o)


finish('lake', [(eye, (0, 1.35, -2.0), 62), ((0, 1.6, -1.6), (0, 1.2, 3), 70), ((-1.5, 1.5, 1.2), (4, 1.2, -1.4), 65), ((1.6, 1.5, 1.0), (-4, 1.2, -1.6), 65)], exposure=.4, world=dusk)
