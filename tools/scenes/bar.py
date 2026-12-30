"""The basement bar. python bar.py TEXTURES OUT [preview|export]"""
import math

from kit import *
from fixtures import pub_shade

W, D, H = 4.2, 3.9, 3.25       # half width, half depth, height

wood = mat('wood', 'wood')
trim = mat('trim', 'wood', (.62, .55, .5), 1.1)
floor = mat('floor', 'floor')
brick = mat('brick', 'brick')
plaster = mat('plaster', 'plaster', hexa('#5f8574', 1.5))
ceil = mat('ceil', 'plaster', hexa('#6b5a4c', .9))
leather = mat('leather', 'leather')
green = mat('green', 'leather', (.18, .75, .42))
brass = mat('brass', 'brass')
iron = mat('iron', 'steel', (.22, .2, .19), 1.1, scale=2)
carpet = mat('carpet', 'carpet', (.62, .55, .55), scale=1.7)
stone = mat('stone', 'rock', (1.1, 1.0, .92), scale=1.6)
black = mat('black', tint=(.012, .011, .010), rough=.35)
paper = mat('paper', tint=(.60, .52, .38), rough=.9)
shade_ = mat('shade', tint=(.75, .55, .32), rough=.8, glow=(1.9, .98, .40))
strip = mat('strip', tint=(1, .8, .5), glow=(9, 4.6, 1.5))
night = mat('night', tint=(.02, .03, .05), rough=.05, glow=(.10, .14, .24), shader='street', Power=1.6)
ember = mat('ember', tint=(.02, .01, .01), rough=1, glow=(2.6, .6, .08), shader='flicker', Power=5.0)
flame = mat('flame', tint=(0, 0, 0), glow=(3, 1, .2), glass=.6, shader='fire', Power=5.0)
tubes = [mat('tube%d' % i, tint=(.2, .2, .2), glow=g) for i, g in enumerate([(5, 1.7, .25), (.4, 3.4, 2.6), (5, .5, .9)])]
juke = mat('jukeglass', tint=(.9, .6, .3), rough=.2, glow=(1.6, .85, .32))
mirror = mat('mirror', tint=(.42, .38, .34), rough=.42, metal=1)
glassy = [mat('g_' + n, tint=hexa(c), rough=.06, glass=.75) if n != 'clear' else mat('g_clear', tint=(.3, .36, .35), rough=.06, glass=.9) for n, c in [('amber', '#b5651d'), ('green', '#2f6b38'), ('clear', '#cfe0dc'), ('red', '#7d1f1c'), ('blue', '#335f8c'), ('brown', '#4d2a12')]]
labels = [mat('l_' + n, tint=hexa(c), rough=.85) for n, c in [('cream', '#d8c9a0'), ('black', '#17140f'), ('red', '#7a1d18'), ('gold', '#a8822f')]]
art = [mat('art%d' % i, 'art%d' % i, rough=.6) for i in range(5)]
cloth = [mat('coat%d' % i, 'felt', c) for i, c in enumerate([(.42, .27, .14), (.05, .07, .13)])]
books = [mat('b%d' % i, 'leather', hexa(c, 3), scale=2) for i, c in enumerate(['#8a3a28', '#3f6a55', '#48587f', '#a8843f', '#6b3350'])]

# ---------------------------------------------------------------- the room
grid(floor, 1, 1, lambda u, v: ((u - .5) * 2 * W, 0, (.5 - v) * 2 * D))
grid(ceil, 1, 1, lambda u, v: ((u - .5) * 2 * W, H, (v - .5) * 2 * D))
grid(brick, 1, 1, lambda u, v: ((u - .5) * 2 * W, v * H, -D))
grid(brick, 1, 1, lambda u, v: (-W, v * H, (.5 - u) * 2 * D))
grid(plaster, 1, 1, lambda u, v: (W, v * H, (u - .5) * 2 * D))
grid(plaster, 1, 1, lambda u, v: ((.5 - u) * 2 * W, v * H, D))

