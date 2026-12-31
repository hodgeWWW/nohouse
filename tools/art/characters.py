"""The six regulars of NO HOUSE and their dealer. Run: python characters.py OUT_DIR [name ...]"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from sdf import *
import wardrobe as wear
from wardrobe import groove, GOLD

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


# Open, around the deck, closed; and for one's own cards: the hand that shields them and the one that lifts the edge.
HANDS = ('hand_rest', 'hand_hold', 'hand_fist', 'hand_cup', 'hand_pinch')


def near(p, pts, fold=True):
    q = np.stack([np.abs(p[:, 0]) if fold else p[:, 0], p[:, 1], p[:, 2]], 1)
    return chain(pts, [0] * len(pts))(q)


def mouth(s, pts, col, wide=.0024, deep=.0045):
    """A mouth drawn on the front of a face."""
    f = line(pts)
    on = lambda p: np.where(p[:, 2] > .05, f(p), 1)
    s.bump(lambda p: -deep * np.exp(-(on(p) / wide) ** 2) + deep * .30 * np.exp(-((on(p) - wide * 2.6) / (wide * 1.5)) ** 2))
    s.paint(lambda p: smooth(wide * 1.1, wide * .4, on(p)), col, .4, SKIN)


def plume(s, pts, col, wide=.045, n=90, seed=2):
    """An ostrich feather: a quill, and barbs that hang from it."""
    rng = np.random.default_rng(seed)
    P = np.asarray(pts, float)
    s.hair(P, .0016, .0005, '#d9d2b8')
    from scipy.interpolate import PchipInterpolator
    way = PchipInterpolator(np.linspace(0, 1, len(P)), P)
    side = np.cross(P[-1] - P[0], (0, 0, 1.0))
    side /= np.linalg.norm(side)
    c = rgb(col)
    for i in range(n):
        t = .10 + .90 * i / n
        a, d = way(t), way(min(1, t + .03)) - way(t - .03)
        d /= np.linalg.norm(d)
        long = wide * np.sin(np.pi * min(1, .12 + t * .80)) ** .7 * rng.uniform(.8, 1.15)
        for sg in (1, -1):
            out = side * sg + d * .75 + np.array([0, 0, rng.uniform(-.35, .35)])
            out /= np.linalg.norm(out)
            tint = np.clip(c * rng.uniform(.75, 1.2), 0, 1)
            s.hair([a, a + out * long * .55, a + out * long * .92 - np.array([0, long * .30, 0])], .0010, .0004, '#' + ''.join(f'{int(x * 255):02x}' for x in tint), .7, FUR + 0)


def tooth(c, h, r, down=True, lean=0):
    s = -1 if down else 1
    return cap(c, (c[0] + lean, c[1] + s * h, c[2]), r, r * .25)


def croc():
    """Vito. Pinstripes, gold tooth, never blinks first."""
    G, D, L = '#5d7c3b', '#3f5a2b', '#c9c48a'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.04, -.01), (0, .10, -.02), .080, .088), G, rough=.55, mat=SCALES)
    s.add(ell((0, .165, -.025), (.125, .105, .125)), G, .04, .55, SCALES)
    snout = [(0, .135, .06), (0, .125, .17), (0, .122, .285)]
    s.add(squash(chain(snout, [.098, .074, .060]), (0, .13, .1), (1.12, .66, 1)), G, .045, .5, SCALES)
    s.add(mirror(ell((.032, .155, .315), (.024, .020, .026))), G, .018, .5, SCALES)       # nostrils
    s.cut(mirror(ell((.032, .167, .333), (.008, .007, .010))), '#16200e', .004)
    s.add(mirror(ell((.066, .235, .045), (.050, .048, .055))), G, .022, .5, SCALES)       # eye mounds
    s.add(mirror(chain([(.022, .262, .085), (.066, .284, .070), (.112, .262, .035)], [.013, .017, .012])), D, .014, .55, SCALES)
    s.cut(mirror(ell((.070, .240, .072), (.036, .034, .036))), '#1c1410', .006)
    for i in range(5):                                                                   # crest
        s.add(mirror(cap((.030, .262 - i * .034, -.070 - i * .017), (.034, .287 - i * .036, -.094 - i * .02), .013, .004)), D, .012, .6, SCALES)
    s.cut(lambda p: p[:, 1] - (.098 + .010 * np.sin(p[:, 2] * 38)) + 9 * (p[:, 2] < .055), '#5a2a26', .006)
    for i in range(9):
        z = .085 + i * .027
        x = np.interp(z, [.06, .17, .30, .335], [.098, .074, .058, .035])
        big = 1.5 if i in (2, 7) else 1
        gold = i == 7
        s.add(tooth((x, .104, z), .021 * big, .0075 * big ** .5), '#e9b844' if gold else '#efe6c8', 0, .2 if gold else .3, METAL if gold else HARD)
        s.add(tooth((-x, .104, z), .021 * big, .0075 * big ** .5), '#efe6c8', 0, .3, HARD)
    # A row of plates down the snout, wrinkles behind the nostrils and under the eyes
    for i in range(6): s.add(mirror(ell((.018 + .004 * i, .186 + .012 * np.sin(i * .9) + .006 * max(0, 2 - i), .245 - i * .033), (.0105, .0065, .0145))), G, .007, .5, SCALES)
    s.bump(lambda p: -.0022 * np.exp(-((p[:, 2] - .285 + .3 * np.abs(p[:, 0]) + .004 * np.sin(p[:, 1] * 200)) / .0030) ** 2) * (p[:, 1] > .14) - .0016 * np.exp(-((p[:, 2] - .272 + .3 * np.abs(p[:, 0])) / .0026) ** 2) * (p[:, 1] > .14))
    s.bump(lambda p: -.0018 * sum(np.exp(-((np.linalg.norm(np.stack([np.abs(p[:, 0]) - .070, p[:, 1] - .240, p[:, 2] - .065], 1), axis=1) - r) / .0022) ** 2) for r in (.052, .060, .069)) * (p[:, 1] < .235))
    s.bump(lambda p: .0018 * noise(p, 38) * (p[:, 1] < .30))
    s.paint(lambda p: smooth(.05, -.02, p[:, 1]) * smooth(-.02, .05, p[:, 2]), L)
    s.paint(lambda p: smooth(.15, .6, noise(p, 24, 2)) * .5 * smooth(.12, .2, p[:, 1]) * (p[:, 1] < .32), D)
    # Lower jaw, hinged near the ears
    j.add(squash(chain([(0, .075, .03), (0, .068, .16), (0, .070, .265)], [.090, .068, .052]), (0, .07, .1), (1.08, .52, 1)), L, rough=.5, mat=SCALES)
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
    body = dict(wear=wear.suit, jacket='#2c3036', cloth=STRIPE, shirt='#e6dfd0', tie='#8c1d22', tie2='#d8b15a', square='#8c1d22', lapel='#24282e', peak=True, wide=1.12,
                w=1.08, belly=.015, chain=True, button=wear.GOLD, hand=G, handmat=SCALES, claw='#d9d0ad', ring='#7a1020', nr=.104, arm=1.08, waistcoat='#24272c', waistcloth=STRIPE)
    eyes = dict(pos=[.070, .240, .070], r=.034, iris='#e0a020', pupil='slit', lid='#4c6a30', droop=.42, tilt=10)
    return dict(head=s, jaw=(j, [0, .085, .0]), body=body, eyes=eyes, smoke=[.0955, .113, .352])


def crow():
    """Quill. Trench coat, monocle, remembers every hand."""
    K, B, S = '#2c2e3b', '#16161e', '#4b5478'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.05, -.01), (0, .10, -.01), .072, .088), K, rough=.6, mat=FUR)
    s.add(ell((0, .165, -.01), (.122, .125, .128)), K, .04, .6, FUR)
    for row, (y0, y1, r1, m_) in enumerate(((.045, -.045, .112, 19), (.075, .000, .108, 17), (.105, .040, .104, 15))):   # neck ruff
        for a in np.linspace(-165, 165, m_) + row * 5:
            r = np.radians(a)
            d = np.array([np.sin(r), 0, np.cos(r)])
            s.add(chain([d * .066 + (0, y0, -.01), d * (r1 - .010) + (0, (y0 + y1) / 2, -.01), d * r1 + (0, y1, -.01)], [.020, .014, .0015]), K, .005, .6, FUR)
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
    body = dict(wear=wear.suit, jacket='#6d5a41', cloth=GABARDINE, shirt='#2b2a30', tie='#3a4a6b', lapel='#665439', wide=1.16, w=.98, vee=.86, buttons=3, nr=.094,
                end='strap', strap='#3a2a1c', hand='#2a2b36', handmat=SCALES, finger=1.15, fw=.86, claw='#17161a', clawlong=.020, arm=.98, trousers='#26242a')
    eyes = dict(pos=[.066, .190, .086], r=.032, iris='#e8b23a', pupil='round', lid='#3a3c4e', droop=.34, tilt=14)
    return dict(head=s, jaw=(j, [0, .125, .05]), body=body, eyes=eyes, coat=.55, nose=(0, .16, .12), furry=('head',))


def hare():
    """Clementine. Sweet voice, terrifying river bets."""
    F, L, P = '#b98d62', '#f0e2c8', '#d98f85'
    s = Sculpt()
    s.add(cap((0, -.04, -.01), (0, .10, -.01), .062, .078), F, rough=.9, mat=FUR)
    s.add(ell((0, .165, -.015), (.118, .120, .120)), F, .04, .9, FUR)
    s.add(mirror(ell((.046, .112, .082), (.052, .044, .050))), L, .026, .9, FUR)         # muzzle
    s.add(ell((0, .070, .070), (.040, .030, .040)), L, .02, .9, FUR)                    # chin
    s.add(mirror(ell((.086, .130, .040), (.050, .052, .056))), F, .03, .9, FUR)          # cheeks
    s.add(ell((0, .152, .125), (.020, .013, .014)), '#c06a62', .004, .4, NOSE)               # nose
    s.cut(mirror(ell((.009, .149, .138), (.0045, .0030, .005), rot(0, 0, -25))), '#4a2220', .002)
    s.add(mirror(box((.0084, .092, .1290), (.0078, .0175, .0045), .0040)), '#f3ecd8', 0, .22, HARD)
    for side in (1, -1):
        for k in range(4): s.hair([(side * .046, .122 - k * .009, .118), (side * .100, .130 - k * .016, .132), (side * .150, .116 - k * .026, .112)], .00075, .00012, '#f4ead8')
    s.add(mirror(ell((.060, .198, .068), (.046, .050, .042))), F, .022, .9, FUR)
    s.cut(mirror(ell((.062, .198, .092), (.038, .040, .036))), '#2a1714', .004)
    s.add(mirror(chain([(.030, .252, .098), (.062, .266, .092), (.096, .254, .062)], [.003, .0048, .0025])), '#7a5638', .008, .9, FUR)
    s.add(ell((0, .275, .035), (.040, .036, .045)), F, .025, .9, FUR)
    for k in range(5):                                                                  # forelock
        s.add(cap((-.02 + k * .010, .290, .050), (-.036 + k * .018, .318 - abs(k - 2) * .006, .088), .012, .003), '#a5774c', .008, .9, FUR)
    s.paint(lambda p: smooth(.012, -.03, np.abs(p[:, 0]) - .028 - .2 * np.maximum(0, .20 - p[:, 1])) * smooth(.04, .09, p[:, 2]) * .75 * (p[:, 1] < .26), L)
    s.paint(lambda p: smooth(.05, .0, np.linalg.norm(np.stack([np.abs(p[:, 0]) - .098, p[:, 1] - .125, p[:, 2] - .075], 1), axis=1)) * .35, P)
    s.bump(lambda p: .0016 * noise(p, 70, 1) * (p[:, 1] < .30))
    s.paint(lambda p: smooth(1.15, .95, np.linalg.norm((p - (0, .152, .128)) / (.021, .014, .020), axis=1)), '#b8625a', .4, NOSE)
    mouth(s, [(0, .142), (0, .112), (.022, .101), (.046, .106), (.056, .118)], '#4a2422')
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
    body = dict(wear=wear.suit, jacket='#7d1626', cloth=VELVET, shirt='#f0e2c8', bow='#17131a', lapel='#17131a', satin=True, w=.88, d=.92, nr=.082, vee=.84,
                waistcoat='#17131a', button=wear.GOLD, hand=F, handmat=FUR, pads='#b8776a', nail='#c9a58c', fw=.90, arm=.88, trousers='#17131a')
    eyes = dict(pos=[.062, .198, .086], r=.0365, iris='#5b8f4e', pupil='round', lid='#a87d54', droop=.22, tilt=-4, lash=True)
    return dict(head=s, extra=ears, body=body, eyes=eyes, coat=.95, trim=lambda p: smooth(.002, .014, line([(0, .142), (0, .112), (.022, .101), (.046, .106), (.056, .118)])(p) + 9 * (p[:, 2] < .05)), furry=('head', 'ear_l', 'ear_r', *HANDS))


def bear():
    """Bruno. Ex-boxer. Calls too much."""
    F, L, D = '#6b4630', '#c39a6b', '#4c2f1f'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.05, -.02), (0, .10, -.02), .105, .118), F, rough=.95, mat=FUR)
    s.add(ell((0, .165, -.03), (.150, .132, .138)), F, .05, .95, FUR)
    s.add(mirror(ell((.105, .115, .015), (.062, .066, .070))), F, .04, .95, FUR)
    s.add(ell((0, .118, .100), (.072, .056, .070)), L, .028, .95, FUR)
    s.add(ell((0, .152, .158), (.034, .024, .022)), '#1a1210', .006, .30, NOSE)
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
    s.bump(lambda p: (.0032 * noise(p, 42, 1) + .0016 * noise(p, 95, 4)) * (p[:, 1] < .30) * smooth(.175, .14, p[:, 2]))
    s.paint(lambda p: smooth(.2, .9, noise(p, 14, 2)) * .5, D)
    s.mark()
    for ang in (38, -48):
        c_, s_ = np.cos(np.radians(ang)), np.sin(np.radians(ang))
        strip = lambda p, c_=c_, s_=s_: np.where((p[:, 2] > 0) & (p[:, 0] < 0), np.hypot(np.maximum(np.abs((p[:, 0] + .098) * c_ + (p[:, 1] - .128) * s_) - .020, 0), np.maximum(np.abs(-(p[:, 0] + .098) * s_ + (p[:, 1] - .128) * c_) - .0045, 0)) - .0042, .2)
        s.layer(strip, .0085 if ang > 0 else .0105, '#d8b98e', CLOTH, .8, .0014)
    # Flat cap
    capd = squash(ell((0, .280, .0), (.150, .055, .155), rot(8)), (0, .28, 0), (1, 1, 1))
    s.add(minus(capd, ell((0, .20, -.02), (.15, .07, .15))), '#565a4c', .004, .95, CHECK)
    s.add(squash(ell((0, .262, .130), (.105, .014, .062), rot(14)), (0, .26, .13), (1, 1, 1)), '#4b4f42', .010, .95, CHECK)
    s.add(ell((0, .334, -.006), (.012, .008, .012)), '#4b4f42', .004, .95)
    groove(s, lambda p: np.where(p[:, 1] > .29, np.minimum(np.abs(p[:, 0] * .5 + (p[:, 2] + .006) * .866), np.minimum(np.abs(p[:, 0]), np.abs(p[:, 0] * .5 - (p[:, 2] + .006) * .866))), 1), .0018, .0014)
    j.add(ell((0, .078, .085), (.050, .026, .056)), L, rough=.95, mat=FUR)
    j.bump(lambda p: .0020 * noise(p, 60, 1))
    body = dict(wear=wear.suit, jacket='#4a2c1b', cloth=LEATHER, shirt='#6f7466', shirtcloth=RIB, w=1.30, d=1.22, belly=.045, nr=.146, roll='#6f7466', lapel='#3f2516', vee=.90, collar=False, gap=.078,
                buttons=2, hand=F, handmat=FUR, pads='#3a2620', fw=1.28, finger=1.0, claw='#2a201a', arm=1.32, trousers='#2a2d36', full=1.25, reach=.026, sreach=.022)
    eyes = dict(pos=[.062, .194, .083], r=.0275, iris='#7a4a1c', pupil='round', lid='#5a3a27', droop=.40, tilt=8)
    return dict(head=s, jaw=(j, [0, .09, .02]), body=body, eyes=eyes, coat=1.5, nose=(0, .150, .165), trim=lambda p: smooth(.002, .018, near(p, [(0, .132, .172), (0, .106, .170), (.030, .094, .160), (.058, .100, .128)])), furry=('head', 'jaw', *HANDS))


def toad():
    """Madame Oona. Owns the pearls and possibly the building."""
    G, L, D = '#8a7a3c', '#e2d2a0', '#5f5a2c'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.05, -.02), (0, .08, -.02), .105, .115), G, rough=.38, mat=WARTY)
    s.add(ell((0, .125, .0), (.172, .100, .140)), G, .04, .38, WARTY)
    s.add(ell((0, .165, -.02), (.135, .090, .115)), G, .04, .38, WARTY)
    s.add(mirror(ell((.080, .238, .030), (.062, .058, .060))), G, .024, .35, WARTY)
    s.cut(mirror(ell((.086, .242, .058), (.042, .042, .042))), '#241c10', .004)
    s.cut(mirror(ell((.018, .172, .134), (.005, .004, .009))), '#2a2412', .004)
    # A mouth that goes most of the way round
    def lip(p):
        y = .098 + .55 * p[:, 0] ** 2 * 1.4
        return np.hypot(p[:, 1] - y, np.minimum(0, p[:, 2] - .01)) - .0035
    s.bump(lambda p: .0050 * np.exp(-((np.abs(p[:, 1] - (.098 + .77 * p[:, 0] ** 2)) - .0085) / .0055) ** 2) * (p[:, 2] > .02) * smooth(.150, .10, np.abs(p[:, 0])))
    s.cut(lip, '#5e2320', .004)
    s.paint(lambda p: smooth(.0010, -.0010, np.abs(p[:, 1] - (.098 + .77 * p[:, 0] ** 2)) - .0145 * np.sqrt(np.clip(1 - (p[:, 0] / .125) ** 2, 0, 1)) * (1 - .25 * np.exp(-(p[:, 0] / .012) ** 2) * (p[:, 1] > .1))) * (p[:, 2] > .03), '#a3202e', .22)
    s.paint(lambda p: smooth(.09, .06, p[:, 1] - .77 * p[:, 0] ** 2) * smooth(-.05, .03, p[:, 2]), L)
    rng = np.random.default_rng(5)
    for _ in range(46):
        a, e = rng.uniform(-2.9, 2.9), rng.uniform(.15, 1.25)
        d = np.array([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)])
        c = np.array([0, .13, -.01]) + d * np.array([.165, .118, .135])
        if c[2] > .05 and abs(c[0]) < .13 and c[1] > .20 or c[1] < .12:
            continue
        r = rng.uniform(.006, .014)
        s.add(ell(c, (r, r, r)), D if r > .010 else G, .008, .35, WARTY)
    s.paint(lambda p: smooth(.2, .8, noise(p, 17, 6)) * .6 * smooth(.10, .16, p[:, 1]), D)
    s.paint(lambda p: smooth(.052, .040, np.linalg.norm(np.stack([np.abs(p[:, 0]) - .086, (p[:, 1] - .272) * 1.6, p[:, 2] - .068], 1), axis=1)) * .85, '#5b3a78', .4)
    # Small feathered hat, worn at an angle
    s.add(ell((-.055, .296, -.050), (.060, .022, .055), rot(0, 0, 18)), '#3b1f4e', .004, .8)
    s.add(ell((-.050, .312, -.052), (.042, .026, .040), rot(0, 0, 18)), '#3b1f4e', .008, .8)
    plume(s, [(-.075, .312, -.03), (-.112, .365, -.050), (-.135, .420, -.085), (-.105, .455, -.135), (-.055, .440, -.165)], '#7fb0a0')
    s.add(ell((-.076, .310, -.016), (.012, .012, .009)), '#d8b15a', .001, .2, METAL)
    body = dict(wear=wear.dress, jacket='#4a2a63', cloth=VELVET, gloss=.6, w=1.18, d=1.18, belly=.050, nr=.122, drape=True, pearls='#efe6d6', brooch='#1f7a52', shirt='#4a2a63',
                end='rib', roll='#3a2050', neck=False, trim='#2f1a42', hand=G, handmat=WARTY, fw=1.10, finger=.92, round=True, web=True, ring='#7a1020', arm=1.12, trousers='#2b1838', full=.8, reach=.024)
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
    s.add(ell((0, .137, .124), (.0165, .0105, .010)), '#a8605e', .003, .4, NOSE)
    s.cut(mirror(ell((.0085, .134, .133), (.0040, .0026, .004), rot(0, 0, -25))), '#3a1c1c', .0015)
    s.add(mirror(ell((.062, .190, .062), (.046, .042, .040))), F, .022, .9, FUR)
    s.cut(mirror(ell((.064, .189, .084), (.036, .034, .034), rot(0, 0, 8))), '#16140f', .004)
    s.add(mirror(chain([(.022, .206, .106), (.064, .232, .102), (.108, .230, .058)], [.007, .010, .006])), D, .010, .9, FUR)
    for sx in (1, -1):
        s.add(squash(cap((sx * .082, .235, -.020), (sx * .118, .345, -.030), .050, .006), (0, .28, -.02), (1, 1, .5)), F, .014, .9, FUR)
        s.cut(squash(cap((sx * .085, .245, .004), (sx * .115, .325, -.012), .032, .003), (0, .28, 0), (1, 1, .6)), '#a87870', .008)
    s.cut(ell((-.134, .315, -.03), (.018, .013, .05), rot(0, 0, 30)), k=.003)
    for i in range(4):
        for sx in (1, -1): s.hair([(sx * .040, .118 - i * .007, .122), (sx * .105, .128 - i * .013, .134), (sx * .175, .112 - i * .026, .108)], .0009, .00012, '#f4f4f4')
    s.bump(lambda p: (.0018 * noise(p, 60, 1)) * (np.abs(p[:, 0]) < .15) * smooth(.12, .10, p[:, 2]))
    mouth(s, [(0, .130), (0, .108), (.020, .097), (.040, .100), (.052, .110)], '#3a2020')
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
    body = dict(wear=wear.waistcoat, jacket='#cfc8b6', shirt='#cfc8b6', waistcoat='#22252d', bow='#8c1d22', w=.94, nr=.090, chain=True, cloth=CLOTH, garter='#22252d',
                end='shirt', hand=F, handmat=FUR, pads='#8a5a58', claw='#d8d0c4', clawlong=.006, fw=.96, arm=.95, trousers='#22252d')
    eyes = dict(pos=[.064, .189, .079], r=.0335, iris='#c7c63a', pupil='slit', lid='#666b75', droop=.36, tilt=12)
    return dict(head=s, body=body, eyes=eyes, coat=1.35, nose=(0, .136, .124), trim=lambda p: smooth(.002, .016, line([(0, .130), (0, .108), (.020, .097), (.040, .100), (.052, .110)])(p) + 9 * (p[:, 2] < .05)), furry=('head', *HANDS))


def nordic(s, body):
    """Snowflakes and little trees round the shoulders of a jersey."""
    W = body.W
    white, red = '#ece4d2', '#a52a2a'
    u = lambda p: (np.arctan2(p[:, 0], p[:, 2] + .02) * .145 + .012) % .024 - .012
    row = lambda p, y, h: np.abs(p[:, 1] - y - .22 * np.minimum(np.abs(p[:, 0]), .14)) < h
    s.paint(lambda p: (row(p, 1.040, .0024) | row(p, .930, .0024) | row(p, .918, .0024)) * 1., white)
    s.paint(lambda p: row(p, 1.029, .0042) * (np.abs(u(p)) < .0062) * 1., red)
    def star(p):
        x, y = u(p), p[:, 1] - .985 - .22 * np.minimum(np.abs(p[:, 0]), .14)
        a = (np.abs(np.abs(x) - np.abs(y)) < .0019) | (np.abs(x) < .0015) | (np.abs(y) < .0015)
        return a * (np.maximum(np.abs(x), np.abs(y)) < .0105) * 1.
    s.paint(star, white)
    s.paint(lambda p: (np.abs(p[:, 1] - .947 - .22 * np.minimum(np.abs(p[:, 0]), .14) - .0045 * np.sign(np.sin(p[:, 0] * 262))) < .0032) * 1., red)
    s.paint(lambda p: ((np.abs(u(p)) < .0016) & (p[:, 1] < .905) & (np.abs((p[:, 1] % .020) - .010) < .0022)) * 1., white)


def fox(where):
    """The dealer. Always correct, always amused. Dresses for the place."""
    F, L, D = '#bf5a22', '#efe4d2', '#2b1b16'
    s, j = Sculpt(), Sculpt()
    s.add(cap((0, -.045, -.012), (0, .10, -.012), .060, .076), F, rough=.9, mat=FUR)
    s.add(ell((0, .168, -.018), (.116, .104, .112)), F, .04, .9, FUR)
    for i in range(3): s.add(mirror(cap((.092, .134 - i * .022, .014), (.146 - i * .010, .098 - i * .036, -.020), .034 - i * .005, .003)), F, .018, .9, FUR)
    s.add(squash(chain([(0, .142, .050), (0, .132, .125), (0, .125, .178)], [.060, .036, .0215]), (0, .135, .1), (1, .84, 1)), F, .030, .9, FUR)
    s.add(ell((0, .182, .075), (.026, .030, .040)), F, .024, .9, FUR)
    s.add(ell((0, .133, .198), (.0165, .0125, .0130)), '#17100e', .003, .3, NOSE)
    s.cut(mirror(ell((.0088, .131, .208), (.0040, .0030, .0045), rot(0, 0, -20))), '#060404', .0015)
    s.add(mirror(ell((.057, .192, .062), (.040, .037, .038))), F, .022, .9, FUR)
    s.cut(mirror(ell((.059, .190, .083), (.0325, .0290, .030), rot(0, 0, 14))), '#160d0a', .004)
    s.add(mirror(chain([(.026, .219, .098), (.058, .2265, .094), (.090, .2180, .066)], [.0040, .0062, .0035])), '#8a3a14', .007, .9, FUR)
    for sx in (1, -1):
        s.add(squash(cap((sx * .070, .235, -.022), (sx * .108, .372, -.036), .050, .005), (0, .28, -.02), (1, 1, .52)), F, .016, .9, FUR)
        s.cut(squash(cap((sx * .073, .245, .004), (sx * .104, .345, -.014), .031, .003), (0, .28, 0), (1, 1, .6)), '#d8b8a0', .008)
    s.bump(lambda p: .0014 * noise(p, 60, 1) * (p[:, 2] < .12))
    # White below, dark on the tips of the ears, a thin line from eye to nose
    white = lambda p: smooth(.010, -.012, p[:, 1] - (.122 + .16 * np.clip(np.abs(p[:, 0]) - .02, 0, .2)) + .010 * noise(p, 26, 1)) * smooth(-.070, -.030, p[:, 2])
    s.paint(white, L)
    s.paint(lambda p: smooth(.300, .322, p[:, 1] + .010 * noise(p, 30, 4)) * (np.abs(p[:, 0]) > .06), D)
    s.paint(lambda p: smooth(.0065, .0030, np.abs(p[:, 1] - np.interp(p[:, 2], [.10, .175], [.170, .140])) + 9 * (np.abs(p[:, 0]) < .012)) * smooth(.095, .110, p[:, 2]) * smooth(.185, .165, p[:, 2]) * .8, '#5a2a14')
    s.paint(lambda p: smooth(1.12, .96, np.linalg.norm((p - (0, .133, .198)) / (.0170, .0130, .0135), axis=1)), '#17100e', .3, NOSE)
    for i in range(3):
        for sx in (1, -1): s.hair([(sx * .020, .128 - i * .007, .160), (sx * .075, .130 - i * .014, .162), (sx * .125, .112 - i * .024, .128)], .0007, .0001, '#1c1412')
    # Lower jaw
    j.add(squash(chain([(0, .098, .045), (0, .098, .110), (0, .102, .166)], [.044, .025, .0125]), (0, .1, .1), (1, .70, 1)), L, rough=.9, mat=FUR)
    j.cut(lambda p: .1135 + .020 * np.clip(p[:, 2] - .10, 0, 1) - p[:, 1], '#4a2420', .002)
    s.cut(lambda p: np.where((p[:, 2] > .075) & (p[:, 2] < .19), np.abs(p[:, 1] - .1105 - .02 * (p[:, 2] - .10)) - .0016, 1), '#3a1c18', .002)
    trim = lambda p: smooth(.0, .012, np.abs(p[:, 1] - .1105)) * np.where(p[:, 2] > .09, 1, 1.)
    body = dict(w=.94, d=.96, nr=.084, arm=.92, hand='#2b1b16', handmat=FUR, pads='#5a3a34', claw='#cfc4b4', clawlong=.005, fw=.90, finger=1.06, shirt='#d8d2c4', trousers='#22252d')
    if where == 'bar':
        body |= dict(wear=wear.waistcoat, jacket='#cfc9ba', waistcoat='#1e1f24', waistcloth=HERRING, bow='#15131a', cloth=CLOTH, garter='#7d1626', end='shirt', chain=True, tag=True, shirt='#cfc9ba')
    elif where == 'lake':
        body |= dict(wear=wear.dress, jacket='#2f4258', cloth=KNIT, gloss=.95, roll='#ece4d2', end='rib', paint=nordic, full=.9, reach=.028, sreach=.024, trousers='#4a3a2a')
        wool = '#a52a2a'
        cone = lambda p: np.maximum(ell((0, .230, -.022), (.126, .108, .126))(p), .240 + .10 * p[:, 2] - p[:, 1])
        s.add(cone, wool, .002, .95, KNIT)
        s.add(lambda p: np.hypot(np.hypot(p[:, 0], (p[:, 2] + .022)) - .1185, (p[:, 1] - .249 - .10 * p[:, 2]) * .55) - .0125, '#ece4d2', .002, .95, RIB)
        s.add(ell((0, .350, -.030), (.030, .028, .030)), '#ece4d2', .003, .95, FUR)
        for sx in (1, -1):                                                              # ears come through the wool
            s.add(squash(cap((sx * .084, .268, -.022), (sx * .114, .385, -.036), .038, .004), (0, .28, -.02), (1, 1, .55)), F, .003, .9, FUR)
            s.cut(squash(cap((sx * .087, .282, .000), (sx * .110, .358, -.014), .024, .003), (0, .28, 0), (1, 1, .6)), '#d8b8a0', .006)
        s.paint(lambda p: smooth(.322, .340, p[:, 1] + .010 * noise(p, 30, 4)) * (np.abs(p[:, 0]) > .07), D)
    elif where == 'ship':
        body |= dict(wear=wear.flightsuit, jacket='#c9ccd0', accent='#d2561c', cloth=RIPSTOP, end='ring', trousers='#c9ccd0', shirt='#c9ccd0', sreach=.024)
        # Headset
        s.add(lambda p: np.maximum(np.abs(np.hypot(p[:, 0] / .98, p[:, 1] - .172) - .124) - .0045, np.maximum(np.abs(p[:, 2] + .020) - .0095, .165 - p[:, 1])) - .0015, '#23262d', 0, .4, HARD)
        s.add(mirror(cyl((.122, .160, -.018), .034, .012, .006, rot(0, 0, 90))), '#c9ccd0', 0, .35, HARD)
        s.add(mirror(cyl((.110, .160, -.018), .037, .009, .006, rot(0, 0, 90))), '#23262d', 0, .7, LEATHER)
        s.add(mirror(cyl((.135, .160, -.018), .013, .0025, .001, rot(0, 0, 90))), '#d2561c', 0, .3, HARD)
        s.hair([(.124, .148, -.002), (.118, .108, .060), (.078, .088, .128), (.045, .092, .158)], .0030, .0024, '#23262d')
        s.add(ell((.042, .093, .160), (.012, .0078, .0085)), '#17181c', 0, .8, CLOTH)
    elif where == 'sub':
        body |= dict(wear=wear.suit, jacket='#1a2238', cloth=TWEED, lapel='#1a2238', shirt='#d8d2c4', tie='#121318', double=True, peak=True, wide=1.05, vee=.845, buttons=0, end='gold', trousers='#1a2238')
        # Cap: white crown, black band, gold leaves, a black peak
        top = squash(ell((0, .305, -.020), (.158, .040, .150), rot(7)), (0, .3, 0), (1, 1, 1))
        s.add(top, '#dedad0', .004, .8, CLOTH)
        s.add(lambda p: np.maximum(np.abs(np.hypot(p[:, 0], (p[:, 2] + .014) / 1.03) - .1165) - .0060, np.abs(p[:, 1] - .262 + .06 * p[:, 2]) - .024) - .002, '#15161c', .001, .8, RIB)
        s.add(lambda p: np.maximum(np.abs(np.hypot(p[:, 0], (p[:, 2] + .014) / 1.03) - .1215) - .0022, np.abs(p[:, 1] - .243 + .06 * p[:, 2]) - .0040) - .001, GOLD, 0, .25, METAL)
        def peak(p):
            r_ = np.hypot(p[:, 0], (p[:, 2] + .010) / 1.05)
            k = np.clip(r_ - .110, 0, .1) + .10 * np.abs(p[:, 0])
            return np.maximum.reduce([np.abs(p[:, 1] - .246 + .62 * k) * .8 - .0022, np.hypot(p[:, 0] / 1.02, (p[:, 2] - .030) / .98) - .128, .108 - r_, .034 - p[:, 2]]) - .001
        s.add(peak, '#0c0c10', 0, .10, HARD)
        s.add(ell((0, .272, .1125), (.013, .016, .006)), GOLD, 0, .25, METAL)
        for sg in (1, -1):
            for k in range(6):
                t = -.9 + k * .38
                s.add(ell((sg * .0235 * np.cos(t), .270 + .0215 * np.sin(t), .1115), (.0070, .0032, .0032), rot(0, 0, sg * np.degrees(t) + 90)), GOLD, 0, .25, METAL)
        # Made to measure: the crown has an opening for each ear, bound with dark cord.
        whole = [squash(cap((sx * .086, .268, -.028), (sx * .128, .408, -.046), .058, .006), (0, .28, -.02), (1, 1, .50)) for sx in (1, -1)]
        ears = [lambda p, e=e: np.maximum(e(p), .304 - p[:, 1]) for e in whole]
        for sx, ear, e in zip((1, -1), ears, whole):
            s.add(lambda p, e=e: np.maximum(np.hypot(e(p) - .0035, top(p) - .001) - .0042, .285 - p[:, 1]), '#15161c', .001, .7, RIB)
            s.add(ear, F, .001, .9, FUR)
            inner = squash(cap((sx * .090, .280, .000), (sx * .124, .386, -.020), .041, .004), (0, .28, 0), (1, 1, .55))
            s.cut(lambda p, inner=inner: np.maximum.reduce([inner(p), .0082 - top(p), .305 - p[:, 1]]), '#d8b8a0', .004)
        s.paint(lambda p: smooth(.356, .378, p[:, 1] + .010 * noise(p, 30, 4)) * (np.minimum(ears[0](p), ears[1](p)) < .003), D)
    eyes = dict(pos=[.059, .190, .078], r=.0300, iris='#c98a1c', pupil='slit', lid='#a34c1c', droop=.24, tilt=14)
    return dict(head=s, jaw=(j, [0, .105, .035]), body=body, eyes=eyes, coat=1.2, nose=(0, .133, .198), trim=trim, furry=('head', 'jaw', *HANDS))


ALL = dict(croc=croc, crow=crow, hare=hare, bear=bear, toad=toad, cat=cat, foxbar=lambda: fox('bar'), foxlake=lambda: fox('lake'), foxship=lambda: fox('ship'), foxsub=lambda: fox('sub'))


def groom(c, part, v, n):
    """Which way the hair lies at each point, and how long it is in centimetres."""
    o = c['body']
    long = c.get('coat', 1.2)
    if part.startswith('hand'):
        d = np.tile(np.array([0, -1, -.15], np.float32), (len(v), 1))
        size = np.full(len(v), min(long * .34, .42)) * smooth(-.175, -.10, v[:, 1]) + .10
    elif part.startswith('ear'):
        d = np.stack([v[:, 0] * 2, np.full(len(v), .6), np.full(len(v), -.5)], 1)
        size = np.full(len(v), long * .42)
    else:
        nose = np.array(c.get('nose', (0, .135, .140)), np.float32)
        d = v - nose
        far = np.linalg.norm(d, axis=1)
        d = d / np.maximum(far, 1e-4)[:, None]
        d[:, 1] -= .55 * smooth(.05, .16, far)
        size = long * (.16 + .84 * smooth(.035, .150, far))
        e, r = np.array(c['eyes']['pos'], np.float32), c['eyes']['r']
        eye = np.linalg.norm(np.stack([np.abs(v[:, 0]), v[:, 1], v[:, 2]], 1) - e, axis=1)
        size = size * smooth(r * .95, r * 2.0, eye)
        # Cheeks and nape hang longer.
        size = size * (1 + .55 * smooth(.085, .13, np.abs(v[:, 0])) * smooth(.19, .13, v[:, 1]) + .3 * smooth(.05, -.02, v[:, 1]))
        if 'trim' in c: size = size * c['trim'](v)
    side = np.cross(np.array([0, 1, 0], np.float32), n)
    side[:, 0] += .0001
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(n, side)
    return np.stack([np.arctan2((d * up).sum(1), (d * side).sum(1)) / (2 * np.pi), size], 1)


def coat(c, part, sculpt, lo, hi, res):
    """The hairy part of a sculpt once more, thinner, for the layers of fur."""
    m = sculpt.mesh(lo, hi, res, None, .04, 1)
    hairy = np.abs(m['uv'][:, 1] - FUR) < .01
    f = m['f'][hairy[m['f']].all(1)]
    keep, f = np.unique(f, return_inverse=True)
    m = {k: m[k][keep] for k in ('v', 'n', 'c')} | dict(f=f.reshape(-1, 3))
    # Hair does not stand on every little bump.
    m['uv'] = groom(c, part, m['v'], m['n'])
    return m


def bones(o):
    return .185 * o.get('w', 1.0)


BOX = dict(head=((-.30, -.12, -.24), (.30, .46, .38)), jaw=((-.14, -.02, -.05), (.14, .15, .37)), ear=((-.14, -.04, -.08), (.08, .32, .10)), hand=((-.075, -.20, -.06), (.085, .045, .12)))


def build(job):
    name, part, out, q = job
    c = ALL[name]()
    o = c['body']
    arm = part in ('upper', 'fore')
    fur = part.endswith('_fur')
    if fur: part = part[:-4]
    kind = 'hand' if part.startswith('hand') else 'ear' if part.startswith('ear') else part
    s = dict(head=lambda: c['head'], jaw=lambda: c['jaw'][0], ear=lambda: c['extra'][part][0], body=lambda: o['wear'](o), upper=lambda: wear.sleeve(o, True), fore=lambda: wear.sleeve(o, False), hand=lambda: wear.hand(o, part.split('_')[1]))[kind]()
    if fur:
        m = coat(c, part, s, *BOX[kind], dict(head=.0042, jaw=.0042, ear=.0042, hand=.0030)[kind] * q)
        part += '_fur'
    elif part == 'head': m = s.mesh(*BOX['head'], .0021 * q, 170000, .04, 3)
    elif part == 'jaw': m = s.mesh(*BOX['jaw'], .0019 * q, 40000, .02, 2)
    elif kind == 'ear': m = s.mesh(*BOX['ear'], .0021 * q, 20000, .02, 2)
    elif part == 'body': m = s.mesh((-.40, -.01, -.28), (.40, 1.26, .50), .0027 * q, 220000, .05, 1)
    elif arm: m = s.mesh((-.12, -.31, -.12), (.12, .11, .12), .0021 * q, 50000, .03, 1)
    else: m = s.mesh(*BOX['hand'], .00125 * q, 46000 if part.endswith('rest') else 30000, .015, 2)
    # Sleeves are thinner than the body: threads go round them more often.
    if arm: m['uv'][:, 1] += 2
    write(m, Path(out) / f'{name}.{part}.bin')
    return name, part, len(m['f'])


if __name__ == '__main__':
    out, names, q = sys.argv[1], [a for a in sys.argv[2:] if a in ALL] or list(ALL), float(next((a[2:] for a in sys.argv if a.startswith('q=')), 1))
    only = [a for a in sys.argv[2:] if a in ('head', 'jaw', 'ear', 'body', 'upper', 'fore', 'hand')]
    Path(out).mkdir(parents=True, exist_ok=True)
    jobs = []
    f = Path(out) / 'characters.json'
    info = json.loads(f.read_text()) if f.exists() else {}
    for n in names:
        c = ALL[n]()
        o = c['body']
        # The dealer has no cards to look at.
        hands = HANDS[:3] if n.startswith('fox') else HANDS
        info[n] = dict(eyes=c['eyes'], smoke=c.get('smoke'), jaw=c['jaw'][1] if 'jaw' in c else None, ears={k: v[1] for k, v in c.get('extra', {}).items()}, shoulder=round(bones(o), 4), arm=o.get('arm', 1.0),
                       furry=[p for p in ('head', 'jaw', 'ear_l', 'ear_r', *hands) if p in c.get('furry', ())])
        parts = ['body', 'head'] + ['jaw'] * ('jaw' in c) + list(c.get('extra', {})) + ['upper', 'fore', *hands]
        parts += [p + '_fur' for p in info[n]['furry']]
        jobs += [(n, p, out, q) for p in parts if not only or any(p.startswith(k) for k in only)]
    with Pool(4) as p:
        for r in p.imap_unordered(build, jobs, 1): print(*r, flush=True)
    f.write_text(json.dumps(info, indent=1))
