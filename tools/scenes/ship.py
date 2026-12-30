"""The lounge of a station that circles a black hole. python ship.py TEXTURES OUT [preview|export]"""
import math

from kit import *

L, R, H = 1.0, 3.75, 3.05       # an oval room: half circles pulled apart by L each way

shell = mat('s_shell', tint=(.50, .50, .50), rough=.42)
skin = mat('s_skin', 'panel', (.95, .95, .95), .9, scale=1.0)
shell2 = mat('s_shell2', tint=(.30, .31, .33), rough=.45)
dark = mat('s_dark', 'steel', (.10, .105, .12), 1.8, scale=1.5)
steel = mat('s_steel', 'steel', (.55, .56, .58), .8, scale=1.5)
black = mat('s_black', tint=(.012, .013, .016), rough=.30)
rubber = mat('s_rubber', tint=(.025, .026, .030), rough=.75)
floor = mat('s_floor', 'carpet2' if 'carpet2' in SIZE else 'felt', (.10, .11, .15), scale=1.5)
seat = mat('s_seat', 'leather', (1.55, .62, .30))
cloth = mat('s_cloth', 'felt', (.16, .19, .26), scale=1.5)
wood = mat('s_wood', 'wood', (1.35, 1.1, .85))
copper = mat('s_copper', tint=(.70, .36, .20), rough=.26, metal=1)
warm = mat('s_warm', tint=(1, .8, .6), glow=(5.0, 3.0, 1.45))
cool = mat('s_cool', tint=(.6, .8, 1), glow=(1.2, 2.3, 3.6))
alert = mat('s_alert', tint=(1, .2, .1), glow=(7, .8, .25))
pane = mat('s_pane', tint=(.02, .03, .04), rough=.03, glass=.95, shader='glasspane', Color=[.01, .015, .02], Thick=.03)
graph = mat('s_graph', tint=(.05, .4, .5), glow=(.05, .4, .55), shader='screen', Ink=[.10, .75, 1.0], Kind=0.0, Power=2.0)
radar = mat('s_radar', tint=(.5, .25, .05), glow=(.6, .28, .06), shader='screen', Ink=[1.0, .46, .12], Kind=1.0, Power=2.2)
code = mat('s_code', tint=(.1, .5, .3), glow=(.08, .5, .28), shader='screen', Ink=[.18, 1.0, .55], Kind=2.0, Power=1.6)
space = mat('space', tint=(0, 0, 0), glow=(.02, .012, .008), shader='blackhole', Power=1.0)
leaf = mat('s_leaf', tint=(.045, .16, .035), rough=.5)
soil = mat('s_soil', tint=(.03, .02, .015), rough=1)
gold = mat('s_gold', tint=(.75, .50, .16), rough=.22, metal=1)
suit = mat('s_suit', 'felt', (2.2, 2.15, 2.0), scale=3)
panel = mat('s_solar', tint=(.012, .020, .065), rough=.18, metal=.4)
glassy = [mat('g_' + n, tint=hexa(c), rough=.06, glass=.75) if n != 'clear' else mat('g_clear', tint=(.3, .36, .35), rough=.06, glass=.9) for n, c in [('amber', '#b5651d'), ('green', '#2f6b38'), ('clear', '#cfe0dc'), ('blue', '#335f8c')]]


def oval(u, r=R):
    """A point on the wall and the way into the room. U goes round once from behind the player, towards +X."""
    way = 4 * L + 2 * math.pi * r
    s = (u % 1) * way
    h = math.pi * r
    if s < L: return Vector((s, 0, r)), Vector((0, 0, -1))
    s -= L
    if s < h: a = s / r; return Vector((L + r * math.sin(a), 0, r * math.cos(a))), Vector((-math.sin(a), 0, -math.cos(a)))
    s -= h
    if s < 2 * L: return Vector((L - s, 0, -r)), Vector((0, 0, 1))
    s -= 2 * L
    if s < h: a = s / r; return Vector((-L - r * math.sin(a), 0, -r * math.cos(a))), Vector((math.sin(a), 0, math.cos(a)))
    return Vector((-L + s - h, 0, r)), Vector((0, 0, -1))


def yaw_at(u):
    n = oval(u)[1]
    return math.degrees(math.atan2(n.x, n.z))