skirt = [(.0, .0), (.030, .0), (.030, .11), (.022, .125), (.014, .15), (.0, .155)]
rail = [(0, .98), (.018, .985), (.030, 1.0), (.052, 1.012), (.052, 1.032), (.034, 1.040), (0, 1.045)]
crown = [(0, H - .16), (.02, H - .155), (.03, H - .13), (.07, H - .07), (.12, H - .035), (.13, H), (0, H)]
walls = [((-W, 0, -D), (W, 0, -D), (0, 0, 1)), ((-W, 0, D), (-W, 0, -D), (1, 0, 0)), ((W, 0, -D), (W, 0, D), (-1, 0, 0)), ((W, 0, D), (-W, 0, D), (0, 0, -1))]
for i, (a, b, o) in enumerate(walls):
    moulding(trim, skirt, a, b, o)
    moulding(trim, crown, a, b, o)
    if i > 1: moulding(wood, rail, a, b, o)


def panelling(a, b, o, gaps=()):
    """Raised panels between two points on the floor."""
    a, b, o = Vector(a), Vector(b), Vector(o)
    L = (b - a).length
    t = (b - a) / L
    yaw = math.degrees(math.atan2(o.x, o.z))
    n = round(L / .62)
    for k in range(n):
        c = (k + .5) * L / n
        if any(lo < c < hi for lo, hi in gaps): continue
        with thing('panel'), at(a + t * c + o * .004, (0, yaw, 0)):
            w = L / n
            box(wood, (w, .84, .012), (0, .565, 0), bevel=.001)
            for x in (-1, 1): box(trim, (.075, .84, .022), (x * (w / 2 - .0375), .565, .010), bevel=.004)
            for y in (.19, .945): box(trim, (w - .15, .075, .022), (0, y, .010), bevel=.004)
            box(wood, (w - .24, .58, .018), (0, .567, .010), bevel=.014, seg=3)


panelling((W, 0, -D), (W, 0, D), (-1, 0, 0))
panelling((W, 0, D), (-W, 0, D), (0, 0, -1), gaps=[(W - 1.0, W + 1.0)])

# Beams, with cross pieces and an iron pipe
for x in (-3.1, -1.55, 1.55, 3.1): box(wood, (.20, .24, 2 * D), (x, H - .12, 0), bevel=.012, seg=3)
for z in (-2.5, 0, 2.5): box(trim, (2 * W, .13, .13), (0, H - .065, z), bevel=.01)
pipe(iron, [(-W + .11, 0, 2.2), (-W + .11, 2.78, 2.2), (-W + .11, 2.78, -D + .1)], .045)
pipe(iron, [(-W + .09, 2.62, D - .1), (-W + .09, 2.62, -1.8), (-W + .09, 1.0, -1.8), (-W + .2, 1.0, -1.8)], .024)
for z in (-3, -1.2, .6): lathe(iron, [(.052, -.03), (.060, -.03), (.060, .03), (.052, .03)], (-W + .11, 2.78, z), (90, 0, 0), 16)
lathe(iron, [(.001, -.012), (.07, -.012), (.075, 0), (.07, .012), (.001, .012)], (-W + .22, 1.0, -1.8), (0, 0, 90), 24)

# The rug under the table
grid(carpet, 60, 40, lambda u, v: ((u - .5) * 5.2, .006 + .0025 * math.sin(u * 23) * math.sin(v * 17), (.5 - v) * 3.9))
for s in (-1, 1): box(trim, (.02, .006, 3.9), (s * 2.6, .006, 0), bevel=.002)

# ---------------------------------------------------------------- behind the bar
Z = -D + .02
box(wood, (5.2, .92, .46), (0, .46, Z + .23), bevel=.006)
box(wood, (5.3, .05, .52), (0, .945, Z + .25), bevel=.012, seg=3)
for k in range(8): box(trim, (.56, .66, .02), (-2.24 + k * .64, .47, Z + .465), bevel=.012)
for k in range(8): ball(brass, .012, (-2.24 + k * .64 + .22, .62, Z + .485))
grid(mirror, 1, 1, lambda u, v: ((u - .5) * 5.0, .97 + v * 1.25, Z + .02))
for x in (-2.58, -.88, .88, 2.58):
    box(trim, (.13, 1.36, .30), (x, 1.65, Z + .16), bevel=.008)
    box(wood, (.06, 1.10, .02), (x, 1.62, Z + .318), bevel=.008)
    lathe(wood, [(.075, 0), (.085, .01), (.085, .03), (.062, .05), (.062, .06)], (x, .97, Z + .25), segs=4)
