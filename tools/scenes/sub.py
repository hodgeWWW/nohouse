"""The saloon of a submarine on the sea bed. python sub.py TEXTURES OUT [preview|export]"""
import math

from kit import *
from land import noise, ridged, ring, smooth, worn

W, D, H = 4.3, 3.6, 2.35         # the walls; above them the hull closes in an arch
ARCH = .85

wood = mat('u_wood', 'wood', (1.5, 1.05, .78))
trim = mat('u_trim', 'wood', (.80, .55, .42), 1.05)
floor = mat('u_floor', 'floor', (1.0, .80, .62), .8)
hull = mat('u_hull', 'hull', (.36, .47, .43), 1.0)
rib = mat('u_rib', 'steel', (.24, .165, .10), .95, metal=.8, scale=2)
brass = mat('u_brass', tint=(.62, .42, .16), rough=.24, metal=1)
copper = mat('u_copper', tint=(.60, .28, .15), rough=.32, metal=1)
velvet = mat('u_velvet', 'felt', (.36, .02, .03), scale=2)
teal = mat('u_teal', 'leather', (.16, .62, .62))
black = mat('u_black', tint=(.012, .012, .013), rough=.4)
dial = mat('u_dial', tint=(.72, .67, .54), rough=.5)
paper = mat('u_paper', tint=(.66, .55, .36), rough=.9)
carpet = mat('u_carpet', 'carpet', (.52, .60, .72), scale=1.7)
glow = mat('u_glow', tint=(1, .8, .5), glow=(4.5, 2.5, 1.0))
red = mat('u_red', tint=(1, .1, .05), glow=(6, .5, .2))
sonar = mat('u_sonar', tint=(.1, .5, .2), glow=(.06, .5, .16), shader='screen', Ink=[.14, 1.0, .38], Kind=1.0, Power=2.2)
pane = mat('u_pane', tint=(.02, .05, .05), rough=.03, glass=.93, shader='glasspane', Color=[.006, .030, .034], Thick=.05)
clear = mat('u_glass', tint=(.4, .42, .42), rough=.05, glass=.92)
deep = mat('deep', tint=(0, 0, 0), glow=(.004, .045, .060), shader='deep', Power=1.0)
bed = mat('seabed', tint=(.24, .19, .125), rough=.95, shader='seabed', Tint=[.30, .235, .150], Growth=.25)
reef = mat('reef', tint=(.10, .075, .060), rough=.95, shader='seabed', Tint=[.115, .088, .066], Growth=1.0)
kelp = mat('kelp', tint=(.07, .08, .015), rough=.5, shader='kelp')
corals = [mat('coral%d' % i, tint=c, rough=.75) for i, c in enumerate([(.42, .060, .075), (.45, .20, .030), (.24, .10, .30), (.50, .38, .26)])]
kinds = dict(
    silver=dict(Back=[.030, .085, .110], Side=[.42, .47, .46], Mark=[.55, .50, .20], Stripes=0.0, Sway=3.2),
    gold=dict(Back=[.42, .17, .015], Side=[.62, .34, .05], Mark=[.70, .66, .55], Stripes=2.6, Sway=1.6),
    blue=dict(Back=[.010, .050, .28], Side=[.03, .16, .45], Mark=[.65, .48, .05], Stripes=0.0, Sway=1.8),
    ray=dict(Back=[.045, .050, .060], Side=[.38, .38, .36], Mark=[.2, .2, .2], Stripes=0.0, Sway=3.0),
    )
fish = {k: mat('fish_' + k, tint=v['Side'], rough=.35, shader='fish', **v) for k, v in kinds.items()}
fish['shark'] = mat('fish_shark', tint=(.10, .12, .13), rough=.45, shader='shark')
whale = mat('whale', tint=(.05, .06, .07), rough=.5, shader='whale')
jelly = mat('jelly', tint=(.3, .5, .8), glow=(.10, .18, .30), glass=.7, shader='jelly')
books = [mat('b%d' % i, 'leather', hexa(c, 3), scale=2) for i, c in enumerate(['#8a3a28', '#3f6a55', '#48587f', '#a8843f', '#6b3350'])]


def loop(cx, cy, rx, ry, n=96, e=2.0):
    """An oval in the XY plane; E above 2 squares it off."""
    f = lambda c: math.copysign(abs(c) ** (2 / e), c)
    return [(cx + rx * f(math.cos(2 * math.pi * i / n)), cy + ry * f(math.sin(2 * math.pi * i / n))) for i in range(n)]


def pierced(m, x0, x1, y0, y1, hole):
    """A wall in the XY plane, facing +Z, with one hole."""
    n = len(hole)
    cx, cy = sum(p[0] for p in hole) / n, sum(p[1] for p in hole) / n
    rim = []
    for x, y in hole:
        dx, dy = x - cx, y - cy
        k = min((((x1 if dx > 0 else x0) - cx) / dx) if abs(dx) > 1e-9 else 9e9, (((y1 if dy > 0 else y0) - cy) / dy) if abs(dy) > 1e-9 else 9e9)
        rim.append([cx + dx * k, cy + dy * k])
    # Pull the nearest points into the corners, so that the wall stays whole.
    for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): min(rim, key=lambda p: math.dist(p, (a, b)))[:] = [a, b]
    vs = [(x, y, 0) for x, y in hole] + [(x, y, 0) for x, y in rim]
    fs = [[i, n + i, n + (i + 1) % n, (i + 1) % n] for i in range(n)]
    put(m, vs, fs, [vs[i][:2] for f in fs for i in f])


