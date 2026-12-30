"""Prints the 52 card faces and the back. python cards.py PORTRAIT_DIR OUT_DIR"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
S = 3                                   # supersampling
W, H = 400, 560
FONT = str(Path(__file__).parents[2] / 'client/assets/fonts/AbrilFatface-Regular.ttf')
PAPER, RED, INK, GOLD = (238, 228, 205), (164, 26, 32), (26, 24, 30), (190, 146, 62)
COURT = {('K', 1): 'bear', ('K', 0): 'croc', ('Q', 1): 'hare', ('Q', 0): 'toad', ('J', 1): 'cat', ('J', 0): 'crow'}


def pip(suit, size, col):
    n = size * 4
    im = Image.new('L', (n, n), 0)
    d = ImageDraw.Draw(im)
    e = lambda x, y, r: d.ellipse([(x - r) * n, (y - r) * n, (x + r) * n, (y + r) * n], fill=255)
    p = lambda pts: d.polygon([(x * n, y * n) for x, y in pts], fill=255)
    t = np.linspace(0, 1, 40)
    if suit == 'd':
        c = [(.5, .02), (.87, .5), (.5, .98), (.13, .5)]
        pts = []
        for i in range(4):
            a, b = np.array(c[i]), np.array(c[(i + 1) % 4])
            m = (a + b) / 2 * .90 + .05
            pts += [tuple((1 - u) ** 2 * a + 2 * u * (1 - u) * m + u * u * b) for u in t]
        p(pts)
    elif suit in 'hs':
        a = np.linspace(0, 2 * np.pi, 200)
        x, y = 16 * np.sin(a) ** 3, 13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)
        if suit == 'h':
            p(list(zip(.5 + x / 35, .47 - y / 34)))
        else:
            p(list(zip(.5 + x / 36, .42 + y / 38)))
            p([(.5, .55), (.55, .80), (.68, .95), (.32, .95), (.45, .80)])
    else:
        e(.5, .25, .205), e(.27, .56, .205), e(.73, .56, .205), e(.5, .48, .12)
        p([(.5, .5), (.55, .80), (.68, .95), (.32, .95), (.45, .80)])
    im = im.resize((size, size), Image.LANCZOS)
    r = Image.new('RGBA', (size, size), col + (0,))
    r.putalpha(im)
    return r


def paper(seed=1):
    r = np.random.default_rng(seed)
    n = Image.fromarray((r.random((H * S // 6, W * S // 6)) * 255).astype(np.uint8)).resize((W * S, H * S), Image.BICUBIC)
    n = np.asarray(n, np.float32)[..., None] / 255
    y, x = np.mgrid[0:H * S, 0:W * S]
    edge = np.minimum(np.minimum(x, W * S - x), np.minimum(y, H * S - y))[..., None] / (26 * S)
    base = np.array(PAPER, np.float32) * (0.965 + .05 * n) * (0.86 + .14 * np.clip(edge, 0, 1) ** .5)
    return Image.fromarray(base.clip(0, 255).astype(np.uint8)).convert('RGBA')


PAPER_IM = paper()


def court(name, red):
    """Four-ink print of a character, for the top half of the card."""
    im = Image.open(src / f'{name}.png').convert('RGBA')
    a = np.asarray(im, np.float32) / 255
    lum = (a[..., :3] @ [.35, .5, .15]) ** .9
    sat = a[..., :3].max(2) - a[..., :3].min(2)
    m = a[..., 3] > .5
    vals = lum[m]
    q = np.quantile(vals, [.16, .42, .74])
    inks = [INK, RED if red else (44, 66, 92), GOLD, PAPER]
    lv = np.digitize(lum, q)
    lv = np.where((lv == 2) & (sat < .10), 3, lv)
    o = np.zeros(a.shape, np.uint8)
    for i, c in enumerate(inks):
        o[lv == i] = c + (255,)
    o[~m] = 0
    pic = Image.fromarray(o).filter(ImageFilter.ModeFilter(7))
    line = Image.fromarray((m * 255).astype(np.uint8))
    fat = line.filter(ImageFilter.MaxFilter(9))
    base = Image.new('RGBA', im.size, INK + (0,))
    base.putalpha(fat)
    return Image.alpha_composite(base, pic)


def corner(c, rank, suit, col):
    f = ImageFont.truetype(FONT, 92 * S)
    lay = Image.new('RGBA', c.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    txt = '10' if rank == 'T' else rank
    if txt == '10':
        f = ImageFont.truetype(FONT, 78 * S)
    d.text((50 * S, 24 * S), txt, font=f, fill=col, anchor='mt')
    p = pip(suit, 48 * S, col)
    lay.alpha_composite(p, (26 * S, 104 * S))
    c.alpha_composite(lay)
    c.alpha_composite(lay.rotate(180))


SPOTS = {2: [(1, 0), (1, 6)], 3: [(1, 0), (1, 3), (1, 6)], 4: [(0, 0), (2, 0), (0, 6), (2, 6)],
         5: [(0, 0), (2, 0), (1, 3), (0, 6), (2, 6)], 6: [(0, 0), (2, 0), (0, 3), (2, 3), (0, 6), (2, 6)],
         7: [(0, 0), (2, 0), (1, 1.5), (0, 3), (2, 3), (0, 6), (2, 6)],
         8: [(0, 0), (2, 0), (1, 1.5), (0, 3), (2, 3), (1, 4.5), (0, 6), (2, 6)],
         9: [(0, 0), (2, 0), (0, 2), (2, 2), (1, 3), (0, 4), (2, 4), (0, 6), (2, 6)],
         10: [(0, 0), (2, 0), (1, 1), (0, 2), (2, 2), (0, 4), (2, 4), (1, 5), (0, 6), (2, 6)]}


def finish(c, name):
    mask = Image.new('L', c.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W * S - 1, H * S - 1], 26 * S, fill=255)
    c.putalpha(mask)
    c.resize((W, H), Image.LANCZOS).save(out / f'{name}.png')


for suit in 'cdhs':
    red = suit in 'dh'
    col = RED if red else INK
    for ri, rank in enumerate('23456789TJQKA'):
        c = PAPER_IM.copy()
        n = ri + 2
        if n <= 10:
            p = pip(suit, 74 * S, col)
            for x, y in SPOTS[n]:
                q = p if y <= 3 else p.rotate(180)
                c.alpha_composite(q, (int((126 + x * 74 - 37) * S), int((112 + y * 56 - 37) * S)))
        elif rank == 'A':
            c.alpha_composite(pip(suit, 230 * S, col), ((W // 2 - 115) * S, (H // 2 - 115) * S))
            if suit == 's':
                f = ImageFont.truetype(FONT, 21 * S)
                ImageDraw.Draw(c).text((W * S // 2, (H // 2 + 6) * S), 'NO HOUSE', font=f, fill=PAPER, anchor='mm')
        else:
            x0, y0, x1, y1 = 88, 52, W - 88, H - 52
            d = ImageDraw.Draw(c)
            top = Image.new('RGBA', ((x1 - x0) * S, (H // 2 - y0) * S), (0, 0, 0, 0))
            td = ImageDraw.Draw(top)
            cx, cy = top.width / 2, top.height * .60
            for k in range(36):                                   # sunburst
                if k % 2 == 0:
                    a, b = np.radians([k * 10, k * 10 + 10])
                    R = 500 * S
                    td.polygon([(cx, cy), (cx + R * np.cos(a), cy + R * np.sin(a)), (cx + R * np.cos(b), cy + R * np.sin(b))], fill=(222, 203, 160, 255))
            pic = court(COURT[(rank, int(red))], red)
            b = pic.getbbox()
            pic = pic.crop(b)
            tall = top.height * (1.10 if COURT[(rank, int(red))] in ('hare', 'toad') else 1.16)
            pic = pic.resize((int(pic.width * tall / pic.height), int(tall)), Image.LANCZOS)
            top.paste(pic, (int(cx - pic.width / 2), int(max(6 * S, top.height - tall * .90))), pic)
            c.alpha_composite(top, (x0 * S, y0 * S))
            c.alpha_composite(top.rotate(180), (x0 * S, H * S // 2))
            d = ImageDraw.Draw(c)
            d.rectangle([x0 * S, (H // 2 - 5) * S, x1 * S, (H // 2 + 5) * S], fill=GOLD + (255,))
            d.rectangle([x0 * S, (H // 2 - 2) * S, x1 * S, (H // 2 + 2) * S], fill=INK + (255,))
            d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], outline=INK + (255,), width=3 * S)
        corner(c, rank, suit, col)
        finish(c, rank + suit)

# Back: concentric diamonds around a closed eye. Nobody is watching the table.
c = PAPER_IM.copy()
d = ImageDraw.Draw(c)
d.rounded_rectangle([18 * S, 18 * S, (W - 18) * S, (H - 18) * S], 14 * S, fill=(92, 14, 20, 255))
y, x = np.mgrid[0:H * S, 0:W * S] / S
u = np.abs(x - W / 2) / 1.0 + np.abs(y - H / 2) * .72
v = np.abs(((x - W / 2) * .5 + (y - H / 2) * .36) % 22 - 11) < 1.6
v |= np.abs(((x - W / 2) * .5 - (y - H / 2) * .36) % 22 - 11) < 1.6
ring = (np.abs(u - 118) < 4) | (np.abs(u - 130) < 1.5)
inside = (x > 30) & (x < W - 30) & (y > 30) & (y < H - 30)
arr = np.asarray(c).copy()
g = np.array(GOLD + (255,), np.uint8)
arr[inside & v & (u > 130)] = (150, 48, 42, 255)
arr[inside & ring] = g
fr = (np.abs(x - W / 2) < W / 2 - 28) & (np.abs(y - H / 2) < H / 2 - 28) & ~((np.abs(x - W / 2) < W / 2 - 31) & (np.abs(y - H / 2) < H / 2 - 31))
arr[fr] = g
c = Image.fromarray(arr)
d = ImageDraw.Draw(c)
d.arc([(W / 2 - 58) * S, (H / 2 - 62) * S, (W / 2 + 58) * S, (H / 2 + 26) * S], 20, 160, fill=GOLD + (255,), width=7 * S)
for a in (35, 62, 90, 118, 145):
    r = np.radians(a)
    cx, cy = W / 2, H / 2 - 18
    d.line([((cx + 58 * np.cos(r)) * S, (cy + 44 * np.sin(r)) * S), ((cx + 76 * np.cos(r)) * S, (cy + 66 * np.sin(r)) * S)], fill=GOLD + (255,), width=6 * S)
finish(c, 'back')