box(trim, (5.5, .10, .42), (0, 2.37, Z + .20), bevel=.01)
moulding(wood, [(.41, 2.42), (.44, 2.43), (.46, 2.47), (.50, 2.50), (.50, 2.53), (0, 2.53)], (-2.75, 0, Z), (2.75, 0, Z), (0, 0, 1))
shelves = [.97, 1.40, 1.83]
for y in shelves[1:]:
    box(wood, (5.05, .032, .28), (0, y - .016, Z + .15), bevel=.005)
    box(brass, (5.05, .010, .006), (0, y + .045, Z + .285), bevel=.002)
for y in shelves: box(strip, (4.9, .010, .014), (0, y + .006, Z + .036), bevel=0)

SHAPES = [
    [(.001, 0), (.036, 0), (.039, .004), (.039, .15), (.036, .166), (.022, .190), (.0135, .208), (.0125, .27), (.0155, .272), (.0155, .286), (.012, .288)],
    [(.001, 0), (.047, 0), (.051, .006), (.052, .11), (.047, .132), (.030, .155), (.016, .172), (.0135, .22), (.0175, .222), (.0175, .246), (.013, .248)],
    [(.001, 0), (.033, 0), (.036, .004), (.036, .185), (.031, .212), (.018, .245), (.0125, .265), (.0115, .32), (.0145, .322), (.0145, .336), (.011, .338)],
    [(.001, 0), (.041, 0), (.052, .04), (.054, .08), (.046, .118), (.028, .145), (.016, .162), (.014, .20), (.024, .205), (.024, .236), (.015, .240)],
    [(.001, 0), (.040, 0), (.043, .005), (.041, .09), (.037, .13), (.043, .17), (.036, .195), (.016, .215), (.014, .26), (.018, .262), (.018, .28), (.012, .282)]]


def bottle(x, y, z, k=None):
    k = rng.randrange(5) if k is None else k
    g = rng.choice(glassy)
    s = rng.uniform(.95, 1.16)
    with at((x, y, z), (0, rng.uniform(0, 360), 0), s):
        lathe(g, SHAPES[k], segs=20)
        top = SHAPES[k][-1]
        lathe(rng.choice([black, brass, labels[2]]), [(top[0] + .003, top[1] - .022), (top[0] + .003, top[1] + .004), (.001, top[1] + .005)], segs=14)
        if rng.random() < .85 and k != 3:
            r = [.0395, .0525, .0365, 0, .0425][k] + .0004
            lo = .03 + (.0 if k != 4 else .0)
            lathe(rng.choice(labels), [(r, lo), (r, lo + rng.uniform(.045, .075))], segs=20, arc=.7)
            lathe(labels[3], [(r + .0003, lo + .01), (r + .0003, lo + .013)], segs=20, arc=.7)


for y in shelves:
  for lo in (-2.45, -.88, .88):
   x = lo
   with thing('bottles'):
    while x < min(2.45, lo + 1.65):
        if min(abs(x - c) for c in (-.88, .88)) > .12 and rng.random() > .06: bottle(x, y + (.014 if y > 1 else 0), Z + .17 + rng.uniform(-.03, .05))
        x += rng.uniform(.105, .15)

