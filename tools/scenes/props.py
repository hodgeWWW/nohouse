"""What stands in every scene: the table, the lamp over it and a chair."""
import math

from kit import *

Y, R, L = .76, .82, .68      # height, half circles of R pulled apart by L each way
wood = mat('table_wood', 'wood', (.80, .62, .55))
leather = mat('table_leather', 'leather', (.55, .42, .40))
felt = mat('table_felt', 'felt', (.034, .165, .10))
line = mat('table_line', 'felt', (.40, .30, .11))
name = mat('table_name', 'felt', (.20, .26, .11))
FONT = Path(__file__).parents[2] / 'client/assets/fonts/AbrilFatface-Regular.ttf'
brass = mat('table_brass', tint=(.62, .43, .17), rough=.24, metal=1)
with thing('table'):
    with at((0, Y, 0)):
        lathe(felt, [(R - .07, 0), (0, 0)], segs=96, half=L, flat=True)
        lathe(brass, [(R - .070, 0), (R - .078, .005), (R - .110, .005), (R - .115, .001)], segs=96, half=L)
        rail = [(R - .015 + math.cos(a) * .062, .010 + math.sin(a) * .036) for a in [math.pi - math.pi * 1.25 * k / 18 for k in range(19)]]
        lathe(leather, rail[::-1], segs=128, half=L)
        lathe(wood, [(.10, -.12), (R - .06, -.11), (R + .010, -.100), (R + .028, -.085), (R + .034, -.03), (R + .02, 0)], segs=128, half=L)
    # Printed on the cloth: the line that bets go over, and the name of the house that there is none of
    with at((0, Y + .0005, 0)):
        for r, w in ((.466, .0055), (.452, .0016)): lathe(line, [(r + w / 2, 0), (r - w / 2, 0)], segs=96, half=L, flat=True)
        text(name, 'NO HOUSE', FONT, .20, .0002, (0, .0004, .062), (-90, 0, 0))
        for s in (-1, 1): box(name, (.30, .0002, .004), (s * .70, .0001, 0), bevel=0)
    for x in (-.62, .62):
        lathe(wood, [(.36, .03), (.33, .055), (.20, .09), (.13, .16), (.09, .26), (.12, .38), (.14, .46), (.11, .54), (.14, .60), (.26, .65)], (x, 0, 0), segs=56)
    lathe(wood, [(.40, 0), (.41, .012), (.40, .03), (.36, .045), (.001, .045)], segs=64, half=.62)
    way = 2 * math.pi * (R + .036) + 4 * L
    for i in range(132):
        u, r, h = way * i / 132, R + .036, math.pi * (R + .036)
        if u < 2 * L: x, z = -L + u, r
        elif u < 2 * L + h: a = (u - 2 * L) / r; x, z = L + r * math.sin(a), r * math.cos(a)
        elif u < 4 * L + h: x, z = L - (u - 2 * L - h), -r
        else: a = (u - 4 * L - h) / r; x, z = -L - r * math.sin(a), -r * math.cos(a)
        ball(brass, .0065, (x, Y - .028, z), segs=8)

with thing('chair'):
    with at((0, .43, 0), (-90, 0, 0)): cushion(leather, (.43, .42, .02), puff=.045)
    box(wood, (.45, .05, .44), (0, .405, 0), bevel=.014, seg=3)
    for x in (-.19, .19):
        pipe(wood, [(x * 1.06, 0, .19), (x, .40, .175)], .021, 14)
        pipe(wood, [(x * 1.10, 0, -.25), (x, .42, -.19), (x * 1.06, 1.02, -.275)], .021, 14, bend=.12)
    for y, z in ((.20, .185), (.17, -.22)): pipe(wood, [(-.19, y, z), (.19, y, z)], .012)
    for x in (-.19, .19): pipe(wood, [(x, .15, .19), (x, .15, -.22)], .012)
    for i in range(5):
        x = -.12 + i * .06
        pipe(wood, [(x, .43, -.195), (x * 1.15, 1.0, -.275)], .010)
    box(wood, (.48, .11, .032), (0, 1.05, -.283), (-9, 0, 0), bevel=.013, seg=4)
    box(wood, (.42, .05, .024), (0, .62, -.222), (-8, 0, 0), bevel=.010, seg=3)

lamp('spot', (0, 2.6, 1.6), (1, .9, .8), 6, .3, 8, 60, (0, .8, 0))
lamp('omni', (-2, 1.8, 1.5), (.5, .7, 1), 2, .3, 8)
if MODE == 'export': lamps.clear()
finish('props', [((1.5, 1.7, 2.4), (0, .8, 0), 45), ((.6, 1.1, 1.3), (0, .5, 0), 45)], exposure=.8)
