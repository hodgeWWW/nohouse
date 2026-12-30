"""The six regulars of NO HOUSE. Run: python characters.py OUT_DIR [name ...]"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from sdf import *

# ---------------------------------------------------------------- wardrobe

def pinstripe(gap=0.021, w=0.0016):
    def f(p):
        x = np.abs((p[:, 0] + 0.35 * p[:, 2] + gap / 2) % gap - gap / 2)
        return smooth(w * 1.6, w * 0.6, x) * 0.55
    return f


def torso(s, o):
    """Seated upper body. Shoulders at y = 1.08, neck at 1.17."""
    W, D, B = o.get('w', 1.0), o.get('d', 1.0), o.get('belly', 0.0)
    j, sh = o['jacket'], o['shirt']
    s.add(ell((0, .60, -.01), (.175 * W + B * .5, .17, .145 * D + B)), j, rough=.85)
    s.add(ell((0, .76, .01 + B * .25), (.17 * W + B * .8, .19, .135 * D + B)), j, .06, .85)
    s.add(ell((0, .97, -.005), (.185 * W, .17, .125 * D)), j, .07, .85)
    s.add(mirror(ell((.165 * W, 1.045, -.01), (.085, .075, .085))), j, .05, .85)  # shoulders
    s.add(cap((0, 1.05, -.01), (0, 1.17, .0), .085 * o.get('neck', 1), .07 * o.get('neck', 1)), j, .05, .85)

    front = .125 * D
    top, bot = 1.12, o.get('vee', .80)
    # Shirt showing in the V of the jacket.
    def vee(p):
        half = np.clip((p[:, 1] - bot) / (top - bot), 0, 1) * .085 * W
        return smooth(.0015, -.0015, np.abs(p[:, 0]) - half) * (p[:, 2] > 0) * (p[:, 1] > bot + .004)
    if o.get('stripe'):
        s.paint(pinstripe(), o['stripe'])
    if o.get('waistcoat'):
        def vest(p):
            half = .045 * W + np.clip((p[:, 1] - .60) / .5, 0, 1) * .075 * W
            return smooth(.002, -.002, np.abs(p[:, 0]) - half) * (p[:, 2] > 0)
        s.paint(vest, o['waistcoat'], .7)
    s.paint(vee, sh, .75)

    def surf(x, y):
        """z of the chest surface, found by marching from the front."""
        z = .45
        for _ in range(40):
            d = float(s(np.array([[x, y, z]], np.float32))[0])
            z -= d * .8
            if abs(d) < 5e-4:
                break
        return z
    lap = o.get('lapel', j)
    if lap:
        pts = []
        for t in np.linspace(0, 1, 7):
            y = bot + (top - bot) * t
            x = t * .085 * W + .012
            pts.append((x, y, surf(x, y) - .002))
        wid = [.006, .014, .021, .026, .028, .025, .02]
        f = chain(pts, wid)
        s.add(mirror(squash(f, (0, 1, pts[3][2]), (1, 1, .55))), lap, .004, .6 if o.get('satin') else .85)
        s.cut(mirror(chain([(pts[4][0] + .010, pts[4][1], pts[4][2] + .012), (pts[4][0] + .05, pts[4][1] + .012, pts[4][2] + .010)], [.003, .003])), k=.003)
    n = o.get('buttons', 2)
    for i in range(n):
        y = bot - .03 - i * .07
        s.add(ell((0, y, surf(0, y)), (.010, .010, .005)), o.get('button', '#c9a45a'), .001, .35, METAL if o.get('button') else HARD)
    # Shirt collar
    if o.get('collar', True):
        s.add(both(torus((0, 1.135, .005), .083 * o.get('neck', 1), .012, rot(12), 2.2), lambda p: .014 - np.abs(p[:, 0]) - .12 * (p[:, 1] < 0) - (p[:, 2] < .06) * .2), sh, .004, .8)
        s.add(mirror(chain([(.075, 1.150, .045), (.045, 1.135, .092), (.040, 1.095, .118 * D)], [.014, .015, .006])), sh, .006, .8)
    if o.get('tie'):
        z0, z1, z2 = surf(0, 1.09) + .008, surf(0, .97) + .006, surf(0, bot + .02) + .006
        s.add(squash(chain([(0, 1.09, z0), (0, .97, z1), (0, bot + .02, z2)], [.012, .021, .026]), (0, 1, z1), (1, 1, .4)), o['tie'], .002, .5)
        s.add(ell((0, 1.105, z0 + .003), (.021, .018, .015)), o['tie'], .003, .5)
        if o.get('tie2'):
            s.paint(lambda p: ((p[:, 1] * 1.0 + p[:, 0] * .9) % .034 < .009) * (np.abs(p[:, 0]) < .032) * (p[:, 1] < 1.09) * (p[:, 1] > bot) * (p[:, 2] > np.interp(p[:, 1], [bot, .97, 1.09], [z2 - .002, z1 - .002, z0 - .002])), o['tie2'], .5)
    if o.get('bow'):
        z = surf(0, 1.095) + .012
        s.add(mirror(squash(cap((.012, 1.10, z), (.052, 1.10, z), .010, .026), (0, 1.1, z), (1, 1, .55))), o['bow'], .003, .5)
        s.add(ell((0, 1.10, z + .006), (.012, .014, .010)), o['bow'], .002, .5)
    if o.get('square'):
        x, y = -.095 * W, .985
        z = surf(x, y)
        s.add(box((x, y, z), (.028, .006, .006), .003, rot(0, -18)), j, .003, .85)
        s.add(chain([(x - .014, y + .010, z), (x - .006, y + .028, z), (x + .004, y + .012, z), (x + .015, y + .024, z)], [.008, .006, .008, .005]), o['square'], .004, .5)
    if o.get('chain'):
        pts = []
        for t in np.linspace(0, 1, 9):
            x, y = .008 + t * .10 * W, .73 - .045 * np.sin(np.pi * t)
            pts.append((x, y, surf(x, y) + .002))
        for a, b in zip(pts, pts[1:]):
            s.add(cap(a, b, .0035), '#d8b15a', 0, .25, METAL)
    # Cloth folds
    fold = o.get('fold', .0022)
    s.bump(lambda p: fold * np.sin(p[:, 1] * 62 + np.sin(p[:, 0] * 21) * 2 + p[:, 2] * 14) * smooth(.95, .70, p[:, 1]) * smooth(.06, .16, np.abs(p[:, 0])))
    # Legs, only ever seen on the way down the trapdoor.
    s.add(mirror(chain([(.085, .52, .02), (.11, .50, .30), (.11, .10, .33)], [.082, .066, .05])), o.get('trousers', j), .04, .85)
    s.add(mirror(ell((.11, .055, .37), (.05, .05, .10))), '#17110e', .01, .3, HARD)
    return s


def sleeve(o, upper):
    s = Sculpt()
    j, W = o['jacket'], o.get('arm', 1.0)
    L = .27 if upper else .25
    if upper:
        s.add(chain([(0, .0, 0), (0, -L * .5, 0), (0, -L, 0)], [.068 * W, .058 * W, .050 * W]), j, rough=.85)
    else:
        s.add(chain([(0, .0, 0), (0, -L * .5, 0), (0, -L + .02, 0)], [.050 * W, .049 * W, .041 * W]), j, rough=.85)
        s.add(cyl((0, -L + .012, 0), .043 * W, .014, .006), j, .004, .85)
        s.add(cyl((0, -L - .006, 0), .037 * W, .012, .005), o['shirt'], .001, .8)
        s.add(ell((.040 * W, -L - .004, 0), (.007, .007, .007)), '#d8b15a', 0, .25, METAL)
        s.add(cap((0, -L, 0), (0, -L - .03, 0), .026, .024), o['hand'], .002, .6, o['handmat'])
    if o.get('stripe'):
        s.paint(lambda p: pinstripe(.017)(np.stack([np.arctan2(p[:, 0], p[:, 2]) * .05, p[:, 1], 0 * p[:, 0]], 1)), o['stripe'])
    s.bump(lambda p: .0030 * np.maximum(-.2, np.sin(p[:, 1] * 70 + np.sin(p[:, 0] * 45 + 1) * 2.4 + p[:, 2] * 55)) ** 2 * (.4 + .6 * np.sin(p[:, 1] * 23 + 2) ** 2) * smooth(.0, .06, -p[:, 1]) * smooth(L - .02, L - .07, -p[:, 1]))
    return s


def hand(o, pose):
    """Left hand, fingers along -Y, palm facing +Z, thumb towards +X."""
    s = Sculpt()
    c, m, F = o['hand'], o['handmat'], o.get('finger', 1.0)
    tip = o.get('claw')
    s.add(ell((0, -.040, 0), (.040, .046, .021)), c, rough=.65, mat=m)
    s.add(cap((0, .012, 0), (0, -.02, 0), .025, .026), c, .012, .65, m)
    # 'hold' keeps the fingers almost flat behind the cards, with the thumb over the front.
    curl = {'rest': (12, 22, 18), 'hold': (2, 9, 12), 'fist': (75, 88, 60)}[pose]
    for i, x in enumerate((-.027, 0, .027)):
        base = np.array([x, -.072, .002])
        ang, pts = 0, [base]
        for seg, a in zip((.030, .024, .017), curl):
            ang += a
            r = np.radians(ang)
            pts.append(pts[-1] + np.array([x * .12, -np.cos(r) * seg, np.sin(r) * seg]) * F)
        w = o.get('fw', 1.0)
        s.add(chain(pts, [.0148 * w, .0138 * w, .0128 * w, .0112 * w]), c, .006, .65, m)
        if tip:
            d = pts[-1] - pts[-2]
            s.add(cap(pts[-1] + d * .3, pts[-1] + d * 1.05, .0065, .0015), tip, .001, .35, HARD)
        else:
            s.bump(lambda p, q=pts[-1]: -.0008 * (np.linalg.norm(p - q, axis=1) < .008))
    t0 = np.array([.030, -.030, .004])
    t1, t2 = t0 + (.026, -.018, .012), t0 + ((.034, -.044, .022) if pose != 'fist' else (.012, -.040, .034))
    if pose == 'hold':
        t1, t2 = t0 + (.014, -.018, .043), t0 + (-.008, -.056, .047)
    s.add(chain([t0, t1, t2], [.018, .0148, .012]), c, .010, .65, m)
    if tip:
        d = t2 - t1
        s.add(cap(t2 + d * .3, t2 + d * .8, .006, .0015), tip, .001, .35, HARD)
    if o.get('ring') and pose:
        s.add(torus((-.028, -.089, .006), .0155, .0032, rot(12)), '#d8b15a', 0, .22, METAL)
    if o.get('knuckle'):
        s.paint(lambda p: smooth(.0, -.012, p[:, 2]) * .5, o['knuckle'])
    return s


# ---------------------------------------------------------------- heads

def fedora(s, y, z, col, band, R=.155, tilt=-8, squish=1.0):
    r = rot(tilt)
    # Brim, dipped at the front and curled at the back.
    def brim(p):
        q = local(p, (0, y, z), r)
        rad = np.hypot(q[:, 0], q[:, 2] / 1.12)
        lift = .040 * smooth(R * .7, R * 1.62, rad) * (.32 - .62 * q[:, 2] / np.maximum(rad, 1e-4)) + .004 * (q[:, 0] / R) ** 2
        d = np.stack([rad - R * 1.58, np.abs(q[:, 1] - lift) - .004], 1)
        return (np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(1), 0) - .004) * .8
    s.add(brim, col, rough=.9)
    crown = cyl((0, 0, 0), R * .97, .062 * squish, .03, None, R * .80)
    s.add(lambda p: crown((local(p, (0, y, z), r) - np.array([0, .058 * squish, 0], np.float32)) / np.array([1, 1, 1.1], np.float32)), col, .006, .9)
    s.cut(lambda p: ell((0, .135 * squish, .01), (.028, .034, .13))(local(p, (0, y, z), r)), k=.022)
    s.cut(lambda p: mirror(ell((.095, .115 * squish, .115), (.040, .05, .055)))(local(p, (0, y, z), r)), k=.02)
    s.paint(lambda p: (lambda q: ((q[:, 1] > .012) & (q[:, 1] < .040) & (np.hypot(q[:, 0], q[:, 2] / 1.1) < R * 1.03)).astype(float))(local(p, (0, y, z), r)), band, .45)


def noise(p, f, seed=0):
    q = p * f
    a = np.sin(q[:, 0] * 1.7 + q[:, 1] * 2.3 + seed) * np.sin(q[:, 1] * 1.3 - q[:, 2] * 2.1 + seed * 2.1) * np.sin(q[:, 2] * 1.9 + q[:, 0] * 1.1 + seed * .7)
    q = q * 2.03 + 1.7
    return a + .5 * np.sin(q[:, 0] * 1.7 + q[:, 1] * 2.3) * np.sin(q[:, 1] * 1.3 - q[:, 2] * 2.1) * np.sin(q[:, 2] * 1.9 + q[:, 0] * 1.1)


def tooth(c, h, r, down=True, lean=0):
    s = -1 if down else 1
    return cap(c, (c[0] + lean, c[1] + s * h, c[2]), r, r * .25)


def croc():
    """Vito. Pinstripes, gold tooth, never blinks first."""
    G, D, L = '#5d7c3b', '#3f5a2b', '#c9c48a'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.04, -.01), (0, .10, -.02), .080, .088), G, rough=.55, mat=SKIN)
    s.add(ell((0, .165, -.025), (.125, .105, .125)), G, .04, .55, SKIN)
    snout = [(0, .135, .06), (0, .125, .17), (0, .122, .285)]
    s.add(squash(chain(snout, [.098, .074, .060]), (0, .13, .1), (1.12, .66, 1)), G, .045, .5, SKIN)
    s.add(mirror(ell((.032, .155, .315), (.024, .020, .026))), G, .018, .5, SKIN)       # nostrils
    s.cut(mirror(ell((.032, .167, .333), (.008, .007, .010))), '#16200e', .004)
    s.add(mirror(ell((.066, .235, .045), (.050, .048, .055))), G, .022, .5, SKIN)       # eye mounds
    s.add(mirror(chain([(.022, .262, .085), (.066, .284, .070), (.112, .262, .035)], [.013, .017, .012])), D, .014, .55, SKIN)
    s.cut(mirror(ell((.070, .240, .072), (.036, .034, .036))), '#1c1410', .004)
    for i in range(5):                                                                   # crest
        s.add(mirror(cap((.030, .262 - i * .034, -.070 - i * .017), (.034, .287 - i * .036, -.094 - i * .02), .013, .004)), D, .012, .6, SKIN)
    s.cut(lambda p: p[:, 1] - (.098 + .010 * np.sin(p[:, 2] * 38)) + 9 * (p[:, 2] < .055), '#5a2a26', .006)
    for i in range(9):
        z = .085 + i * .027
        x = np.interp(z, [.06, .17, .30, .335], [.098, .074, .058, .035])
        big = 1.5 if i in (2, 7) else 1
        gold = i == 7
        s.add(tooth((x, .104, z), .021 * big, .0075 * big ** .5), '#e9b844' if gold else '#efe6c8', 0, .2 if gold else .3, METAL if gold else HARD)
        s.add(tooth((-x, .104, z), .021 * big, .0075 * big ** .5), '#efe6c8', 0, .3, HARD)
    scale = lambda p: .0020 * np.clip(np.sin(p[:, 0] * 170 + np.sin(p[:, 2] * 60)) * np.sin(p[:, 2] * 150) , -.3, 1) * smooth(.12, .17, p[:, 1]) + .0016 * noise(p, 55)
    s.bump(lambda p: scale(p) * (p[:, 1] < .30))
    s.paint(lambda p: smooth(.05, -.02, p[:, 1]) * smooth(-.02, .05, p[:, 2]), L)
    s.paint(lambda p: smooth(.15, .6, noise(p, 24, 2)) * .5 * smooth(.12, .2, p[:, 1]) * (p[:, 1] < .32), D)
    # Lower jaw, hinged near the ears
    j.add(squash(chain([(0, .075, .03), (0, .068, .16), (0, .070, .265)], [.090, .068, .052]), (0, .07, .1), (1.08, .52, 1)), L, rough=.5, mat=SKIN)
    j.paint(lambda p: smooth(.055, .075, p[:, 1]), G)
    j.cut(lambda p: .096 - p[:, 1], '#6b2f2b', .004)
    for i in range(8):
        z = .098 + i * .026
        x = np.interp(z, [.03, .16, .27, .31], [.090, .066, .050, .03])
        j.add(mirror(tooth((x, .090, z), .017, .0065, False)), '#efe6c8', 0, .3, HARD)
    # Cigar
    j.add(cap((.045, .098, .255), (.092, .112, .345), .0105, .0115), '#6b4226', 0, .8, FUR)
    j.add(cap((.0915, .1118, .344), (.0955, .113, .352), .0108, .0095), '#ff5a1a', 0, .9, HARD)
    j.paint(lambda p: (np.abs((p[:, 2] - .285) - 0) < .006) * (p[:, 0] > .04) * (p[:, 1] > .092), '#d8b15a')
    body = dict(jacket='#2c3036', stripe='#8d939c', shirt='#e6dfd0', tie='#8c1d22', tie2='#d8b15a', square='#8c1d22',
                w=1.08, belly=.015, chain=True, button='#c9a45a', hand=G, handmat=SKIN, claw='#d9d0ad', ring=True, neck=1.1, arm=1.08)
    eyes = dict(pos=[.070, .240, .070], r=.034, iris='#e0a020', pupil='slit', lid='#4c6a30', droop=.42, tilt=10)
    return dict(head=s, jaw=(j, [0, .085, .0]), body=body, eyes=eyes, smoke=[.0955, .113, .352])


def crow():
    """Quill. Trench coat, monocle, remembers every hand."""
    K, B, S = '#2c2e3b', '#16161e', '#4b5478'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.05, -.01), (0, .10, -.01), .072, .088), K, rough=.6, mat=FUR)
    s.add(ell((0, .165, -.01), (.122, .125, .128)), K, .04, .6, FUR)
    for a in np.linspace(-150, 150, 13):                                                # neck ruff
        r = np.radians(a)
        d = np.array([np.sin(r), 0, np.cos(r)])
        s.add(cap(d * .070 + (0, .045, -.01), d * .108 + (0, -.035, -.01), .026, .005), K, .012, .6, FUR)
    beak = [(0, .150, .085), (0, .158, .175), (0, .136, .262), (0, .102, .315)]
    s.add(squash(chain(beak, [.052, .040, .023, .005]), (0, .15, .1), (.80, 1.05, 1)), '#5c5a5e', .012, .28, HARD)
    s.cut(lambda p: p[:, 1] - .128 + (p[:, 2] - .1) * .02 + 9 * ((p[:, 2] < .092) | (p[:, 1] < .06) | (p[:, 2] > .285)), '#1a1012', .003)
    s.cut(mirror(ell((.030, .172, .150), (.007, .005, .013), rot(-12))), '#111111', .003)
    s.add(mirror(ell((.062, .190, .068), (.046, .044, .040))), K, .02, .6, FUR)
    s.cut(mirror(ell((.066, .190, .088), (.034, .034, .034))), '#0c0c10', .004)
    s.add(mirror(chain([(.022, .206, .118), (.064, .228, .112), (.108, .222, .065)], [.010, .014, .010])), B, .010, .6, FUR)
    for i in range(3):                                                                  # cheek feathers
        s.add(mirror(cap((.098, .135 - i * .03, .02), (.128, .095 - i * .032, -.035), .022, .004)), K, .010, .6, FUR)
    s.bump(lambda p: .0022 * np.maximum(0, np.sin(p[:, 1] * 150 + np.abs(np.sin(np.arctan2(p[:, 0], p[:, 2]) * 11)) * 3)) * (p[:, 2] < .10) * (p[:, 1] < .235))
    s.paint(lambda p: smooth(.0, .7, noise(p, 16, 3)) * .8 * (p[:, 2] < .09), S)
    # Monocle on the left eye, with its cord
    s.add(torus((.068, .190, .124), .037, .0036, rot(82, 12)), '#d8b15a', 0, .2, METAL)
    s.add(chain([(.100, .172, .118), (.125, .10, .085), (.115, .0, .075), (.10, -.06, .08)], [.0018] * 4), '#d8b15a', 0, .3, METAL)
    fedora(s, .262, -.008, '#4a3a30', '#141012', R=.128, tilt=-4)
    j.add(squash(chain([(0, .118, .075), (0, .116, .16), (0, .106, .235)], [.040, .027, .005]), (0, .118, .1), (.85, .75, 1)), '#4c4a4e', rough=.3, mat=HARD)
    j.cut(lambda p: .127 - p[:, 1], '#1a1012', .002)
    body = dict(jacket='#6d5a41', shirt='#2b2a30', tie='#3a4a6b', lapel='#5d4c36', w=.98, vee=.86, buttons=3, neck=1.0,
                hand='#2a2b36', handmat=FUR, finger=1.15, fw=.86, claw='#5c5a5e', arm=.98, trousers='#26242a')
    eyes = dict(pos=[.066, .190, .086], r=.032, iris='#e8b23a', pupil='round', lid='#3a3c4e', droop=.34, tilt=14)
    return dict(head=s, jaw=(j, [0, .125, .05]), body=body, eyes=eyes)


def hare():
    """Clementine. Sweet voice, terrifying river bets."""
    F, L, P = '#b98d62', '#f0e2c8', '#d98f85'
    s = Sculpt()
    s.add(cap((0, -.04, -.01), (0, .10, -.01), .062, .078), F, rough=.9, mat=FUR)
    s.add(ell((0, .165, -.015), (.118, .120, .120)), F, .04, .9, FUR)
    s.add(mirror(ell((.046, .112, .082), (.052, .044, .050))), L, .026, .9, FUR)         # muzzle
    s.add(ell((0, .070, .070), (.040, .030, .040)), L, .02, .9, FUR)                    # chin
    s.add(mirror(ell((.086, .130, .040), (.050, .052, .056))), F, .03, .9, FUR)          # cheeks
    s.add(ell((0, .150, .125), (.019, .013, .014)), P, .004, .4, SKIN)                  # nose
    s.cut(chain([(0, .140, .142), (0, .112, .142)], [.0024, .0024]), '#5a3230', .004)
    s.cut(mirror(chain([(0, .112, .140), (.022, .100, .138), (.048, .104, .122)], [.003, .003, .002])), '#5a3230', .004)
    s.add(mirror(box((.0082, .094, .124), (.0074, .017, .005), .003)), '#f3ecd8', 0, .3, HARD)
    s.add(mirror(ell((.060, .198, .068), (.046, .050, .042))), F, .022, .9, FUR)
    s.cut(mirror(ell((.062, .198, .092), (.038, .040, .036))), '#2a1714', .004)
    s.add(mirror(chain([(.026, .246, .098), (.062, .258, .094), (.098, .240, .062)], [.006, .008, .005])), '#7a5638', .008, .9, FUR)
    s.add(ell((0, .275, .035), (.040, .036, .045)), F, .025, .9, FUR)
    for k in range(5):                                                                  # forelock
        s.add(cap((-.02 + k * .010, .290, .050), (-.036 + k * .018, .318 - abs(k - 2) * .006, .088), .012, .003), '#a5774c', .008, .9, FUR)
    s.paint(lambda p: smooth(.012, -.03, np.abs(p[:, 0]) - .028 - .2 * np.maximum(0, .20 - p[:, 1])) * smooth(.04, .09, p[:, 2]) * .75 * (p[:, 1] < .26), L)
    s.paint(lambda p: smooth(.05, .0, np.linalg.norm(np.stack([np.abs(p[:, 0]) - .098, p[:, 1] - .125, p[:, 2] - .075], 1), axis=1)) * .35, P)
    s.bump(lambda p: .0016 * noise(p, 70, 1) * (p[:, 1] < .30))
    # Pearl earring and flower
    s.add(ell((.112, .095, -.005), (.012, .013, .012)), '#efe9dd', 0, .15, HARD)
    for a in range(6):
        t = a * np.pi / 3
        s.add(ell((-.078 + .023 * np.cos(t), .282 + .023 * np.sin(t), .048), (.017, .017, .008), rot(0, -25)), '#b3202c', .003, .6, CLOTH)
    s.add(ell((-.078, .282, .055), (.010, .010, .008)), '#e9b844', .002, .5, CLOTH)
    ears = {}
    for side, bend in (('ear_l', 0), ('ear_r', 1)):
        e = Sculpt()
        pts = [(0, 0, 0), (0, .10, -.012), (0, .20, -.010), (0, .285, .012)] if not bend else [(0, 0, 0), (-.012, .10, -.012), (-.035, .175, .0), (-.085, .145, .050)]
        f = squash(chain(pts, [.026, .041, .040, .010]), (0, 0, 0), (1, 1, .55)) if not bend else chain(pts, [.022, .034, .032, .012])
        e.add(f, F, rough=.9, mat=FUR)
        g = chain([np.array(q) + (0, 0, .024 if not bend else .030) for q in pts], [.012, .026, .025, .003])
        e.cut(g, P, .008)
        e.bump(lambda p: .0012 * noise(p, 70, 1))
        ears[side] = (e, [.048 if not bend else -.048, .262, -.020])
    body = dict(jacket='#7d1626', shirt='#f0e2c8', bow='#17131a', lapel='#17131a', satin=True, w=.88, d=.92, neck=.86, vee=.84,
                waistcoat='#17131a', button='#d8b15a', hand='#b98d62', handmat=FUR, fw=.92, arm=.88, trousers='#17131a')
    eyes = dict(pos=[.062, .198, .086], r=.0365, iris='#5b8f4e', pupil='round', lid='#a87d54', droop=.22, tilt=-4, lash=True)
    return dict(head=s, extra=ears, body=body, eyes=eyes)


def bear():
    """Bruno. Ex-boxer. Calls too much."""
    F, L, D = '#6b4630', '#c39a6b', '#4c2f1f'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.05, -.02), (0, .10, -.02), .105, .118), F, rough=.95, mat=FUR)
    s.add(ell((0, .165, -.03), (.150, .132, .138)), F, .05, .95, FUR)
    s.add(mirror(ell((.105, .115, .015), (.062, .066, .070))), F, .04, .95, FUR)
    s.add(ell((0, .118, .100), (.072, .056, .070)), L, .028, .95, FUR)
    s.add(ell((0, .152, .158), (.034, .024, .022)), '#1a1210', .006, .28, SKIN)
    s.cut(mirror(ell((.014, .148, .178), (.007, .005, .008))), '#080606', .003)
    s.cut(chain([(0, .132, .172), (0, .108, .172)], [.003, .003]), '#2a1510', .005)
    s.cut(mirror(chain([(0, .106, .170), (.030, .094, .160), (.058, .100, .128)], [.0040, .0040, .003])), '#2a1510', .006)
    s.add(mirror(ell((.062, .196, .068), (.044, .040, .040))), F, .025, .95, FUR)
    s.cut(mirror(ell((.062, .194, .090), (.029, .029, .030))), '#140c0a', .004)
    s.add(mirror(chain([(.022, .214, .112), (.062, .236, .110), (.104, .222, .072)], [.012, .017, .012])), D, .014, .95, FUR)
    s.add(mirror(ell((.128, .270, -.045), (.046, .048, .026), rot(0, 15))), F, .018, .95, FUR)
    s.cut(mirror(ell((.130, .270, -.022), (.026, .028, .018), rot(0, 15))), '#8c5f45', .010)
    s.cut(ell((.172, .290, -.040), (.016, .012, .03)), k=.004)                           # torn ear
    s.cut(chain([(-.030, .262, .100), (-.052, .215, .128), (-.080, .150, .108)], [.0025, .0045, .002]), '#b5756a', .006)
    s.add(both(box((-.085, .118, .098), (.030, .012, .03), .005, rot(0, -45, 25)), shell(ell((0, .165, -.03), (.9, .9, .9)), 9)), '#d9b98c', .003, .8, CLOTH)
    s.bump(lambda p: (.0032 * noise(p, 42, 1) + .0016 * noise(p, 95, 4)) * (p[:, 1] < .30) * smooth(.175, .14, p[:, 2]))
    s.paint(lambda p: smooth(.2, .9, noise(p, 14, 2)) * .5, D)
    # Flat cap
    capd = squash(ell((0, .280, .0), (.150, .055, .155), rot(8)), (0, .28, 0), (1, 1, 1))
    s.add(minus(capd, ell((0, .20, -.02), (.15, .07, .15))), '#565a4c', .004, .95)
    s.add(squash(ell((0, .262, .130), (.105, .014, .062), rot(14)), (0, .26, .13), (1, 1, 1)), '#4b4f42', .010, .95)
    s.add(ell((0, .334, -.006), (.012, .008, .012)), '#4b4f42', .004, .95)
    s.paint(lambda p: (((p[:, 0] % .030 < .0022) | (p[:, 2] % .030 < .0022)) & (p[:, 1] > .262)) * .5, '#8a8f78')
    j.add(ell((0, .078, .085), (.050, .026, .056)), L, rough=.95, mat=FUR)
    j.bump(lambda p: .0020 * noise(p, 60, 1))
    body = dict(jacket='#3a2417', shirt='#6f7466', w=1.30, d=1.22, belly=.045, neck=1.45, lapel='#2c1a10', vee=.90, collar=False,
                buttons=2, hand=F, handmat=FUR, fw=1.32, finger=1.0, claw='#2a201a', arm=1.32, trousers='#2a2d36', fold=.005)
    eyes = dict(pos=[.062, .194, .083], r=.0275, iris='#7a4a1c', pupil='round', lid='#5a3a27', droop=.40, tilt=8)
    return dict(head=s, jaw=(j, [0, .09, .02]), body=body, eyes=eyes)


def toad():
    """Madame Oona. Owns the pearls and possibly the building."""
    G, L, D = '#8a7a3c', '#e2d2a0', '#5f5a2c'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.05, -.02), (0, .08, -.02), .105, .115), G, rough=.38, mat=SKIN)
    s.add(ell((0, .125, .0), (.172, .100, .140)), G, .04, .38, SKIN)
    s.add(ell((0, .165, -.02), (.135, .090, .115)), G, .04, .38, SKIN)
    s.add(mirror(ell((.080, .238, .030), (.062, .058, .060))), G, .024, .35, SKIN)
    s.cut(mirror(ell((.086, .242, .058), (.042, .042, .042))), '#241c10', .004)
    s.cut(mirror(ell((.018, .172, .134), (.005, .004, .009))), '#2a2412', .004)
    # A mouth that goes most of the way round
    def lip(p):
        y = .098 + .55 * p[:, 0] ** 2 * 1.4
        return np.hypot(p[:, 1] - y, np.minimum(0, p[:, 2] - .01)) - .0035
    s.cut(lip, '#5e2320', .006)
    s.paint(lambda p: smooth(.0125, .0095, np.abs(p[:, 1] - (.098 + .77 * p[:, 0] ** 2))) * (p[:, 2] > .03) * smooth(.10, .085, np.abs(p[:, 0])), '#a3202e', .22)
    s.paint(lambda p: smooth(.09, .06, p[:, 1] - .77 * p[:, 0] ** 2) * smooth(-.05, .03, p[:, 2]), L)
    rng = np.random.default_rng(5)
    for _ in range(46):
        a, e = rng.uniform(-2.9, 2.9), rng.uniform(.15, 1.25)
        d = np.array([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)])
        c = np.array([0, .13, -.01]) + d * np.array([.165, .118, .135])
        if c[2] > .05 and abs(c[0]) < .13 and c[1] > .20 or c[1] < .12:
            continue
        r = rng.uniform(.006, .014)
        s.add(ell(c, (r, r, r)), D if r > .010 else G, .008, .35, SKIN)
    s.paint(lambda p: smooth(.2, .8, noise(p, 17, 6)) * .6 * smooth(.10, .16, p[:, 1]), D)
    s.paint(lambda p: smooth(.052, .040, np.linalg.norm(np.stack([np.abs(p[:, 0]) - .086, (p[:, 1] - .272) * 1.6, p[:, 2] - .068], 1), axis=1)) * .85, '#5b3a78', .4)
    # Small feathered hat, worn at an angle
    s.add(ell((-.055, .296, -.050), (.060, .022, .055), rot(0, 0, 18)), '#3b1f4e', .004, .8)
    s.add(ell((-.050, .312, -.052), (.042, .026, .040), rot(0, 0, 18)), '#3b1f4e', .008, .8)
    s.add(squash(chain([(-.075, .312, -.03), (-.120, .372, -.055), (-.115, .425, -.10), (-.07, .440, -.14)], [.008, .022, .020, .004]), (-.1, .37, -.06), (.55, 1, 1)), '#7fb0a0', .003, .8, FUR)
    s.add(ell((-.076, .310, -.016), (.012, .012, .009)), '#d8b15a', .001, .2, METAL)
    body = dict(jacket='#4a2a63', shirt='#6d4a86', w=1.18, d=1.18, belly=.050, neck=1.4, lapel=None, buttons=0, collar=False, vee=1.0,
                hand=G, handmat=SKIN, fw=1.12, finger=.92, ring=True, arm=1.12, trousers='#2b1838', pearls=True, fold=.004)
    eyes = dict(pos=[.086, .242, .050], r=.041, iris='#d08a1e', pupil='wide', lid='#6a4a78', droop=.45, tilt=2, lash=True)
    return dict(head=s, body=body, eyes=eyes)


def cat():
    """Smokes. Dealt here once. Not any more."""
    F, D, L = '#7d828c', '#494d57', '#dcdcdc'
    s = Sculpt()
    s.add(cap((0, -.04, -.01), (0, .10, -.01), .068, .082), F, rough=.9, mat=FUR)
    s.add(ell((0, .160, -.015), (.134, .112, .115)), F, .04, .9, FUR)
    s.add(mirror(ell((.100, .125, .015), (.050, .050, .056))), F, .03, .9, FUR)
    for i in range(3):
        s.add(mirror(cap((.120, .130 - i * .026, .010), (.166, .108 - i * .034, -.012), .022, .003)), F, .014, .9, FUR)
    s.add(mirror(ell((.027, .112, .098), (.034, .027, .032))), L, .014, .9, FUR)
    s.add(ell((0, .082, .080), (.030, .024, .030)), L, .016, .9, FUR)
    s.add(ell((0, .168, .080), (.030, .040, .032)), F, .026, .9, FUR)
    s.add(ell((0, .136, .124), (.015, .010, .010)), '#b06a68', .003, .4, SKIN)
    s.cut(chain([(0, .128, .133), (0, .110, .133)], [.002, .002]), '#3a2424', .003)
    s.cut(mirror(chain([(0, .110, .131), (.020, .098, .130), (.044, .104, .116)], [.0028, .0028, .002])), '#3a2424', .004)
    s.add(mirror(ell((.062, .190, .062), (.046, .042, .040))), F, .022, .9, FUR)
    s.cut(mirror(ell((.064, .189, .084), (.036, .034, .034), rot(0, 0, 8))), '#16140f', .004)
    s.add(mirror(chain([(.022, .206, .106), (.064, .232, .102), (.108, .230, .058)], [.007, .010, .006])), D, .010, .9, FUR)
    for sx in (1, -1):
        s.add(squash(cap((sx * .082, .235, -.020), (sx * .118, .345, -.030), .050, .006), (0, .28, -.02), (1, 1, .5)), F, .014, .9, FUR)
        s.cut(squash(cap((sx * .085, .245, .004), (sx * .115, .325, -.012), .032, .003), (0, .28, 0), (1, 1, .6)), '#a87870', .008)
    s.cut(ell((-.134, .315, -.03), (.018, .013, .05), rot(0, 0, 30)), k=.003)
    for i in range(3):
        for sx in (1, -1):
            s.add(chain([(sx * .045, .116 - i * .007, .118), (sx * .11, .122 - i * .014, .125), (sx * .165, .112 - i * .024, .105)], [.0016, .0013, .0007]), '#e8e8e8', 0, .5, HARD)
    s.bump(lambda p: (.0018 * noise(p, 60, 1)) * (np.abs(p[:, 0]) < .15) * smooth(.12, .10, p[:, 2]))
    def tabby(p):
        a = np.abs(p[:, 0])
        top = (np.sin(a * 170) > .45) * smooth(.215, .24, p[:, 1]) * (a < .07)
        side = (np.sin(p[:, 1] * 125 + a * 30) > .35) * smooth(.085, .11, a) * (p[:, 1] < .2)
        back = (np.sin(p[:, 1] * 110) > .3) * smooth(-.02, -.06, p[:, 2])
        return np.maximum(np.maximum(top, side), back) * .85
    s.paint(tabby, D)
    # Dealer's visor
    s.add(both(shell(ell((0, .222, -.012), (.140, .100, .126)), .004), lambda p: np.abs(p[:, 1] - .243 - p[:, 2] * -.10) - .014), '#1c1a18', .002, .6)
    s.add(both(squash(cyl((0, .243, .085), .118, .003, .002, rot(22)), (0, .24, .085), (1, 1, 1)), lambda p: .085 - p[:, 2]), '#1f8a4c', .003, .12, HARD)
    body = dict(jacket='#e2dccb', shirt='#e2dccb', waistcoat='#22252d', bow='#8c1d22', lapel=None, w=.94, neck=.92, vee=1.04, chain=True,
                buttons=3, button='#d8b15a', hand='#7d828c', handmat=FUR, fw=.98, arm=.95, trousers='#22252d')
    eyes = dict(pos=[.064, .189, .079], r=.0335, iris='#c7c63a', pupil='slit', lid='#666b75', droop=.36, tilt=12)
    return dict(head=s, body=body, eyes=eyes)


ALL = dict(croc=croc, crow=crow, hare=hare, bear=bear, toad=toad, cat=cat)


def build(job):
    name, part, out, q = job
    c = ALL[name]()
    o = c['body']
    if part == 'head':
        m = c['head'].mesh((-.30, -.12, -.24), (.30, .46, .38), .0026 * q, 80000, .04)
    elif part == 'jaw':
        m = c['jaw'][0].mesh((-.14, -.02, -.05), (.14, .15, .37), .0025 * q, 16000, .02)
    elif part.startswith('ear'):
        m = c['extra'][part][0].mesh((-.14, -.04, -.08), (.08, .32, .10), .0028 * q, 9000, .02)
    elif part == 'body':
        s = torso(Sculpt(), o)
        if o.get('pearls'):
            for k in range(26):
                a = 2 * np.pi * k / 26
                p = np.array([.118 * np.sin(a), 1.075 - .030 * np.cos(a), .02 + .135 * np.cos(a)])
                s.add(ell(p, (.0135,) * 3), '#efe6d6', 0, .12, HARD)
        m = s.mesh((-.40, -.01, -.28), (.40, 1.26, .50), .0040 * q, 80000, .07, 2 if o.get('stripe') else 3)
    elif part in ('upper', 'fore'):
        m = sleeve(o, part == 'upper').mesh((-.11, -.31, -.11), (.11, .10, .11), .0032 * q, 14000, .03, 2)
    else:
        m = hand(o, part.split('_')[1]).mesh((-.075, -.18, -.06), (.085, .045, .12), .0021 * q, 14000, .015)
    path = Path(out) / f'{name}.{part}.nhm'
    write({part: m}, path)
    return name, part, len(m.faces)


if __name__ == '__main__':
    out, names, q = sys.argv[1], [a for a in sys.argv[2:] if a in ALL] or list(ALL), 1.6 if 'draft' in sys.argv else 1.0
    Path(out).mkdir(parents=True, exist_ok=True)
    jobs, meta = [], {}
    for n in names:
        c = ALL[n]()
        parts = ['body', 'head', 'upper', 'fore', 'hand_rest', 'hand_hold', 'hand_fist'] + (['jaw'] if 'jaw' in c else []) + list(c.get('extra', {}))
        jobs += [(n, p, out, q) for p in parts if 'only' not in sys.argv or p in sys.argv]
        b = c['body']
        meta[n] = dict(eyes=c['eyes'], smoke=c.get('smoke'), jaw=c['jaw'][1] if 'jaw' in c else None,
                       ears={k: v[1] for k, v in c.get('extra', {}).items()}, shoulder=.185 * b.get('w', 1), arm=b.get('arm', 1))
    with Pool(4) as pool:
        tris = {}
        for n, p, t in pool.imap_unordered(build, jobs):
            tris[n] = tris.get(n, 0) + t
    print(tris)
    f = Path(out) / 'meta.json'
    old = json.loads(f.read_text()) if f.exists() else {}
    f.write_text(json.dumps(old | meta, indent=1))