# The counter
B = -2.42
box(wood, (5.4, .075, .66), (0, 1.09, B), bevel=.022, seg=4)
box(trim, (5.16, 1.05, .42), (0, .525, B - .02), bevel=.004)
box(brass, (5.42, .012, .012), (0, 1.045, B + .325), bevel=.003)
for k in range(9):
    x = -2.28 + k * .57
    box(wood, (.47, .74, .03), (x, .60, B + .195), bevel=.006)
    cushion(green, (.38, .60, .010), (x, .60, B + .212), puff=.028, tuft=(2, 4), button=brass)
    if k < 8: lathe(wood, [(.030, .16), (.034, .18), (.024, .22), (.020, .6), (.024, .98), (.034, 1.02), (.036, 1.05)], (x + .285, 0, B + .205), segs=16)
moulding(trim, skirt, (-2.6, 0, B + .19), (2.6, 0, B + .19), (0, 0, 1))
pipe(brass, [(-2.62, .19, B + .24), (-2.62, .19, B + .42), (2.62, .19, B + .42), (2.62, .19, B + .24)], .02)
for x in (-1.75, 0, 1.75): pipe(brass, [(x, .19, B + .42), (x, .10, B + .36), (x, .0, B + .36)], .012)
# On it: taps, glasses, a till, a lamp
with thing('set'), at((-.9, 1.128, B + .02)):
    lathe(brass, [(.001, 0), (.085, 0), (.085, .012), (.040, .03), (.030, .05), (.030, .30), (.045, .32), (.045, .34), (.001, .35)])
    pipe(brass, [(-.24, .30, 0), (.24, .30, 0)], .035, 20)
    for x in (-.18, 0, .18):
        pipe(brass, [(x, .30, .02), (x, .31, .12), (x, .24, .13)], .010)
        lathe(black, [(.008, .33), (.011, .36), (.018, .44), (.015, .50), (.001, .51)], (x, 0, 0), segs=14)
for x in (.55, .68, .81, .62, .75):
    z = B - .1 if x in (.62, .75) else B + .02
    lathe(glassy[2], [(.028, 0), (.030, .002), (.036, .11), (.034, .11), (.028, .01), (.001, .008)], (x, 1.128, z), segs=20)
with thing('set'), at((1.55, 1.128, B)):
    box(iron, (.36, .16, .30), (0, .08, 0), bevel=.02, seg=3)
    box(brass, (.34, .20, .16), (0, .24, -.05), bevel=.03, seg=4)
    box(paper, (.20, .07, .01), (0, .29, .032), bevel=.002)
    for r in range(3):
        for c in range(6): lathe(paper, [(.001, .012), (.010, .010), (.011, 0)], (-.12 + c * .048, .165 + r * .0, .06 + r * .032), segs=10)
for x in (-1.75, 2.2):
    with thing('lamp'), at((x, 1.128, B - .05)):
        lathe(brass, [(.001, 0), (.075, 0), (.078, .01), (.030, .03), (.014, .06), (.012, .26), (.018, .28), (.001, .29)], segs=28)
        lathe(shade_, [(.095, .22), (.060, .36), (.058, .36), (.093, .22)], segs=32)
# Glasses hung from two racks, so the sign can be seen between them
for c in (-1.62, 1.62):
    box(trim, (.95, .03, .34), (c, 2.42, B), bevel=.006)
    for x in (c - .4, c + .4): pipe(brass, [(x, 2.43, B), (x, H, B)], .008)
    with thing('glasses'):
        for i in range(6):
            for z in (-.1, .1): lathe(glassy[2], [(.032, 0), (.030, -.003), (.004, -.008), (.0035, -.07), (.010, -.078), (.032, -.10), (.036, -.13), (.031, -.165)], (c - .375 + i * .15, 2.40, B + z), segs=18)


def stool(x, z):
    with thing('stool'), at((x, 0, z)):
        lathe(brass, [(.001, 0), (.17, 0), (.175, .010), (.17, .018), (.05, .035), (.026, .06), (.022, .10), (.022, .64), (.045, .67), (.10, .69)], segs=36)
        lathe(brass, [(.150, .25), (.158, .242), (.166, .25), (.158, .258), (.150, .25)], segs=32)
        for a in range(4): pipe(brass, [(0, .25, 0), (.155 * math.sin(a * math.pi / 2), .25, .155 * math.cos(a * math.pi / 2))], .006)
        lathe(leather, [(.10, .69), (.165, .692), (.178, .705), (.182, .73), (.175, .755), (.14, .772), (.06, .780), (.001, .781)], segs=40)
        lathe(brass, [(.1815, .712), (.185, .715), (.185, .722), (.1815, .725)], segs=40)


