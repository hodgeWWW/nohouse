"""Everything that moves on the table, each thing at the origin. python parts.py TEXTURES OUT [preview|export]"""
import math

from kit import *

chip = mat('chip', tint=(.42, .035, .035), rough=.42, shader='chip')
face = mat('card_face', tint=(.6, .58, .55), rough=.5, shader='card')
back = mat('card_back', tint=(.4, .05, .05), rough=.5, shader='card')
eye = mat('eye', tint=(.7, .6, .2), rough=.05, shader='eye')
lid = mat('lid', tint=(.1, .1, .1), rough=.6, shader='lid')
lash = mat('lash', tint=(.02, .015, .02), rough=.6)
clear = mat('d_clear', tint=(.42, .44, .45), rough=.04, glass=.93)
drinks = {k: mat('d_' + k, tint=c, rough=.05, glass=g) for k, c, g in (('beer', (.85, .42, .05), .15), ('wine', (.16, .006, .02), .08), ('lime', (.55, .66, .22), .25), ('rose', (.85, .12, .18), .25), ('whiskey', (.70, .27, .04), .25))}
foam = mat('d_foam', tint=(.85, .80, .66), rough=.9)
milk = mat('d_milk', tint=(.80, .78, .72), rough=.35)
olive = mat('d_olive', tint=(.22, .30, .05), rough=.25)
cherry = mat('d_cherry', tint=(.45, .01, .02), rough=.2)
tray = mat('ash_glass', tint=(.05, .11, .09), rough=.08)
paper = mat('cig_paper', tint=(.80, .76, .69), rough=.9)
tan = mat('cig_tip', tint=(.62, .34, .12), rough=.85)
grey = mat('cig_ash', tint=(.30, .29, .28), rough=1)
hot = mat('cig_hot', tint=(.1, .02, .01), rough=1, glow=(3, .9, .18))
bone = mat('button_bone', tint=(.62, .57, .46), rough=.3)
ink = mat('button_ink', tint=(.03, .02, .015), rough=.4)
edges = mat('deck_edge', tint=(.60, .57, .50), rough=.7)
puff = mat('puff', tint=(.3, .3, .3), rough=1, shader='smoke')
love = mat('heart', tint=(.3, .01, .02), rough=.4, glow=(2.6, .12, .25))
hatch = mat('hatch', 'wood', (.42, .36, .32), 1.1)
hatch_rim = mat('hatch_rim', 'brass')
pit = mat('pit', tint=(0, 0, 0), rough=1)
spark = mat('spark', tint=(0, 0, 0), rough=1, glow=(30, 14, 4))


def sheet(m, w, h, y, down=False):
    """A flat card in the XZ plane whose top points to -Z."""
    with at((0, y, 0), (0, 0, 180) if down else (0, 0, 0)):
        p = slot(m)
        n = len(p['v'])
        p['v'] += [(stack[-1] @ Vector(c))[:] for c in ((-w / 2, 0, h / 2), (w / 2, 0, h / 2), (w / 2, 0, -h / 2), (-w / 2, 0, -h / 2))]
        p['f'].append([n, n + 1, n + 2, n + 3])
        p['u'] += [(0, 0), (1, 0), (1, 1), (0, 1)]


with thing('chip'): lathe(chip, [(.0205, .0055), (.0215, .0046), (.0215, .0009), (.0205, 0), (.001, 0)][::-1] + [(.001, .0055)], segs=36)
with thing('card_face'): sheet(face, .075, .105, .0004)
with thing('card_back'): sheet(back, .075, .105, -.0004, True)
with thing('eye'): ball(eye, 1, (0, 0, 0), 40)
with thing('lid'): lathe(lid, [(max(.002, math.cos(a * math.pi / 24)), math.sin(a * math.pi / 24)) for a in range(13)], segs=40)
# Six lashes on a lid of radius 1, leaning out to +X or -X
for name, s in (('lash_l', 1), ('lash_r', -1)):
    with thing(name):
        for k in range(6):
            a = math.radians(-35 + k * 17) * s
            d = Vector((math.sin(a), 0, math.cos(a)))
            up_ = (d + Vector((math.sin(a) * .4, .45, 0))).normalized()
            pipe(lash, [d * 1.0, d * 1.0 + up_ * .28 + Vector((0, .01, 0)), d * 1.0 + up_ * .52 + Vector((0, .09, 0))], .035, 6, bend=.1)