def hoop(m, pts, profile):
    """PROFILE holds (outward, towards the room) pairs, drawn round the closed line PTS."""
    n, k = len(pts), len(profile)
    vs, L = [], [0.0]
    for i, (x, y) in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % n]
        t = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
        o = Vector((t.y, -t.x, 0))
        vs += [(x + o.x * p, y + o.y * p, q) for p, q in profile]
        L.append(L[-1] + math.dist((x, y), pts[(i + 1) % n]))
    d = [0.0]
    for i in range(1, k): d.append(d[-1] + math.dist(profile[i], profile[i - 1]))
    fs, us = [], []
    for i in range(n):
        for j in range(k - 1):
            fs.append([i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + j + 1, i * k + j + 1])
            us += [(L[i], d[j]), (L[i + 1], d[j]), (L[i + 1], d[j + 1]), (L[i], d[j + 1])]
    put(m, vs, fs, us)


def bolts(pts, every, r, z, out=0.0):
    n = len(pts)
    for i in range(0, n, every):
        a, b = pts[i - 1], pts[(i + 1) % n]
        t = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
        lathe(brass, [(0, r * .7), (r * .75, r * .6), (r, 0)][::-1], (pts[i][0] + t.y * out, pts[i][1] - t.x * out, z), (90, 0, 0), 6)


def porthole(pts, wide, every):
    """A heavy bolted ring with thick glass; the wall is at z = 0."""
    hoop(rib, pts, [(-.02, -.28), (-.02, .02), (.02, .06), (wide, .06), (wide + .03, .03), (wide + .03, 0)])
    hoop(brass, pts, [(-.07, -.10), (-.07, .015), (-.045, .04), (-.02, .04), (-.02, -.10)])
    bolts(pts, every, .020, .058, wide * .55)
    with thing('pane'):
        n = len(pts)
        cx, cy = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
        put(pane, [(cx, cy, -.03)] + [(x, y, -.03) for x, y in pts], [[0, i + 1, (i + 1) % n + 1] for i in range(n)], [(0, 0)] * (3 * n))


# ---------------------------------------------------------------- the hull
grid(floor, 1, 1, lambda u, v: ((u - .5) * 2 * W, 0, (.5 - v) * 2 * D))
front = loop(0, 1.58, 3.05, 1.14, 144, 2.7)
with at((0, 0, -D)):
    with thing('front'): pierced(hull, -W, W, 0, H + ARCH, front)
    with thing('eye'): porthole(front, .16, 5)
    # Four ribs of brass across the great window
    for x in (-1.12, 1.12):
        h = 1.11
        pipe(brass, [(x, 1.58 - h, .0), (x, 1.58 + h, .0)], .024, 12)
        pipe(brass, [(x, 1.58 - h, -.09), (x, 1.58 + h, -.09)], .018, 10)
for s in (-1, 1):
    with at((s * W, 0, 0), (0, -s * 90, 0)):
        pts = loop(-s * .85, 1.50, .74, .74, 72)
        with thing('sidewall'): pierced(hull, -D, D, 0, H, pts)
        with thing('sideport'): porthole(pts, .12, 6)
grid(hull, 1, 1, lambda u, v: ((.5 - u) * 2 * W, v * (H + ARCH), D))
grid(hull, 40, 1, lambda u, v: (math.sin((u - .5) * math.pi) * W, H + math.cos((u - .5) * math.pi) * ARCH, (v - .5) * 2 * D))
# Ribs of the hull, riveted
for z in (-D + .14, -1.85, .0, 1.85, D - .14):
    for t0, t1, m in ((.0, .10, rib),):
        n = 40
        for q in range(n):
            a, b = (q / n - .5) * math.pi, ((q + 1) / n - .5) * math.pi
            pa, pb = [Vector((math.sin(c) * (W - .06), H + math.cos(c) * (ARCH - .05), z)) for c in (a, b)]
            ln = (pb - pa).length
            box(m, (ln + .02, .07, .15), ((pa + pb) / 2)[:], (0, 0, math.degrees(math.atan2(pb.y - pa.y, pb.x - pa.x))), bevel=.008)
            if q % 2: ball(brass, .011, ((pa + pb) / 2 + Vector((0, -.04, .045)))[:], 8), ball(brass, .011, ((pa + pb) / 2 + Vector((0, -.04, -.045)))[:], 8)
    for s in (-1, 1):
        if abs(z) in (1.85,) and z < 0: continue
        if z == 0 or z > 0 or z < -3: box(rib, (.10, H, .15), (s * (W - .05), H / 2, z), bevel=.01)
# Panelling below, a rail above it
skirt = [(.0, .0), (.030, .0), (.030, .11), (.022, .125), (.014, .15), (.0, .155)]
rail = [(0, .46), (.03, .465), (.045, .48), (.045, .50), (.03, .515), (0, .52)]
walls = [((W, 0, -D), (W, 0, D), (-1, 0, 0)), ((W, 0, D), (-W, 0, D), (0, 0, -1)), ((-W, 0, D), (-W, 0, -D), (1, 0, 0)), ((-W, 0, -D), (W, 0, -D), (0, 0, 1))]
for a, b, o in walls:
    moulding(trim, skirt, a, b, o)
    A, B, O = Vector(a), Vector(b), Vector(o)
    L = (B - A).length
    t = (B - A) / L
    yaw = math.degrees(math.atan2(O.x, O.z))
    if o == (0, 0, 1): continue
    moulding(brass, rail, a, b, o)
    n = round(L / .72)
    for k in range(n):
        with thing('panel'), at(A + t * ((k + .5) * L / n) + O * .006, (0, yaw, 0)):
            box(wood, (L / n - .02, .32, .02), (0, .31, 0), bevel=.004)
            box(trim, (L / n - .14, .20, .03), (0, .31, .004), bevel=.012, seg=3)

# ---------------------------------------------------------------- pipes, valves, dials
for y, r, m in ((H - .06, .045, copper), (H - .19, .028, copper), (H - .29, .035, rib)):
    for s in (-1, 1):
        pipe(m, [(s * (W - .14), y, -D + .1), (s * (W - .14), y, D - .1)], r, 14)
        for z in np.arange(-D + .6, D - .3, 1.05): lathe(brass, [(r + .001, -.03), (r + .012, -.03), (r + .012, .03), (r + .001, .03)], (s * (W - .14), y, z), (90, 0, 0), 14)