for x in (-2.2, -1.35, 1.35, 2.2): stool(x, B + .66)

# ---------------------------------------------------------------- left: window, radiator, door
with thing('set'), at((-W, 2.05, -.5), (0, 90, 0)):
    grid(night, 1, 1, lambda u, v: ((u - .5) * 1.9, (v - .5) * .74, .012))
    for x in (-.96, -.32, .32, .96): box(iron, (.045, .82, .07), (x, 0, .03), bevel=.004)
    for y in (-.39, 0, .39): box(iron, (1.96, .04, .06), (0, y, .03), bevel=.004)
    box(stone, (2.2, .09, .22), (0, -.47, .08), bevel=.012)
    box(stone, (2.2, .14, .12), (0, .48, .04), bevel=.012)
    for x in (-.7, -.45, .75): bottle(x, -.425, .11)
with thing('set'), at((-W + .02, .12, -.5), (0, 90, 0)):
    for k in range(15):
        with at((-.63 + k * .09, 0, .10)):
            pipe(iron, [(0, .04, -.045), (0, .72, -.045), (0, .72, .045), (0, .04, .045)], .022, 10, bend=.05)
    for y in (.06, .70): pipe(iron, [(-.70, y, .10), (.70, y, .10)], .018, 10)
    for x in (-.6, .6): box(iron, (.05, .14, .13), (x, -.05, .10), bevel=.01)
with thing('set'), at((-W + .01, 0, 1.35), (0, 90, 0)):
    box(trim, (.12, 2.16, .10), (-.51, 1.08, .03), bevel=.01)
    box(trim, (.12, 2.16, .10), (.51, 1.08, .03), bevel=.01)
    box(trim, (1.26, .16, .12), (0, 2.22, .03), bevel=.012)
    box(wood, (.90, 2.12, .05), (0, 1.06, .02), bevel=.004)
    for y, h in ((.50, .70), (1.45, .95)):
        for x in (-.2, .2): box(wood, (.32, h, .03), (x, y, .045), bevel=.013, seg=3)
    ball(brass, .032, (.36, 1.02, .09))
    lathe(brass, [(.001, .05), (.03, .05), (.032, .045)], (.36, 1.02, 0), (90, 0, 0), 20)
    box(brass, (.80, .16, .004), (0, .11, .048), bevel=.001)
# Coats by the door
with thing('set'), at((-W + .02, 1.72, 2.75), (0, 90, 0)):
    box(trim, (1.0, .10, .03), (0, 0, .015), bevel=.006)
    for x in (-.4, -.13, .13, .4): pipe(brass, [(x, .0, .03), (x, -.01, .09), (x, .05, .11)], .007)
    for x, m, k in ((-.4, cloth[0], 1.0), (.13, cloth[1], .86)):
        def coat(u, v, x=x, k=k):
            a = u * 2 * math.pi
            d = v ** .8
            fold = 1 + .20 * d * math.sin(a * 7 + x * 9 + d * 2) + .08 * d * math.sin(a * 11 + 1)
            w = (.035 + .20 * min(1, v * 5) ** .6 + .05 * d) * k
            t = (.03 + .055 * min(1, v * 4) + .05 * d) * k
            return (x + math.sin(a) * w * fold, .04 - 1.08 * v * k - .07 * abs(math.sin(a)) * min(1, v * 6), max(.012, .085 + math.cos(a) * t * fold))
        grid(m, 72, 24, coat, scale=6, flip=True)
    lathe(cloth[0], [(.16, .05), (.10, .055), (.095, .10), (.075, .14), (.001, .145)], (.4, .0, .12), (-40, 0, 0), 28)