def sweep(m, profile, u0, u1, steps=None, ends=False):
    """PROFILE holds (into the room, up) pairs, drawn along the wall."""
    steps = steps or max(1, int((u1 - u0) * 180))
    k = len(profile)
    vs, d, w = [], [0.0], [0.0]
    for i in range(1, k): d.append(d[-1] + math.dist(profile[i], profile[i - 1]))
    last = None
    for s in range(steps + 1):
        p, n = oval(u0 + (u1 - u0) * s / steps)
        if last is not None: w.append(w[-1] + (p - last).length)
        last = p
        vs += [(p + n * a + Vector((0, b, 0)))[:] for a, b in profile]
    fs, us = [], []
    for s in range(steps):
        for j in range(k - 1):
            fs.append([s * k + j, s * k + j + 1, (s + 1) * k + j + 1, (s + 1) * k + j])
            us += [(w[s], d[j]), (w[s], d[j + 1]), (w[s + 1], d[j + 1]), (w[s + 1], d[j])]
    if ends:
        fs += [list(range(k)), [steps * k + j for j in range(k)][::-1]]
        us += [(a, b) for a, b in profile] + [(a, b) for a, b in profile[::-1]]
    put(m, vs, fs, us)


@contextmanager
def along(u, y=0.0, into=0.0):
    """At the wall, facing into the room."""
    p, n = oval(u)
    q = p + n * into
    with at((q.x, y, q.z), (0, yaw_at(u), 0)): yield


W0, W1 = .185, .815             # the window goes from here to here
# ---------------------------------------------------------------- floor and ceiling
lathe(floor, [(R - .62, 0), (0, 0)], segs=128, half=L, flat=True)
lathe(dark, [(R, .0), (R - .40, .0)], segs=128, half=L)
lathe(warm, [(R - .40, .002), (R - .425, .002)], segs=128, half=L)
lathe(steel, [(R - .425, .0), (R - .43, .006), (R - .61, .006), (R - .62, 0)], segs=128, half=L)
for k in range(48):
    p, n = oval(k / 48)
    with at((p + n * .52)[:], (0, yaw_at(k / 48), 0)): box(dark, (.012, .003, .17), (0, .0065, 0), bevel=0)
# Lines let into the carpet, pointing at the table
for k in range(24):
    p, n = oval((k + .5) / 24)
    with at((p + n * 1.25)[:], (0, yaw_at((k + .5) / 24), 0)): box(copper, (.008, .003, .95), (0, .0015, 0), bevel=0)
lathe(skin, [(1.02, H + .02), (1.35, H + .03), (2.2, H - .02), (3.0, H - .18), (3.35, H - .33)], segs=128, half=L)
lathe(dark, [(3.35, H - .33), (3.37, H - .36), (3.44, H - .36), (3.46, H - .40)], segs=128, half=L)
lathe(cool, [(3.36, H - .352), (3.43, H - .352)], segs=128, half=L)
# A shallow dome of light over the middle
lathe(black, [(0, H + .30), (.55, H + .28), (.88, H + .18), (.98, H + .03), (1.02, H + .02)], segs=96, half=L)
lathe(copper, [(1.0, H + .035), (1.0, H - .0), (1.05, H - .015), (1.10, H - .0), (1.10, H + .035)], segs=96, half=L)
for k in range(150):
    a, q = rng.uniform(0, 6.283), rng.uniform(.05, .88) ** .6
    x, z = math.sin(a) * q * .85 + rng.uniform(-L, L), math.cos(a) * q * .85
    e = math.hypot(max(0, abs(x) - L), z)
    yy = H + .285 - .10 * (e / .88) ** 2.2 if e < .8 else H + .17
    ball(cool if k % 3 else warm, rng.uniform(.0022, .006), (x, yy - .012, z), 6)