def valve(pos, yaw, r=.10, m=red):
    with thing('valve'), at(pos, (0, yaw, 0)):
        pts = [(math.sin(a) * r, math.cos(a) * r, .10) for a in (2 * math.pi * i / 24 for i in range(25))]
        pipe(velvet if m is red else m, pts, .012, 10, bend=.01, caps=False)
        for k in range(5): pipe(brass, [(0, 0, .10), (math.sin(k * 1.2566) * r, math.cos(k * 1.2566) * r, .10)], .007, 8)
        lathe(brass, [(.022, 0), (.022, .11), (.012, .125), (0, .126)], (0, 0, 0), (90, 0, 0), 18)


def gauge(pos, yaw, r, turn):
    with thing('gauge'), at(pos, (0, yaw, 0)):
        lathe(brass, [(r * 1.18, 0), (r * 1.22, .02), (r * 1.18, .05), (r * 1.02, .055), (r * 1.0, .04)], (0, 0, 0), (90, 0, 0), 40)
        lathe(dial, [(r * 1.02, .036), (0, .036)], (0, 0, 0), (90, 0, 0), 40)
        for k in range(13):
            a = math.radians(-135 + k * 22.5)
            box(black, (.0035 if k % 3 else .006, r * .16, .002), (math.sin(a) * r * .84, math.cos(a) * r * .84, .037), (0, 0, -math.degrees(a)), bevel=0)
        a = math.radians(turn)
        box(black, (.006, r * .82, .002), (math.sin(a) * r * .32, math.cos(a) * r * .32, .040), (0, 0, -turn), bevel=0)
        lathe(brass, [(.010, .038), (.008, .045), (0, .046)], (0, 0, 0), (90, 0, 0), 14)