# ---------------------------------------------------------------- right: booths, pictures, jukebox
def booth(z):
    with thing('booth'), at((W - .03, 0, z), (0, -90, 0)):
        box(trim, (1.75, .40, .52), (0, .20, .28), bevel=.008)
        with at((0, .42, .30), (-90, 0, 0)): cushion(leather, (1.72, .52, .07), puff=.05, tuft=None)
        with at((0, .82, .10), (-6, 0, 0)):
            box(trim, (1.75, .82, .06), (0, .0, -.03), bevel=.012)
            cushion(leather, (1.70, .74, .05), puff=.05, tuft=(7, 3), button=brass)
        box(wood, (1.80, .06, .12), (0, 1.25, .04), bevel=.02, seg=4)
        for x in (-.9, .9): box(wood, (.07, 1.27, .58), (x, .635, .29), bevel=.02, seg=3)


booth(1.9)
booth(-.15)
with thing('set'), at((W - .92, 0, 1.9)):
    lathe(wood, [(.001, .74), (.33, .74), (.36, .75), (.365, .765), (.355, .78), (.001, .78)], segs=56)
    lathe(iron, [(.26, 0), (.26, .02), (.05, .05), (.035, .10), (.035, .66), (.09, .72), (.20, .74)], segs=36)
    lathe(brass, [(.001, 0), (.055, 0), (.055, .008), (.02, .02), (.018, .05), (.022, .055)], (.05, .78, .05), segs=24)
    lathe(paper, [(.011, .05), (.011, .15), (.001, .153)], (.05, .78, .05), segs=14)
    lathe(strip, [(.001, 0), (.004, .008), (.003, .018), (.0005, .030)], (.05, .937, .05), segs=10)
with thing('set'), at((W - .36, 0, -2.35), (0, -90, 0)):
    box(wood, (.92, .96, .54), (0, .48, 0), bevel=.03, seg=4)
    lathe(wood, [(.001, -.27), (.46, -.27), (.46, .27), (.001, .27)], (0, .96, 0), (90, 0, 0), 64)
    for k in range(3):
        r = [.405, .362, .322][k]
        pts = [(-r, .16, .285), (-r, .96, .285)] + [(-r * math.cos(math.pi * i / 16), .96 + r * math.sin(math.pi * i / 16), .285) for i in range(1, 16)] + [(r, .96, .285), (r, .16, .285)]
        pipe(tubes[k], pts, .013, 10, bend=.02)
    lathe(juke, [(.27, .0), (.001, .012)], (0, .96, .272), (90, 0, 0), 48)
    box(brass, (.58, .05, .05), (0, .70, .28), bevel=.012)
    box(black, (.56, .46, .02), (0, .42, .272), bevel=.004)
    for k in range(11): box(brass, (.014, .44, .018), (-.25 + k * .05, .42, .284), bevel=.004)
    for k in range(12): box(paper, (.035, .014, .012), (-.2 + (k % 6) * .08, .655 + .0, .30), bevel=.003) if k < 6 else None


def frame(pos, yaw, w, h, m, inside):
    with thing('frame'), at(pos, (0, yaw, rng.uniform(-1.2, 1.2))):
        for s in (-1, 1):
            box(m, (.045, h + .09, .035), (s * (w / 2 + .022), 0, .012), bevel=.010, seg=3)
            box(m, (w + .09, .045, .035), (0, s * (h / 2 + .022), .012), bevel=.010, seg=3)
        box(paper, (w, h, .006), (0, 0, .004), bevel=0)
        picture(inside, w - .08, h - .08, (0, 0, .0085))


frame((W - .012, 1.95, .85), -90, .62, .46, brass, art[0])
frame((W - .012, 2.0, -1.2), -90, .44, .60, trim, art[1])
frame((W - .012, 1.85, 3.05), -90, .50, .66, trim, art[2])
frame((-W + .012, 1.75, -2.75), 90, .46, .62, trim, art[3])