# ---------------------------------------------------------------- the great window
sweep(shell, [(.0, 0), (.0, .10), (.06, .14), (.42, .14), (.45, .17)], W0, W1)
sweep(shell2, [(.45, .17), (.455, .36), (.44, .39)], W0, W1)
sweep(shell, [(.44, .39), (.10, .39), (.03, .62), (.02, .70), (.09, .72), (.09, .75), (-.06, .76)], W0, W1)
sweep(warm, [(.075, .717), (.045, .715)], W0, W1)
sweep(pane, [(-.05, .76), (-.17, 1.35), (-.16, 1.9), (-.02, 2.50)], W0, W1)
sweep(shell, [(-.05, 2.50), (.05, 2.49), (.08, 2.53), (.10, 2.58), (.32, 2.66), (.40, 2.70)], 0, 1, 180)
sweep(dark, [(.40, 2.70), (.32, 2.68), (.30, 2.72)], 0, 1, 180)
ribs = [W0 + (W1 - W0) * k / 10 for k in range(11)]
for u in ribs:
    with thing('rib'), along(u):
        big = u in (ribs[0], ribs[-1])
        w = .11 if big else .055
        pts = [(.02, .70), (-.05, .76), (-.17, 1.35), (-.16, 1.9), (-.02, 2.50), (.06, 2.56)]
        for (a, b), (c, d_) in zip(pts, pts[1:]):
            ln = math.hypot(c - a, d_ - b)
            box(shell2, (w * 2, ln + .03, .12), (0, (b + d_) / 2, (a + c) / 2 + .015), (math.degrees(math.atan2(c - a, d_ - b)), 0, 0), bevel=.018, seg=3)
            box(black, (.012, ln, .01), (0, (b + d_) / 2, (a + c) / 2 + .078), (math.degrees(math.atan2(c - a, d_ - b)), 0, 0), bevel=0)
        for yy in (.86, 2.38):
            for s in (-1, 1): lathe(steel, [(.007, 0), (.006, .004), (0, .005)], (s * w * .6, yy, (.0 if yy < 1 else -.05) + .055), (90, 0, 0), 10)
# Seats under the window
for k in range(10):
    if k in (4, 5): continue
    u0, u1 = ribs[k] + .004, ribs[k + 1] - .004
    n = 5
    for q in range(n):
        a, b = u0 + (u1 - u0) * q / n, u0 + (u1 - u0) * (q + 1) / n
        ln = (oval(a, R - .27)[0] - oval(b, R - .27)[0]).length
        with along((a + b) / 2, .39, .26): cushion(seat, (ln - .004, .35, .035), (0, 0, 0), (-90, 0, 0), puff=.045)
        with along((a + b) / 2, .56, .045): cushion(seat, (ln - .004, .20, .02), (0, 0, 0), (-12, 0, 0), puff=.035)
for u, m, s in ((ribs[1] + .03, cloth, 12), (ribs[8] + .02, copper, -10), (ribs[2] + .045, copper, 8)):
    with along(u, .60, .22), thing('pillow'):
        cloth2 = m if m is cloth else cloth
        cushion(cloth2, (.30, .27, .015), (0, 0, 0), (-18, s, 0), puff=.05)
        cushion(cloth2, (.30, .27, .015), (0, 0, 0), (18, s + 180, 0), puff=.04)

# Two places to work, left and right of the middle of the window
for s, m1, m2 in ((-1, radar, graph), (1, graph, code)):
    with thing('console'), at((s * .62, 0, -R + .52), (0, 0, 0)):
        box(shell, (1.05, .56, .34), (0, .40, -.10), bevel=.04, seg=4)
        box(black, (1.02, .035, .50), (0, .735, .02), (14, 0, 0), bevel=.012, seg=3)
        for x, w, m in ((-.27, .40, m1), (.24, .46, m2)):
            with at((x, .757, .02), (-76, 0, 0)): picture(m, w, .34)
        for k in range(9): box([alert, warm, cool][k % 3] if k % 2 == 0 else steel, (.022, .008, .014), (-.4 + k * .1, .690, .245), (14, 0, 0), bevel=.002)
        lathe(copper, [(0, 0), (.02, 0), (.02, .018), (.016, .022), (0, .022)], (.50, .74, .10), segs=20)

# ---------------------------------------------------------------- behind the player: a wall that is lived in
sweep(skin, [(0, 0), (0, .10), (.05, .12), (.05, 2.44), (.0, 2.50)], W1, 1 + W0)
sweep(cool, [(.035, .105), (.052, .118)], W1, 1 + W0)
back = [W1 + (1 + W0 - W1) * k / 8 for k in range(9)]
for u in back[1:-1]:
    with along(u, 1.28, .06): box(shell2, (.05, 2.34, .035), bevel=.01, seg=3)
# The way out, right behind
with along(0, 0, .055), thing('door'):
    box(shell2, (1.50, 2.36, .10), (0, 1.18, 0), bevel=.05, seg=4)
    for s in (-1, 1):
        box(shell, (.55, 2.02, .05), (s * .285, 1.05, .045), bevel=.03, seg=4)
        box(black, (.16, .62, .012), (s * .285, 1.48, .070), bevel=.03, seg=4)
        box(copper, (.022, .34, .03), (s * .045, 1.02, .080), bevel=.008)
        box(warm, (.02, 1.9, .012), (s * .66, 1.10, .052), bevel=.004)
        for k in range(4): box(alert if k % 2 else black, (.13, .035, .006), (s * .285, .16 + k * .055, .070), (0, 0, 32), bevel=0)
    box(black, (.9, .13, .03), (0, 2.22, .05), bevel=.02, seg=3)
    with at((0, 2.22, .068)): picture(code, .60, .10)