# ---------------------------------------------------------------- behind the player: the engine telegraph, a sonar desk, the hatch
with at((0, 0, D), (0, 180, 0)):
    with thing('hatch'):
        pts = loop(0, 1.10, .52, .92, 72, 3.0)
        hoop(rib, pts, [(0, 0), (0, .09), (.03, .11), (.13, .11), (.16, .07), (.16, 0)])
        bolts(pts, 5, .017, .11, .08)
        put(hull, [(0, 1.10, .055)] + [(x, y, .055) for x, y in pts], [[0, i + 1, (i + 1) % 72 + 1] for i in range(72)], [(0, 0)] * 216)
        hoop(brass, loop(0, 1.10, .34, .70, 60, 3.0), [(0, .055), (0, .075), (.02, .08), (.04, .075), (.04, .055)])
    valve((0, 1.12, .06), 0, .20)
    for a in range(4):
        s, c = (-1, 1)[a % 2], (-1, 1)[a // 2]
        pipe(brass, [(0, 1.12, .09), (s * .30, 1.12 + c * .55, .09), (s * .42, 1.12 + c * .66, .09)], .014, 10)
    # Shelves in the corners, books held by brass rails
    for s in (-1, 1):
        with thing('case'), at((s * 1.95, .52, .02)):
            box(trim, (1.36, .05, .36), (0, .02, .17), bevel=.01)
            box(trim, (1.36, .06, .38), (0, 1.66, .18), bevel=.012, seg=3)
            box(wood, (1.30, 1.62, .02), (0, .84, .012), bevel=0)
            for x in (-.66, .66): box(trim, (.05, 1.66, .34), (x, .84, .17), bevel=.008)
            for y in (.04, .56, 1.08):
                if y > .1: box(wood, (1.28, .028, .30), (0, y, .16), bevel=.004)
                box(brass, (1.27, .010, .010), (0, y + .085, .315), bevel=.002)
                x = -.60
                while x < .58:
                    if rng.random() < .10:
                        q = rng.choice(('globe', 'jar', 'gap'))
                        if q == 'globe' and x < .42:
                            lathe(brass, [(.05, 0), (.045, .01), (.008, .03), (.008, .05)], (x + .09, y + .014, .18), segs=20)
                            ball(teal, .075, (x + .09, y + .135, .18), 24)
                            x += .19
                            continue
                        if q == 'jar':
                            lathe(clear, [(0, 0), (.04, 0), (.042, .12), (.03, .14), (.03, .15)], (x + .05, y + .014, .18), segs=20)
                            ball(corals[2], .024, (x + .05, y + .05, .18), 10)
                            x += .11
                            continue
                        x += rng.uniform(.03, .1)
                        continue
                    w, h, d = rng.uniform(.018, .048), rng.uniform(.20, .34), rng.uniform(.15, .21)
                    m = rng.choice(books)
                    box(m, (w, h, d), (x + w / 2, y + .016 + h / 2, .27 - d / 2), bevel=.004, seg=2)
                    for q in (.22, .78): box(brass, (w + .0008, .004, .002), (x + w / 2, y + .016 + h * q, .27), bevel=0)
                    x += w + .002
    for x, y, r, tn in ((-.92, 1.92, .10, -40), (-.92, 1.60, .075, 70), (.92, 1.92, .10, 95), (.92, 1.60, .075, -10), (0, 2.42, .15, 28)): gauge((x, y, .0), 0, r, tn)
    for s in (-1, 1): pipe(copper, [(s * .92, .55, .04), (s * .92, 1.47, .04)], .018, 10), pipe(copper, [(s * .92, 2.05, .04), (s * .92, H + .55, .04)], .018, 10)
    ball(red, .045, (.42, 2.36, .05), 16)
    lathe(brass, [(.055, 0), (.055, .02), (.045, .03)], (.42, 2.36, 0), (90, 0, 0), 20)

with thing('desk'), at((W - .42, 0, 1.0), (0, -90, 0)):
    box(wood, (1.5, .74, .52), (0, .37, -.08), bevel=.02, seg=3)
    box(trim, (1.58, .05, .66), (0, .77, -.05), bevel=.014, seg=3)
    with at((0, .80, -.12), (-22, 0, 0)):
        box(rib, (1.4, .52, .20), (0, .25, 0), bevel=.03, seg=4)
        lathe(brass, [(.20, .0), (.215, .012), (.20, .03), (.18, .03), (.175, .015)], (-.36, .27, .10), (90, 0, 0), 48)
        with at((-.36, .27, .112)): picture(sonar, .34, .34)
        for x, r, tn in ((.05, .075, 20), (.27, .075, -75), (.49, .075, 100)): gauge((x, .34, .10), 0, r, tn)
        for k in range(8): lathe([brass, black][k % 2], [(.016, 0), (.014, .025), (0, .027)], (-.02 + k * .075, .13, .10), (90, 0, 0), 14)
        for k in range(4): ball([red, glow, sonar, glow][k], .009, (.0 + k * .15, .215, .102), 8)
    # A brass speaking tube
    pipe(brass, [(.66, .80, -.10), (.66, 1.10, -.10), (.60, 1.25, .02)], .020, 14)
    lathe(brass, [(.020, 0), (.028, .04), (.058, .08), (.055, .08), (.022, .03)], (.60, 1.25, .02), (52, -20, 0), 24)
with thing('desk'), at((-W + .42, 0, 1.0), (0, 90, 0)):
    # A little organ, as every submarine should have
    box(wood, (1.5, .72, .46), (0, .36, -.10), bevel=.02, seg=3)
    box(trim, (1.56, .06, .60), (0, .74, -.04), bevel=.014, seg=3)
    box(wood, (1.5, .62, .24), (0, 1.06, -.20), bevel=.02, seg=3)
    for tier in range(2):
        with at((0, .785 + tier * .075, .16 - tier * .13)):
            box(trim, (1.10, .02, .17), (0, .0, 0), bevel=.004)
            for k in range(28): box(dial, (.036, .018, .13), (-.52 + k * .0385, .018, .01), bevel=.003)
            for k in range(28):
                if k % 7 not in (2, 6): box(black, (.020, .018, .080), (-.50 + k * .0385, .034, -.015), bevel=.003)
    for k in range(17):
        h = 1.02 - abs(k - 8) * .072
        x = -.66 + k * .0825
        lathe(brass, [(.010, 0), (.032, .10), (.032, .10 + h), (.028, .10 + h), (.028, .11)], (x, 1.30, -.20), segs=20)
        box(black, (.032, .022, .01), (x, 1.44, -.170), bevel=.003)
valve((W - .02, 1.95, 2.72), -90, .11)
valve((-W + .02, 1.95, 2.72), 90, .11, brass)
valve((W - .02, 1.55, 2.72), -90, .075, brass)


def armchair(x, z, yaw):
    with thing('armchair'), at((x, 0, z), (0, yaw, 0)):
        cushion(velvet, (.56, .52, .04), (0, .36, .06), (-90, 0, 0), puff=.09)
        cushion(velvet, (.60, .66, .05), (0, .74, -.24), (-10, 0, 0), puff=.08, tuft=(3, 4), button=brass)
        box(velvet, (.66, .30, .60), (0, .21, .0), bevel=.05, seg=4)
        for s in (-1, 1): pipe(velvet, [(s * .36, .22, .30), (s * .36, .56, .30), (s * .36, .60, -.20), (s * .33, .95, -.30)], .075, 16, bend=.12)
        box(trim, (.70, .07, .10), (0, 1.09, -.33), (-10, 0, 0), bevel=.03, seg=4)
        for a in (-1, 1):
            for b in (-1, 1): lathe(brass, [(.018, 0), (.026, .02), (.020, .07)], (a * .28, 0, b * .24), segs=14)


armchair(-W + .72, -2.55, 42)
armchair(W - .72, -2.55, -42)
grid(carpet, 60, 40, lambda u, v: ((u - .5) * 5.0, .006 + .0025 * math.sin(u * 23) * math.sin(v * 17), (.5 - v) * 3.8))
for s in (-1, 1): box(brass, (.02, .006, 3.8), (s * 2.5, .006, 0), bevel=.002)


def bulkhead_lamp(x, y, z, yaw, e=.9):
    with thing('bulkheadlamp'), at((x, y, z), (0, yaw, 0)):
        lathe(brass, [(.085, 0), (.085, .02), (.070, .035)], (0, 0, 0), (90, 0, 0), 32)
        with at((0, 0, .035), (90, 0, 0)): lathe(glow, [(.060, 0), (.056, .035), (.036, .065), (0, .078)], segs=28)
        for k in range(3):
            a = k * math.pi / 3
            pipe(brass, [(math.sin(a) * .074, math.cos(a) * .074, .02), (math.sin(a) * .06, math.cos(a) * .06, .09), (0, 0, .125), (-math.sin(a) * .06, -math.cos(a) * .06, .09), (-math.sin(a) * .074, -math.cos(a) * .074, .02)], .005, 8, bend=.03)
        lamp('omni', (0, 0, .22), (1, .66, .34), e, .04, 4.6, shadow=False, fog=.2, name='sconce', spec=.2)


for s in (-1, 1):
    bulkhead_lamp(s * W, 2.0, .12, -s * 90)
    bulkhead_lamp(s * W, 2.0, 2.10, -s * 90)
    bulkhead_lamp(s * 3.72, 2.35, -D, 0, .6)
bulkhead_lamp(-1.05, 2.45, D, 180)
bulkhead_lamp(1.05, 2.45, D, 180)

# Over the table: a brass beam with three thick bells
with thing('shade'):
    for x in (-.62, .62): pipe(brass, [(x, 2.62, 0), (x, H + ARCH - .02, 0)], .014, 12)
    pipe(brass, [(-.80, 2.62, 0), (.80, 2.62, 0)], .024, 16)
    for x in (-.62, 0, .62):
        with at((x, 2.28, 0)):
            pipe(brass, [(0, .14, 0), (0, .34, 0)], .012, 10)
            lathe(copper, [(.175, 0), (.170, .012), (.145, .070), (.080, .125), (.035, .145), (.035, .17), (0, .172)], segs=48)
            lathe(mat('u_inside', tint=(.75, .62, .42), rough=.35, glow=(.9, .55, .24)), [(0, .13), (.076, .118), (.140, .066), (.168, .004)], segs=48)
            lathe(brass, [(.168, .002), (.176, -.004), (.182, .004), (.176, .014)], segs=48)
            ball(glow, .040, (0, .055, 0), 18)
lamp('spot', (0, 2.27, 0), (1.0, .74, .45), 2.5, .16, 5.5, 66, (0, 0, 0), True, 1.0, 'lamp')

# ---------------------------------------------------------------- outside
BED = -2.6


def height(x, z):
    r = np.hypot(x, z)
    y = BED + (worn(x / 26, z / 26, 7, 11) - .8) * 3.4 * smooth(3, 40, r) + (noise(x / 3.1, z / 3.1, 14)[0] - .5) * .34
    ridge = ridged(x / 38 + 4, z / 38, 7, 21)
    return y + smooth(16, 70, r) * ridge * 17 + smooth(60, 130, r) * 9


x, z, f = ring(1.0, 170, 300, 150, (0, -12), 1.9)
with thing('seabed'): put(bed, np.stack([x, height(x, z), z], 1).tolist(), f.tolist(), [(0, 0)] * f.size)
with thing('deep'): ball(deep, 240, (0, 0, 0), 40)


def rock(m, r, seed, squash=.8):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1)
    co = np.array([v.co[:] for v in bm.verts])
    a = ridged(co[:, 0] * 1.1 + seed, co[:, 1] * 1.1 + co[:, 2] * .9, 6, seed)
    b = noise(co[:, 0] * .9 + seed * 3, co[:, 2] * .9 - co[:, 1] * .7, seed + 9)[0]
    for v, p, q in zip(bm.verts, a, b): v.co = Vector((v.co.x, v.co.y * squash, v.co.z)) * (r * (.50 + .55 * p + .45 * q))
    from_bm(bm, m)