P = lambda *a: [(a[i], a[i + 1]) for i in range(0, len(a), 2)]
stem = P(.001, 0, .032, 0, .031, .003, .004, .007, .0035, .070, .008, .074)
with thing('drink_bear'):
    lathe(clear, P(.001, 0, .034, 0, .036, .006, .040, .125, .037, .125, .033, .012, .001, .011), segs=40)
    lathe(drinks['beer'], P(.001, .012, .0325, .012, .0355, .098, .001, .098), segs=40)
    lathe(foam, P(.001, .097, .036, .097, .0385, .118, .034, .131, .018, .136, .001, .135), segs=40)
with thing('drink_cat'):
    lathe(clear, P(.001, 0, .028, 0, .030, .004, .034, .100, .031, .100, .027, .012, .001, .011), segs=40)
    lathe(milk, P(.001, .012, .0265, .012, .0300, .078, .001, .078), segs=40)
with thing('drink_crow'):
    lathe(clear, stem + P(.030, .082, .038, .105, .033, .142), segs=40)
    lathe(drinks['wine'], P(.001, .076, .010, .077, .029, .084, .035, .104, .001, .104), segs=40)
for k, m, b in (('toad', 'lime', olive), ('hare', 'rose', cherry)):
    with thing('drink_' + k):
        lathe(clear, stem + P(.022, .088, .040, .108, .054, .124), segs=40)
        lathe(drinks[m], P(.001, .077, .010, .078, .022, .090, .043, .113, .001, .113), segs=40)
        ball(b, .009, (.012, .115, .006))
with thing('drink_croc'):
    lathe(clear, P(.001, 0, .034, 0, .036, .004, .039, .085, .036, .085, .033, .014, .001, .013), segs=40)
    lathe(drinks['whiskey'], P(.001, .0135, .0325, .0135, .0345, .040, .001, .040), segs=40)
with thing('ashtray'):
    lathe(tray, P(.001, 0, .056, 0, .067, .011, .069, .028, .060, .029, .051, .011, .001, .009), segs=48)
    lathe(grey, P(.045, .0095, .030, .0125, .001, .0135), segs=24)
# Pieces of a cigarette: one metre long from the origin along +X, to be scaled
for name, m, r in (('cig_paper', paper, .0052), ('cig_ash', grey, .0043), ('cig_hot', hot, .0053), ('cig_tip', tan, .0053)):
    with thing(name): lathe(m, [(.0005, 0), (r, 0), (r, 1), (.0005, 1)], (0, 0, 0), (0, 0, -90), 18)
with thing('button'):
    lathe(bone, P(.001, 0, .026, 0, .028, .002, .028, .007, .026, .009, .001, .009), segs=48)
    text(ink, 'D', Path(__file__).parents[2] / 'client/assets/fonts/AbrilFatface-Regular.ttf', .036, .0006, (0, .0092, .012), (-90, 0, 0))
with thing('deck'):
    box(edges, (.0745, .016, .1045), (0, .008, 0), bevel=.0006)
    with at((0, .0168, 0)): sheet(back, .075, .105, 0)
with thing('puff'):
    picture(puff, 1, 1)
with thing('spark'): ball(spark, .0014, (0, 0, 0), 6)
with thing('heart'):
    n = 28
    ring = [(.016 * math.sin(a) ** 3, .001 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))) for a in (2 * math.pi * i / n for i in range(n))]
    for s in (1, -1):
        put(love, [(x, y, 0) for x, y in ring] + [(0, .001, .006 * s)], [[i, (i + 1) % n, n][::-s] for i in range(n)], [(0, 0)] * (3 * n))
# A trapdoor for under a chair, both leaves hinged at the origin and lying towards +X
with thing('trap_leaf'):
    for k in range(4): box(hatch, (.106, .012, .86), (.056 + k * .110, 0, 0), bevel=.002)
    for z in (-.32, .32): box(hatch_rim, (.40, .004, .035), (.22, .007, z), bevel=.001)
with thing('trap_frame'):
    for s in (-1, 1):
        box(hatch_rim, (.030, .010, .95), (s * .462, .005, 0), bevel=.002)
        box(hatch_rim, (.95, .010, .030), (0, .005, s * .448), bevel=.002)
    with at((0, .002, 0)): sheet(pit, .90, .87, 0)

lamp('spot', (.2, .6, .5), (1, .9, .8), .6, .1, 4, 60, (0, 0, 0))
if MODE == 'export': lamps.clear()
finish('parts', [((.05, .35, .4), (0, .03, 0), 40)], exposure=.5)
