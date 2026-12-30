"""Printed matter: table felt, menu portraits. python prints.py PORTRAIT_DIR OUT_DIR"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
F = Path(__file__).parents[2] / 'client/assets/fonts'
# The felt: 1024 pixels to the metre. Sizes match TABLE_R and TABLE_L in room.gd.
W, H, M = 3072, 1680, 1024
R, L = 0.75, 0.68
SS = 2
im = Image.new('L', (W * SS, H * SS), 0)
d = ImageDraw.Draw(im)
def oval(inset, w):
    r = (R - inset) * M
    d.rounded_rectangle([v * SS for v in (W / 2 - L * M - r, H / 2 - r, W / 2 + L * M + r, H / 2 + r)], radius=r * SS, outline=255, width=w * SS)
oval(0.050, 8); oval(0.068, 3); oval(0.300, 6)
im = im.resize((W, H), Image.LANCZOS)
f = ImageFont.truetype(str(F / 'Limelight-Regular.ttf'), 122)
def glyph(ch, x, y, a):
    t = Image.new('L', (240, 240), 0)
    ImageDraw.Draw(t).text((120, 120), ch, font=f, fill=255, anchor='mm')
    im.paste(255, (int(x - 120), int(y - 120)), t.rotate(a, resample=Image.BICUBIC))
# The name runs round both ends of the table, read from inside.
for side in (-1, 1):
    for i, ch in enumerate('NO HOUSE'):
        a = np.radians((i - 3.5) * 12.5)
        rad = (R - 0.184) * M
        ang = side * np.pi / 2 + a
        glyph(ch, W / 2 + side * L * M + rad * np.sin(ang), H / 2 - rad * np.cos(ang), -np.degrees(ang))
for y in (-1, 1):
    for i in (-1, 0, 1):
        glyph('·', W / 2 + i * 75, H / 2 + y * (R - 0.184) * M, 0)
rng = np.random.default_rng(3)
wear = Image.fromarray((rng.random((64, 64)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
a = np.asarray(im, np.float32) / 255 * (0.45 + 0.55 * np.clip(np.asarray(wear, np.float32) / 255 * 2 - .3, 0, 1))
Image.fromarray((a * 255).astype(np.uint8)).save(out / 'felt.png')
for n in ('croc', 'crow', 'hare', 'bear', 'toad', 'cat'):
    p = Image.open(src / f'{n}.png').convert('RGBA')
    p.crop((130, 30, 870, 770)).resize((384, 384), Image.LANCZOS).save(out / f'{n}.png')
# Soft smoke puff
y, x = np.mgrid[-1:1:128j, -1:1:128j]
r = np.hypot(x, y)
puff = np.clip(1 - r, 0, 1) ** 1.6
nz = np.asarray(Image.fromarray((rng.random((9, 9)) * 255).astype(np.uint8)).resize((128, 128), Image.BICUBIC), np.float32) / 255
o = np.full((128, 128, 4), 255, np.uint8); o[..., 3] = (puff * (.35 + .65 * nz) * 255).astype(np.uint8)
Image.fromarray(o).save(out / 'puff.png')