for i, (rx, rz, s) in enumerate(((-4.6, -9.5, 2.3), (5.2, -11.0, 2.8), (-9.5, -5.0, 2.6), (10.0, -4.5, 3.0), (1.2, -17, 3.4), (-7.5, -18, 4.2), (13, -17, 4.8), (-1.9, -8.2, .75), (2.6, -7.4, .6), (-14, 1, 3.6), (14, 3, 3.2))):
    h = float(height(np.array([rx]), np.array([rz]))[0])
    with thing('reef'), at((rx, h + s * .25, rz), (0, i * 71, 0)): rock(reef, s, i + 1)


def branch(m, pos, d, ln, r, deep_, r2):
    e = pos + d * ln
    pipe(m, [pos[:], ((pos + e) / 2 + Vector((r2.uniform(-1, 1), r2.uniform(-1, 1), r2.uniform(-1, 1))) * ln * .10)[:], e[:]], r, 7, bend=ln * .3)
    ball(m, r * 1.05, e[:], 8)
    if deep_:
        for k in range(r2.choice((2, 2, 3))):
            n = (d + Vector((r2.uniform(-.8, .8), r2.uniform(-.1, .6), r2.uniform(-.8, .8)))).normalized()
            branch(m, e, n, ln * r2.uniform(.62, .85), r * .72, deep_ - 1, r2)


with thing('coral_a'):
    for k in range(4): branch(corals[0], Vector((0, -.05, 0)), Vector((math.sin(k * 1.7) * .5, 1, math.cos(k * 1.7) * .5)).normalized(), .17, .026, 4, random.Random(k))
with thing('coral_b'):
    for k in range(3): branch(corals[1], Vector((0, -.05, 0)), Vector((math.sin(k * 2.1) * .7, 1, math.cos(k * 2.1) * .7)).normalized(), .13, .034, 3, random.Random(k + 9))
with thing('coral_c'):
    # Tubes of a sponge
    for k in range(9):
        a, q, h, r = k * 2.4, .035 * k ** .8, .24 + .30 * ((k * 7) % 5) / 5, .038 + .012 * (k % 3)
        lathe(corals[2], [(r * .6, 0), (r * .9, h * .4), (r * 1.1, h), (r * .8, h + .008), (r * .7, h * .6)], (math.sin(a) * q, -.04, math.cos(a) * q), (math.cos(a) * 9, 0, -math.sin(a) * 9), 16)
with thing('coral_d'):
    # A round brain
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=.28)
    for v in bm.verts:
        w_ = math.sin(v.co.x * 46 + 3 * math.sin(v.co.z * 31)) * math.sin(v.co.z * 40 + 3 * math.sin(v.co.y * 33))
        v.co = v.co * (1 + .035 * w_)
        v.co.y *= .75
    from_bm(bm, corals[3])
with thing('kelp_a'):
    # Long stems with leaves, five metres high
    for k in range(5):
        a0, q = k * 1.3, .10 + .05 * k
        bx, bz, tall = math.sin(a0) * q, math.cos(a0) * q, 3.6 + (k * 37 % 10) * .22
        pipe(kelp, [(bx, 0, bz), (bx, tall * .5, bz), (bx, tall, bz)], .012, 6)
        for j in range(int(tall / .16)):
            y, a, ln = .25 + j * .16, a0 + j * 2.4, .30 + .22 * math.sin(j * 1.7) ** 2
            dx, dz = math.sin(a), math.cos(a)
            grid(kelp, 2, 6, lambda u, v: (bx + dx * ln * v + dz * (u - .5) * .085 * math.sin(math.pi * (v * .92 + .06)), y + .16 * v - .26 * v * v + .02 * math.sin(v * 14), bz + dz * ln * v - dx * (u - .5) * .085 * math.sin(math.pi * (v * .92 + .06))))