def sconce(x, y, z, yaw):
    with thing('sconce'), at((x, y, z), (0, yaw, 0)):
        lathe(brass, [(.001, .018), (.045, .014), (.055, 0)], (0, 0, 0), (90, 0, 0), 28)
        pipe(brass, [(0, 0, .01), (0, -.03, .11), (0, .05, .13)], .008)
        lathe(shade_, [(.075, .04), (.048, .17), (.046, .17), (.073, .04)], (0, 0, .13), segs=32)
        lamp('omni', (0, .10, .16), (1, .60, .28), 1.15, .04, 4.6, shadow=False, fog=.4, name='sconce', spec=.3)


sconce(W, 1.75, 1.42, -90)
sconce(W, 1.75, 2.42, -90)
sconce(W, 1.75, -.68, -90)
sconce(-1.75, 1.85, D, 180)
sconce(1.75, 1.85, D, 180)
for z in (-1.95, 1.15, 2.75): sconce(-W, 1.80, z, 90)

# ---------------------------------------------------------------- front: fireplace and books
with at((0, 0, D), (0, 180, 0)):
    for s in (-1, 1): box(stone, (.30, 1.22, .42), (s * .72, .61, .21), bevel=.02, seg=3)
    box(stone, (1.74, .28, .42), (0, 1.10, .21), bevel=.02, seg=3)
    box(brick, (1.74, 2.0, .30), (0, 2.24, .15), bevel=.004)
    box(wood, (2.04, .08, .56), (0, 1.28, .27), bevel=.016, seg=3)
    box(trim, (1.90, .05, .48), (0, 1.215, .25), bevel=.012)
    box(stone, (2.0, .05, .95), (0, .025, .46), bevel=.012)
    # The mouth: soot, a grate, logs
    box(black, (1.16, 1.0, .02), (0, .50, .02), bevel=0)
    for x in (-.48, .48): box(brick, (.18, .96, .36), (x, .48, .20), bevel=.002)
    for x in (-.22, 0, .22): pipe(iron, [(x, .05, .32), (x, .16, .32), (x, .16, .10)], .010, 8)
    log = mat('log', 'log', (.32, .26, .22))
    for a, b, r in (((-.27, .22, .16), (.26, .20, .18), .052), ((-.24, .21, .27), (.27, .23, .26), .046), ((-.18, .30, .24), (.2, .31, .18), .044)): pipe(log, [a, b], r, 14)
    for k in range(34): ball(ember, rng.uniform(.012, .026), (rng.uniform(-.28, .28), rng.uniform(.06, .19), rng.uniform(.1, .3)), segs=8)
    with thing('flames'):
        for x, z, w, h, yaw in ((-.02, .24, .62, .62, 0), (-.17, .20, .40, .46, 24), (.18, .19, .42, .50, -21), (.03, .29, .34, .36, 8)):
            with at((x, .14 + h / 2, z), (0, yaw, 0)): picture(flame, w, h)
    lamp('omni', (0, .38, .52), (1, .42, .13), 1.7, .16, 5.5, shadow=True, fog=.8, name='fire')
    # On the mantel
    with at((0, 1.32, .27)):
        lathe(trim, [(.001, .34), (.10, .33), (.15, .27), (.165, .18), (.17, 0), (.001, 0)], segs=4)
        lathe(paper, [(.001, .004), (.070, 0)], (0, .17, .122), (90, 0, 0), 40)
        lathe(brass, [(.068, .0), (.070, .010), (.082, .010), (.084, 0)], (0, .17, .120), (90, 0, 0), 40)
        box(black, (.005, .052, .003), (.009, .19, .128), (0, 0, -20), bevel=0)
        box(black, (.005, .036, .003), (-.013, .18, .128), (0, 0, 50), bevel=0)
    for x in (-.72, .72):
        lathe(brass, [(.001, 0), (.05, 0), (.052, .008), (.016, .03), (.012, .16), (.022, .18), (.024, .19)], (x, 1.32, .27), segs=26)
        lathe(paper, [(.011, .19), (.011, .30), (.001, .304)], (x, 1.32, .27), segs=14)
        lathe(strip, [(.001, .305), (.0045, .315), (.0035, .326), (.0005, .338)], (x, 1.32, .27), segs=10)
    frame((0, 2.25, .315), 0, .95, .70, brass, art[4])