# Beside it, shelves of bottles on one side and a garden on the other
with along(back[2] + .012, 0, .05), thing('shelf'):
    box(black, (1.12, 1.55, .04), (0, 1.42, .0), bevel=.03, seg=4)
    box(wood, (1.18, .86, .36), (0, .45, .16), bevel=.03, seg=4)
    box(black, (1.24, .03, .42), (0, .90, .17), bevel=.01)
    for k in range(3): box(copper, (.09, .012, .02), (-.38 + k * .38, .70, .345), bevel=.004)
    for y in (1.18, 1.52, 1.86):
        box(steel, (1.06, .014, .17), (0, y, .09), bevel=.003)
        box(warm, (1.0, .006, .008), (0, y - .010, .025), bevel=0)
        x = -.46
        while x < .46:
            r, h = rng.uniform(.024, .038), rng.uniform(.13, .24)
            m = rng.choice(glassy)
            lathe(m, [(0, 0), (r, 0), (r * 1.05, .01), (r, h * .55), (r * .45, h * .72), (r * .40, h), (0, h)], (x, y + .008, .09), segs=20)
            lathe(copper, [(r * .43, h - .02), (r * .43, h + .006), (0, h + .007)], (x, y + .008, .09), segs=14)
            x += r * 2 + rng.uniform(.02, .06)
    with thing('machine'), at((.28, .915, .17)):
        box(steel, (.34, .34, .26), (0, .17, 0), bevel=.05, seg=5)
        box(black, (.26, .15, .02), (0, .14, .125), bevel=.02, seg=3)
        pipe(copper, [(-.05, .24, .13), (-.05, .24, .17), (-.05, .19, .17)], .010)
        with at((.07, .27, .132)): picture(radar, .08, .08)
    for x in (-.40, -.30, -.20): lathe(glassy[2], [(0, .006), (.026, .004), (.030, .09), (.033, .09), (.029, 0), (0, 0)][::-1], (x, .916, .20), segs=20)
with along(back[6] - .012, 0, .05), thing('garden'):
    box(black, (1.12, 1.62, .05), (0, 1.45, 0), bevel=.03, seg=4)
    box(wood, (1.18, .60, .36), (0, .32, .16), bevel=.03, seg=4)
    box(cool, (1.0, .010, .02), (0, 2.21, .06), bevel=0)
    for row in range(4):
        y = .70 + row * .40
        box(shell2, (1.06, .10, .15), (0, y, .09), bevel=.03, seg=4)
        box(soil, (1.0, .01, .10), (0, y + .048, .09), bevel=0)
        for k in range(11):
            x = -.47 + k * .094 + rng.uniform(-.02, .02)
            for b in range(9):
                a, ln, up_ = rng.uniform(0, 6.283), rng.uniform(.07, .17), rng.uniform(.4, 1.2)
                dx, dz = math.sin(a), abs(math.cos(a)) * .8 + .1
                wd = rng.uniform(.010, .022)
                grid(leaf, 2, 5, lambda u, v: (x + dx * ln * v + (u - .5) * wd * math.sin(math.pi * min(1, v + .12)) * dz * 2, y + .05 + up_ * ln * v * (1.35 - v), .09 + dz * ln * v - (u - .5) * wd * math.sin(math.pi * min(1, v + .12)) * dx * 2))
# Screens and an old space suit near the ends of the window
for u, ms in ((back[1] - .025, (graph, radar)), (back[7] + .025, (code, graph))):
    with along(u, 0, .06), thing('board'):
        box(black, (.62, 1.02, .05), (0, 1.52, .0), bevel=.03, seg=4)
        with at((0, 1.76, .027)): picture(ms[0], .54, .40)
        with at((0, 1.28, .027)): picture(ms[1], .40, .40)
with along(back[7] - .014, 0, .30), thing('suit'):
    lathe(steel, [(0, 0), (.20, 0), (.20, .02), (.03, .04), (.03, .5)], segs=36)
    lathe(suit, [(.0, .55), (.13, .56), (.17, .75), (.16, .95), (.19, 1.2), (.17, 1.38), (.10, 1.45), (0, 1.46)], segs=36)
    box(suit, (.34, .50, .16), (0, 1.16, -.17), bevel=.05, seg=5)
    for s in (-1, 1): pipe(suit, [(s * .17, 1.33, 0), (s * .27, 1.10, .03), (s * .24, .82, .10)], .062, 16, bend=.12)
    box(shell2, (.17, .11, .05), (0, 1.17, .175), bevel=.015, seg=3)
    for k in range(3): box([alert, cool, warm][k], (.02, .012, .01), (-.045 + k * .045, 1.19, .20), bevel=.002)
    lathe(copper, [(.115, 1.44), (.13, 1.45), (.13, 1.48), (.115, 1.49)], segs=40)
    ball(shell, .155, (0, 1.61, 0), 36)
    with at((0, 1.615, .028)): ball(gold, .140, (0, 0, 0), 36)