def loft(m, length, rings, fins, nose=0.0):
    """A body along +Z, its nose in front: RINGS of (place 0..1, half width, half height, lift). UVs carry
    the place along it, and 0 for the body or 1 for a fin (the game turns V over)."""
    n = 18
    pts = np.array(rings)
    t = np.linspace(0, 1, 26)
    w, h, l = (np.interp(t, pts[:, 0], pts[:, k]) for k in (1, 2, 3))
    vs = [(math.cos(2 * math.pi * i / n) * w[k], math.sin(2 * math.pi * i / n) * h[k] + l[k], (.5 - t[k]) * length) for k in range(26) for i in range(n)]
    fs, us = [], []
    for k in range(25):
        for i in range(n):
            q = [k * n + i, (k + 1) * n + i, (k + 1) * n + (i + 1) % n, k * n + (i + 1) % n]
            fs.append(q)
            us += [(t[c // n], 1) for c in q]
    p = slot(m)
    flat(m, vs, fs, us)
    for shape in fins:
        # Thin leaves: a list of (across, up, place), seen from both sides.
        v2 = [(a, b, (.5 - c) * length) for a, b, c in shape]
        k = list(range(len(v2)))
        for s in (k, k[::-1]): flat(m, v2, [s], [(shape[i][2], 0) for i in s])


def flat(m, vs, fs, us):
    """As `put`, but with the UVs left as they are."""
    p = slot(m)
    n = len(p['v'])
    p['v'] += [(stack[-1] @ Vector(v))[:] for v in vs]
    p['f'] += [[i + n for i in q] for q in fs]
    p['u'] += us


with thing('fish_silver'):
    loft(fish['silver'], .30, [(0, .002, .003, 0), (.08, .014, .018, 0), (.30, .024, .038, 0), (.60, .017, .028, 0), (.85, .005, .010, 0), (1, .0015, .008, 0)],
         [[(0, .006, .95), (0, .055, 1.14), (0, .012, 1.05), (0, -.012, 1.05), (0, -.055, 1.14), (0, -.006, .95)], [(0, .034, .38), (0, .062, .50), (0, .026, .62)], [(0, -.026, .60), (0, -.050, .68), (0, -.018, .76)], [(.020, -.012, .30), (.048, -.036, .46), (.021, -.018, .38)], [(-.020, -.012, .30), (-.048, -.036, .46), (-.021, -.018, .38)]])
with thing('fish_gold'):
    loft(fish['gold'], .17, [(0, .003, .004, 0), (.10, .012, .024, 0), (.38, .018, .052, 0), (.68, .012, .036, 0), (.88, .004, .012, 0), (1, .002, .012, 0)],
         [[(0, .010, .95), (0, .036, 1.16), (0, 0, 1.12), (0, -.036, 1.16), (0, -.010, .95)], [(0, .040, .22), (0, .088, .60), (0, .050, .84), (0, .016, .84)], [(0, -.044, .45), (0, -.082, .68), (0, -.044, .84), (0, -.014, .84)], [(.016, 0, .34), (.044, -.008, .52), (.014, -.014, .42)], [(-.016, 0, .34), (-.044, -.008, .52), (-.014, -.014, .42)]])
with thing('fish_blue'):
    loft(fish['blue'], .22, [(0, .003, .006, 0), (.12, .013, .030, 0), (.40, .019, .050, 0), (.70, .012, .034, 0), (.90, .004, .010, 0), (1, .002, .010, 0)],
         [[(0, .008, .95), (0, .052, 1.18), (0, .006, 1.07), (0, -.006, 1.07), (0, -.052, 1.18), (0, -.008, .95)], [(0, .046, .25), (0, .064, .55), (0, .040, .88), (0, .010, .88)], [(0, -.046, .42), (0, -.062, .65), (0, -.036, .88), (0, -.010, .88)], [(.018, 0, .34), (.050, .006, .50), (.016, -.012, .42)], [(-.018, 0, .34), (-.050, .006, .50), (-.016, -.012, .42)]])


def foil(m, length, stations, thick, n=12):
    """A fin with some thickness: STATIONS go from the body to the tip, each (across, up, place of the front edge,
    place of the back edge). THICK is how thick it is at the root, as a part of its depth."""
    vs, us, k = [], [], len(stations)
    for i, (x, y, f, b_) in enumerate(stations):
        x0, y0 = stations[max(0, i - 1)][:2]
        x1, y1 = stations[min(k - 1, i + 1)][:2]
        ln = math.hypot(x1 - x0, y1 - y0) or 1
        nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln            # square to the fin
        deep_ = abs(b_ - f) * length
        t = thick * deep_ * (1 - .55 * i / (k - 1))
        for j in range(2 * n):
            q = j / n if j < n else 2 - j / n
            h = 1.48 * math.sqrt(max(q, 0)) - .63 * q - 1.76 * q * q + 1.42 * q ** 3 - .51 * q ** 4
            c = f + (b_ - f) * q
            sg = 1 if j < n else -1
            vs.append((x + nx * h * t * sg, y + ny * h * t * sg, (.5 - c) * length))
            us.append((c, 0))
    fs = []
    for i in range(k - 1):
        for j in range(2 * n):
            q = [i * 2 * n + j, i * 2 * n + (j + 1) % (2 * n), (i + 1) * 2 * n + (j + 1) % (2 * n), (i + 1) * 2 * n + j]
            fs.append(q)
    fs.append([(k - 1) * 2 * n + j for j in range(2 * n)])
    # Whichever way round shows its outside
    q = fs[n // 2]
    a, b_, c = (Vector(vs[q[i]]) for i in range(3))
    mid = sum((Vector(vs[j]) for j in range(2 * n)), Vector()) / (2 * n)
    if (b_ - a).cross(c - a).dot(a - mid) < 0: fs = [q[::-1] for q in fs]
    flat(m, vs, fs, [us[c] for q in fs for c in q])


def curve(a, b_, c, n):
    """N + 1 stations on a bow through A, B and C."""
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(tuple(2 * (t - .5) * (t - 1) * u - 4 * t * (t - 1) * v + 2 * t * (t - .5) * w for u, v, w in zip(a, b_, c)))
    return out


with thing('fish_shark'):
    # A great white, five and a half metres: heavy in front, a thin root to the tail, and a tail like a sickle
    m_, L_ = fish['shark'], 5.5
    prof = [(0, .012, .012, .02), (.012, .095, .066, .02), (.04, .195, .145, .015), (.09, .305, .255, 0), (.16, .390, .365, -.02), (.25, .465, .470, -.035), (.35, .490, .510, -.035),
            (.45, .455, .480, -.02), (.56, .365, .390, .005), (.67, .255, .275, .03), (.77, .160, .175, .05), (.85, .110, .100, .06), (.90, .105, .070, .065), (.94, .070, .055, .07), (.965, .02, .03, .075)]
    n_, k_ = 40, 90
    pts_ = np.array(prof)
    t_ = np.linspace(0, .965, k_) ** 1.0
    t_ = np.concatenate([np.linspace(0, .09, 22), np.linspace(.09, .965, k_ - 21)[1:]])

    def soft(x):
        # Smooth through the points and not from one to the next
        from numpy import interp
        d_ = np.linspace(-.022, .022, 9)
        return lambda c: np.mean([interp(np.clip(t_ + q * np.minimum(1, t_ / .05), 0, .965), pts_[:, 0], pts_[:, c]) for q in d_], 0)
    w_, h_, l_ = (soft(0)(c) for c in (1, 2, 3))
    w_[0] = h_[0] = .004
    vs, us, fs = [], [], []
    for k in range(k_):
        for i in range(n_):
            a = 2 * math.pi * i / n_
            c, s_ = math.cos(a), math.sin(a)
            # Flatter underneath, and a jaw that sits back from the snout
            y = s_ * h_[k] * (1 if s_ > 0 else .92)
            mouth = math.exp(-((t_[k] - .075) / .035) ** 2) * max(0, -s_) ** 1.5
            y += mouth * .030 - math.exp(-((t_[k] - .115) / .03) ** 2) * max(0, -s_) ** 2 * .030
            vs.append((c * w_[k] * (1 - .10 * max(0, s_) ** 2), y + l_[k], (.5 - t_[k]) * L_))
    for k in range(k_ - 1):
        for i in range(n_):
            q = [k * n_ + i, (k + 1) * n_ + i, (k + 1) * n_ + (i + 1) % n_, k * n_ + (i + 1) % n_]
            fs.append(q)
            us += [(t_[c // n_], 1) for c in q]
    flat(m_, vs, fs, us)
    foil(m_, L_, curve((0, .40, .315, .455), (0, .70, .372, .470), (0, .985, .440, .492), 10), .085)                       # the one everybody knows
    foil(m_, L_, curve((0, .16, .765, .800), (0, .22, .782, .806), (0, .265, .796, .812), 4), .08)
    foil(m_, L_, curve((0, -.08, .785, .820), (0, -.14, .802, .826), (0, -.19, .818, .834), 4), .08)
    for sg in (1, -1):
        foil(m_, L_, curve((sg * .36, -.22, .270, .395), (sg * .88, -.44, .350, .428), (sg * 1.30, -.72, .432, .462), 10), .075)
        foil(m_, L_, curve((sg * .15, -.23, .600, .655), (sg * .26, -.32, .628, .668), (sg * .34, -.40, .654, .680), 4), .08)
        # Keels where the tail begins
        foil(m_, L_, [(sg * .07, .065, .84, .95), (sg * .13, .065, .87, .935), (sg * .150, .065, .89, .925)], .04)
    foil(m_, L_, curve((0, .05, .905, .985), (0, .46, .960, 1.012), (0, .93, 1.040, 1.062), 12), .07)
    foil(m_, L_, curve((0, .08, .905, .985), (0, -.32, .952, 1.004), (0, -.70, 1.012, 1.034), 12), .07)
    for sg in (1, -1): ball(m_, .030, (sg * .235, .085, (.5 - .078) * L_), 14)
with thing('fish_ray'):
    # Wings that beat: the shader moves it from side to side, so it lies on its flank in its own axes
    loft(fish['ray'], 1.0, [(0, .02, .02, 0), (.12, .20, .045, 0), (.35, .30, .065, 0), (.60, .16, .040, 0), (.80, .03, .018, 0), (1, .006, .006, 0)],
         [[(.10, .0, .10), (.52, .06, .36), (.95, .02, .62), (.50, .0, .60), (.12, 0, .72)], [(-.10, .0, .10), (-.52, .06, .36), (-.95, .02, .62), (-.50, .0, .60), (-.12, 0, .72)], [(.004, 0, .92), (.004, 0, 1.9), (-.004, 0, 1.9), (-.004, 0, .92)]])
with thing('whale'):
    loft(whale, 13.0, [(0, .15, .20, -.25), (.05, .85, .70, -.15), (.18, 1.25, 1.20, 0), (.40, 1.30, 1.35, .05), (.62, .80, .85, .20), (.82, .30, .36, .30), (.95, .13, .14, .32), (1, .10, .10, .32)],
         [[(.0, .32, .93), (1.75, .36, 1.10), (1.85, .36, 1.14), (.35, .32, 1.05), (0, .32, 1.03)], [(.0, .32, .93), (-1.75, .36, 1.10), (-1.85, .36, 1.14), (-.35, .32, 1.05), (0, .32, 1.03)], [(1.05, -.45, .26), (2.7, -1.35, .47), (2.55, -1.42, .52), (1.0, -.60, .35)], [(-1.05, -.45, .26), (-2.7, -1.35, .47), (-2.55, -1.42, .52), (-1.0, -.60, .35)], [(0, 1.05, .62), (0, 1.32, .69), (0, .92, .72)]])
with thing('jelly'):
    bell = [(0, .10), (.05, .096), (.10, .075), (.135, .035), (.15, -.02), (.142, -.045), (.125, -.03)]
    n = 36
    vs = [(math.sin(2 * math.pi * i / n) * r, y, math.cos(2 * math.pi * i / n) * r) for i in range(n) for r, y in bell]
    k = len(bell)
    fs = [[i * k + j, i * k + j + 1, ((i + 1) % n) * k + j + 1, ((i + 1) % n) * k + j][::-1] for i in range(n) for j in range(k - 1)]
    flat(jelly, vs, fs, [(j / k, 1) for _ in fs for j in range(4)])
    for i in range(12):
        a, r, ln, wd = i * 2 * math.pi / 12, (.13 if i % 2 else .045), (.55 if i % 2 else .38), (.006 if i % 2 else .030)
        vs = [(math.sin(a) * r + math.cos(a) * wd * s * (1 - q / 9), -.03 - ln * q / 8 , math.cos(a) * r - math.sin(a) * wd * s * (1 - q / 9)) for q in range(9) for s in (-1, 1)]
        fs = [[q * 2, q * 2 + 1, q * 2 + 3, q * 2 + 2] for q in range(8)]
        flat(jelly, vs, fs, [(c // 2 / 8, 0) for f_ in fs for c in f_])

g = np.random.default_rng(8)


def spread(name, n, near, far, size, lift=0.0, clear_=True):
    out = []
    while len(out) < n:
        a, r = g.random() * 2 * math.pi, near + (far - near) * g.random() ** 1.3
        px, pz = math.sin(a) * r * 1.2, math.cos(a) * r - 6
        if abs(px) < 6 and abs(pz) < 5.6 or clear_ and abs(px) < 1.6 and -9 < pz < 0: continue
        h = float(height(np.array([px]), np.array([pz]))[0])
        out.append([round(float(v), 3) for v in (px, h + lift, pz, g.random() * 360, g.uniform(*size))])
    scatter.append(dict(object=name + '_001', places=out))


spread('coral_a', 150, 3, 22, (.7, 2.0))
spread('coral_b', 130, 3, 22, (.7, 2.0))
spread('coral_c', 120, 3, 22, (.7, 1.9))
spread('coral_d', 90, 3, 22, (.5, 1.8))
spread('kelp_a', 170, 9, 40, (.7, 1.35), -.05)

# Lights on the outside of the hull
for s in (-1, 1): lamp('spot', (s * 2.7, 2.6, -D - .5), (.80, .96, 1.0), 44, .10, 26, 34, (s * 1.6, -1.8, -D - 8), True, 2.0, 'search')
lamp('omni', (0, 3.4, -D - 5.5), (.18, .72, .85), 26, .3, 20, shadow=False, fog=.6, name='sea', spec=0)
for s in (-1, 1): lamp('omni', (s * 9, 2.6, -1.5), (.18, .72, .85), 16, .3, 16, shadow=False, fog=.6, name='sea', spec=0)
swim = [dict(object='fish_silver_001', count=170, way='school', speed=1.1, centre=[0, .8, -11], size=[7.5, 1.9, 4.0], scale=[.8, 1.3]),
        dict(object='fish_gold_001', count=46, way='reef', speed=.45, centre=[0, -.6, -8.0], size=[7.0, 1.3, 3.0], scale=[.8, 1.6]),
        dict(object='fish_blue_001', count=34, way='reef', speed=.55, centre=[0, .2, -7.4], size=[8.0, 1.5, 2.6], scale=[.8, 1.5]),
        dict(object='fish_silver_001', count=60, way='school', speed=.9, centre=[9.5, 1.0, -2.0], size=[2.8, 1.4, 5.0], scale=[.8, 1.2]),
        dict(object='fish_gold_001', count=22, way='reef', speed=.4, centre=[-8.4, .3, -1.5], size=[2.2, 1.6, 3.6], scale=[.9, 1.5]),
        dict(object='fish_shark_001', count=1, way='patrol', speed=1.75, centre=[0, 1.15, -10.4], size=[23, .7, 6.4], scale=[1, 1]),
        dict(object='fish_ray_001', count=2, way='patrol', speed=.8, centre=[1, .4, -10], size=[10, 1.0, 3.5], scale=[.9, 1.2]),
        dict(object='whale_001', count=1, way='patrol', speed=1.6, centre=[0, 5.0, -40], size=[52, 3, 12], scale=[1, 1]),
        dict(object='jelly_001', count=11, way='drift', speed=.12, centre=[0, 2.1, -11.0], size=[13, 2.0, 5], scale=[.8, 1.7])]
extra.update(title=['Deep-sea saloon', '深海潜艇'], fog=dict(density=.045, glow=[.0010, .0120, .0165], volumetric=True), swim=swim,
             nanite=['seabed_001'] + ['reef_%03d' % (i + 1) for i in range(11)] + ['coral_%s_001' % c for c in 'abcd'], weather='bubbles')
if MODE == 'preview':
    # A few stand-ins for what swims, to judge it by.
    for s_ in swim:
        scatter.append(dict(object=s_['object'], places=[[*(c + (g.random() - .5) * w_ for c, w_ in zip(s_['centre'], s_['size'])), g.random() * 360, g.uniform(*s_['scale'])] for _ in range(s_['count'])]))
eye = (0, 1.52, 1.16)
finish('sub', [(eye, (0, 1.35, -2.0), 62), ((0, 1.6, -1.6), (0, 1.2, 3), 70), ((-1.5, 1.5, 1.6), (4, 1.4, -1.2), 65), ((1.6, 1.5, 1.4), (-4, 1.4, -1.0), 65)], exposure=1.2)