for s in (-1, 1):
    with thing('bookcase'), at((s * 2.95, 0, D - .01), (0, 180, 0)):
        for x in (-.70, .70): box(trim, (.05, 2.5, .34), (x, 1.25, .17), bevel=.006)
        box(trim, (1.55, .09, .38), (0, 2.52, .18), bevel=.014, seg=3)
        box(wood, (1.40, 2.4, .02), (0, 1.25, .012), bevel=0)
        for i, y in enumerate((.10, .56, .98, 1.38, 1.76, 2.12)):
            box(wood, (1.36, .03, .31), (0, y, .17), bevel=.004)
            x = -.64
            while x < .60 and i < 6:
                if rng.random() < .12:
                    x += rng.uniform(.05, .16)
                    continue
                w, h, d = rng.uniform(.018, .048), rng.uniform(.20, .30), rng.uniform(.15, .21)
                lean = rng.uniform(4, 11) if rng.random() < .08 else 0
                m = rng.choice(books)
                box(m, (w, h, d), (x + w / 2, y + .016 + h / 2, .29 - d / 2), (0, 0, -lean), bevel=.004, seg=2)
                for q in (.22, .78): box(brass, (w + .0008, .004, .002), (x + w / 2, y + .016 + h * q, .29), (0, 0, -lean), bevel=0)
                x += w + .002 + lean * .004

# ---------------------------------------------------------------- light
neon = mat('neon', tint=(.2, .02, .02), rough=.3, glow=(14, 1.1, .9))
with thing('neon'): text(neon, 'NO HOUSE', Path(__file__).parents[2] / 'client/assets/fonts/Monoton-Regular.ttf', .42, .016, (0, 2.70, -D + .10))
pub_shade()
for x in (-1.6, 0, 1.6): lamp('omni', (x, 1.55, Z + .55), (1.0, .56, .24), .62, .03, 3.4, shadow=False, fog=.2, name='shelf', spec=0)
# One over the portrait on the chimney, on a brass arm
with thing('arm'), at((0, 2.70, D - .30), (0, 180, 0)):
    pipe(brass, [(0, .03, 0), (0, .07, .16), (0, .03, .20)], .007)
    lathe(brass, [(.020, -.16), (.024, -.15), (.024, .15), (.020, .16)], (0, .02, .20), (0, 0, 90), 20)
lamp('spot', (0, 2.70, D - .52), (1.0, .74, .46), .8, .04, 3.0, 50, (0, 2.2, D - .28), False, .2, 'picture', spec=.2)
for x in (-1.9, 1.9): lamp('omni', (x, 2.35, -1.6), (1.0, .68, .42), .55, .04, 5.0, shadow=False, fog=.15, name='fill', spec=0)
lamp('omni', (0, 2.75, -D + .55), (1.0, .15, .11), .6, .03, 4.4, shadow=False, fog=.9, name='neon', spec=0)
lamp('spot', (-W + .06, 2.35, -.6), (.42, .60, 1.0), 5.0, .12, 7.0, 34, (-.6, .4, .1), True, 1.6, 'moon')
for x in (-2.95, 2.95): lamp('omni', (x, 2.3, D - .85), (1.0, .66, .36), 1.0, .03, 3.8, shadow=False, fog=.2, name='books', spec=0)
lamp('omni', (W - .75, 1.05, -2.35), (1.0, .50, .22), .7, .05, 3.2, shadow=False, fog=.3, name='juke', spec=0)


eye = (0, 1.52, 1.16)
extra.update(title=['The cellar bar', '地下酒馆'], fog=dict(density=.02, glow=[0, 0, 0]))
finish('bar', [(eye, (0, 1.25, -2.0), 62), ((0, 1.6, -1.1), (0, 1.1, 3), 70), ((-1.5, 1.5, -1.2), (4, 1.0, 1.4), 65), ((1.6, 1.5, 1.0), (-4, 1.2, -.6), 65)], exposure=1.35)
