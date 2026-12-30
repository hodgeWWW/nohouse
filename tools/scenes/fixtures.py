"""Lamps that more than one scene hangs over its table."""
from kit import *


def pub_shade(y=2.30, top=3.25):
    """A long green enamel shade on two cords."""
    enamel = mat('enamel', tint=(.012, .055, .038), rough=.18)
    bulb = mat('bulb', tint=(1, .8, .6), glow=(.62, .42, .21))
    cord = mat('cord', tint=(.01, .01, .01), rough=.6)
    brass = mat('shade_brass', tint=(.62, .43, .17), rough=.24, metal=1)
    with thing('shade'), at((0, y, 0)):
        for x in (-.30, .30): pipe(cord, [(x, .18, 0), (x, top - y, 0)], .006)
        lathe(enamel, [(.33, 0), (.325, .012), (.20, .085), (.075, .125), (.055, .17), (.028, .185), (.001, .19)], segs=72, half=.30)
        lathe(bulb, [(.30, .018), (.195, .070), (.07, .107), (0, .110)][::-1], segs=72, half=.30)
        lathe(enamel, [(.33, 0), (.322, .004), (.30, .018)][::-1], segs=72, half=.30)
        lathe(brass, [(.326, -.004), (.336, -.002), (.337, .008), (.328, .012)], segs=72, half=.30)
    lamp('spot', (0, y - .02, 0), (1.0, .76, .49), 2.7, .10, 5.5, 66, (0, 0, 0), True, 1.0, 'lamp')