# ---------------------------------------------------------------- over the table: a ring of light on four rods
with thing('ringlight'):
    lathe(black, [(.50, 2.30), (.56, 2.30), (.575, 2.315), (.575, 2.36), (.56, 2.375), (.50, 2.375), (.485, 2.36), (.485, 2.315), (.50, 2.30)], segs=96, half=.42)
    lathe(warm, [(.505, 2.298), (.555, 2.298)], segs=96, half=.42)
    lathe(copper, [(.576, 2.33), (.580, 2.333), (.580, 2.342), (.576, 2.345)], segs=96, half=.42)
    for x in (-.7, .7):
        for z in (-.3, .3): pipe(steel, [(x, 2.37, z), (x * 1.05, H + .1, z)], .005, 8)
lamp('spot', (0, 2.28, 0), (1.0, .84, .66), 2.5, .22, 5.5, 66, (0, 0, 0), True, .6, 'lamp')
for u in (.02, .13, .25, .37, .5, .63, .75, .87, .98):
    p, n = oval(u)
    q = p + n * .75
    lamp('omni', (q.x, 2.45, q.z), (.72, .86, 1.0), .42, .03, 4.2, shadow=False, fog=.1, name='cove', spec=0)
for s in (-1, 1): lamp('omni', (s * 1.6, 1.5, R - .9), (1.0, .72, .46), .55, .03, 3.2, shadow=False, fog=.1, name='shelf', spec=0)

# ---------------------------------------------------------------- outside
with thing('space'): ball(space, 900, (0, 1.5, 0), 48)
with thing('boom'), at((-13, -3.5, -26), (0, 28, 6)):
    for y in (-.5, .5):
        for z in (-.5, .5): pipe(steel, [(-20, y, z), (16, y, z)], .05, 8)
    for k in range(36):
        x = -20 + k
        pipe(steel, [(x, -.5, -.5), (x + 1, .5, -.5)], .025, 6)
        pipe(steel, [(x, .5, .5), (x + 1, -.5, .5)], .025, 6)
        pipe(steel, [(x, -.5, .5), (x, -.5, -.5)], .025, 6)
    for x in (-17, -11, -5):
        for s in (-1, 1):
            box(panel, (4.6, .05, 9.0), (x, 0, s * 5.6), (0, 0, 0), bevel=.01)
            for k in range(7): box(gold, (4.62, .06, .035), (x, 0, s * (1.3 + k * 1.43)), bevel=0)
    lathe(shell, [(0, 0), (1.5, .0), (1.8, .5), (1.8, 4.4), (1.4, 5.2), (.8, 5.4), (.8, 5.9), (0, 5.9)], (16, 0, 0), (0, 0, -90), 40)
    for k in range(5): lathe(warm, [(.18, 0), (0, .02)], (17.2 + k * .7, .8, 1.62), (62, 0, 0), 16)
    ball(alert, .12, (22.4, 0, 0), 10)
    ball(alert, .12, (-20, 0, 0), 10)
extra.update(title=['Black hole station', '黑洞空间站'], fog=dict(density=.006, glow=[0, 0, 0]),
             sky=dict(sun=[.16, .10, -1.0], lux=2.4, color=[1.0, .60, .30], atmosphere=False))
eye = (0, 1.52, 1.16)


def hole(t):
    s = bpy.data.lights.new('sun', 'SUN')
    s.energy, s.color, s.angle = 2.4, (1, .60, .30), .1
    o = bpy.data.objects.new('sun', s)
    o.rotation_euler = up((.16, .10, -1.0)).to_track_quat('Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o)
    if MODE == 'preview': bpy.data.objects['space_001'].visible_shadow = False


finish('ship', [(eye, (0, 1.35, -2.0), 62), ((0, 1.6, -1.6), (0, 1.2, 3), 70), ((-1.5, 1.5, 1.2), (4, 1.2, -1.4), 65), ((1.6, 1.5, -1.0), (-4, 1.2, 1.6), 65)], exposure=.7, world=hole)
