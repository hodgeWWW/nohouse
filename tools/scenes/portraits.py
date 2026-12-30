"""Turns pictures of the regulars into the oil paintings on the walls.

    python portraits.py TEXTURES picture.png:WIDTH:HEIGHT ...

Writes art0, art1 ... next to the other textures.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, uniform_filter

out = Path(sys.argv[1])
for k, arg in enumerate(sys.argv[2:]):
    path, w, h = arg.rsplit(':', 2)
    w, h = float(w), float(h)
    im = Image.open(path).convert('RGB')
    H = im.height
    cw = min(im.width, int(H * w / h))
    ch = int(cw * h / w)
    im = im.crop(((im.width - cw) // 2, (H - ch) // 2, (im.width + cw) // 2, (H + ch) // 2)).resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    # A warm backdrop where the picture was empty, as painters did it.
    y, x = np.mgrid[0:1024, 0:1024] / 1023
    r = np.random.default_rng(k)
    n = sum(gaussian_filter(r.random((1024, 1024)), s, mode='wrap') * s * 6 for s in (9, 28, 80))
    n = (n - n.mean()) / n.std()
    glow = np.exp(-((x - .5) ** 2 + (y - .42) ** 2) * 6)
    back = np.stack([.20 + .26 * glow, .13 + .17 * glow, .075 + .08 * glow], -1) * (1 + n[..., None] * .10)
    lum = a.max(-1)
    m = gaussian_filter(np.clip((lum - .16) / .10, 0, 1), 3)[..., None]
    a = np.clip(back * (1 - m) + (np.clip(a * 1.25, 0, 1) ** .9) * m, 0, 1)
    # Kuwahara: every point takes the calmest of the four squares next to it.
    for R in (6, 4):
        mean = np.stack([uniform_filter(a[..., c], R + 1) for c in range(3)], -1)
        var = sum(uniform_filter(a[..., c] ** 2, R + 1) - mean[..., c] ** 2 for c in range(3))
        d = R // 2
        ms = [np.roll(mean, (dy, dx), (0, 1)) for dy in (-d, d) for dx in (-d, d)]
        vs = np.stack([np.roll(var, (dy, dx), (0, 1)) for dy in (-d, d) for dx in (-d, d)])
        a = np.take_along_axis(np.stack(ms), vs.argmin(0)[None, ..., None], 0)[0]
    stroke = gaussian_filter(r.random((1024, 1024)), (1.2, 7)) + gaussian_filter(r.random((1024, 1024)), (6, 1.2))
    stroke = (stroke - stroke.mean()) / stroke.std()
    a = a * (1 + stroke[..., None] * .035) * np.array([1.04, .97, .82]) * (1 - .45 * ((x - .5) ** 2 + (y - .5) ** 2) * 2)[..., None]
    h_ = a.mean(-1) * 3 + stroke * .16
    gy, gx = np.gradient(h_)
    nrm = np.stack([-gx * 1.6, gy * 1.6, np.ones_like(gx)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    save = lambda v, s: Image.fromarray((np.clip(v, 0, 1) * 255 + .5).astype(np.uint8)).save(out / f'art{k}_{s}.png')
    save(a, 'c')
    save(nrm * .5 + .5, 'n')
    save(np.stack([np.ones_like(gx), .42 + .05 * stroke, np.zeros_like(gx)], -1), 'm')
