"""Composes the music and the background hum of the lake, the ship and the submarine. python music.py OUT_DIR"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(5)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
T = lambda s: np.arange(int(s * SR)) / SR
noise = lambda s: rng.standard_normal(int(s * SR))


def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output='sos'), x)


class Mix:
    """A stereo loop: whatever rings on after the end is heard at the start."""

    def __init__(self, long):
        self.n = int(long * SR)
        self.b = np.zeros((2, self.n + SR * 12))

    def put(self, x, at, g=1.0, pan=0.0, wide=0.0):
        i = int(at * SR) % self.n
        n = min(len(x), self.b.shape[1] - i)
        a = (pan + 1) * np.pi / 4
        d = int(wide * SR)
        for c, k in ((0, np.cos(a)), (1, np.sin(a))):
            j = i + (d if (c == 0) == (pan > 0) else 0)
            m = min(n, self.b.shape[1] - j)
            self.b[c, j:j + m] += x[:m] * g * k

    def done(self, wet=.25, tail=3.0, dark=3500, top=9000):
        ir = np.stack([filt(noise(tail), 'lowpass', dark) * np.exp(-T(tail) * 6.9 / tail) for _ in range(2)])
        ir /= np.sqrt((ir ** 2).sum(1, keepdims=True))
        b = self.b
        for c in (0, 1):
            w = fftconvolve(b[c], ir[c])[:b.shape[1]]
            b[c] = filt(b[c] + w * wet, 'lowpass', top)
        while b.shape[1] > self.n:
            k = min(self.n, b.shape[1] - self.n)
            b[:, :k] += b[:, self.n:self.n + k]
            b = np.concatenate([b[:, :self.n], b[:, self.n + k:]], 1)
        return b


def save(name, b, peak, q):
    b = b / np.abs(b).max()
    b = np.tanh(b * 1.3) / np.tanh(1.3) * peak
    p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'libvorbis', '-q:a', str(q), str(out / f'{name}.ogg')], stdin=subprocess.PIPE)
    p.communicate(b.T.astype(np.float32).tobytes())
    print(name, round(b.shape[1] / SR, 1), 's')


def string(m, dur, bright=2600, damp=.996):
    """A plucked string."""
    f = hz(m)
    n, p = int(dur * SR), SR / f - .5
    L = int(p)
    y = np.zeros(n + L + 2)
    y[:L] = filt(rng.standard_normal(L * 3), 'lowpass', bright)[L:2 * L]
    y[:L] -= y[:L].mean()
    fr = p - L
    for s in range(L + 1, n, L - 1):
        e = min(s + L - 1, n)
        k = np.arange(s, e)
        y[k] = damp * ((1 - fr) * (.5 * y[k - L] + .5 * y[k - L - 1]) + fr * (.5 * y[k - L - 1] + .5 * y[np.maximum(k - L - 2, 0)]))
    y = y[:n] / (np.abs(y[:n]).max() + 1e-9)
    # The body of the guitar
    body = filt(y, 'bandpass', [90, 260]) * .9 + filt(y, 'bandpass', [350, 900]) * .5
    return (y * .7 + body) * np.minimum(1, (dur - T(dur)[:n]) * 8) * np.minimum(1, T(dur)[:n] * 900)


def pad(notes, dur, cut=900, voices=5, breath=.18, attack=2.0):
    """Slow bowed or blown chords: many slightly different saws behind a filter."""
    t = T(dur)
    x = np.zeros(len(t))
    for m in notes:
        for v in range(voices):
            f = hz(m) * (1 + rng.normal(0, .0022))
            ph = f * t + rng.random() + .0016 * f * np.sin(2 * np.pi * rng.uniform(.1, .5) * t + rng.random() * 6) / 2
            x += 2 * (ph % 1) - 1
    x = filt(x, 'lowpass', cut, 4) / (len(notes) * voices) ** .5
    env = np.minimum(1, t / attack) ** 1.5 * np.minimum(1, np.maximum(0, dur - t) / attack) ** 1.5
    return x * env * (1 + breath * np.sin(2 * np.pi * .21 * t + rng.random() * 6))


def bell(m, dur, bright=1.0, trem=5.0, depth=.25, decay=1.1):
    """A vibraphone bar."""
    f, t = hz(m), T(dur)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * decay) + bright * (.28 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t * 5) + .10 * np.sin(2 * np.pi * f * 9.7 * t) * np.exp(-t * 14))
    return x * (1 + depth * np.sin(2 * np.pi * trem * t)) * np.minimum(1, t * 600) * np.minimum(1, (dur - t) * 5)


def flute(m, dur, g=1.0):
    t = T(dur + .25)
    vib = 1 + .004 * np.sin(2 * np.pi * 4.8 * t) * np.minimum(1, t / .7)
    ph = 2 * np.pi * np.cumsum(hz(m) * vib) / SR
    env = np.minimum(1, t / .12) * np.minimum(1, np.maximum(0, dur + .25 - t) / .28)
    air = filt(noise(dur + .25), 'bandpass', [hz(m) * .9, hz(m) * 2.6])[:len(t)] * .10
    return ((np.sin(ph) + .22 * np.sin(2 * ph) + .06 * np.sin(3 * ph)) + air) * env * g * (.85 + .15 * np.sin(2 * np.pi * 4.8 * t))


def loop_noise(n, f):
    """Shapes noise with F and joins its ends."""
    e = 2.0
    x = f(noise(n + e))
    k = int(e * SR)
    a = np.linspace(0, 1, k)
    x[:k] = x[:k] * np.sqrt(a) + x[-k:] * np.sqrt(1 - a)
    return x[:int(n * SR)]


def slow(n, lo, hi, parts=5):
    """A wandering value that returns to where it began."""
    t = T(n) / n
    x = sum(np.sin(2 * np.pi * k * t + rng.random() * 6.28) / k ** .5 for k in range(1, parts + 1))
    x = (x - x.min()) / (x.max() - x.min())
    return lo + (hi - lo) * x


# ---------------------------------------------------------------- the lake: guitar, strings, a wooden flute

beat = 60 / 74
bars = 24
m = Mix(bars * 4 * beat)
G, D, Em, C, Am, Bm = [43, 50, 55, 59, 62, 67], [50, 57, 62, 66, 69], [40, 47, 52, 55, 59, 64], [48, 52, 55, 60, 64], [45, 52, 57, 60, 64], [47, 54, 59, 62, 66]
Dsus, Cadd = [50, 57, 62, 67, 69], [48, 52, 55, 62, 67]
song = [G, D, Em, Cadd, G, D, Cadd, Cadd, Em, Bm, C, G, Am, Em, Dsus, D, G, D, Em, Cadd, Am, D, G, G]
for b, ch in enumerate(song):
    t0 = b * 4 * beat
    order = [0, 2, 3, 4, 1, 3, 4 if b % 2 else 2, 3]
    for i, k in enumerate(order):
        if b % 8 == 7 and i > 5: continue
        note = ch[min(k, len(ch) - 1)]
        m.put(string(note, 3.2 if k > 1 else 4.0), t0 + i * beat / 2 + rng.normal(0, .008), (.42 if i == 0 else .30 if i == 4 else .22) * rng.uniform(.85, 1.1), -.25 + .08 * k, .004)
    top = [x for x in ch if x >= 55][:3]
    m.put(pad(top, 4 * beat + 2.2, 1100, attack=1.6), t0 - .4, .16 if b >= 4 else .09, .3, .013)
    m.put(pad([ch[0]], 4 * beat + 1.5, 420, 4, attack=1.2), t0 - .2, .15, -.1, .009)
tune = [(16, 71, 1.5), (17.5, 74, .5), (18, 79, 2), (20, 78, 1), (21, 74, 2.5), (24, 76, 1.5), (25.5, 74, .5), (26, 71, 2), (28, 74, 3.5),
        (32, 79, 1.5), (33.5, 78, .5), (34, 76, 2), (36, 78, 1), (37, 74, 2.5), (40, 76, 1), (41, 79, 1), (42, 83, 2), (44, 81, 1), (45, 79, 2.5), (48, 76, 1), (49, 79, 1), (50, 81, 2), (52, 79, 1), (53, 76, 2.5), (56, 74, 1.5), (57.5, 76, .5), (58, 79, 2), (60, 78, 3.5),
        (72, 71, 1.5), (73.5, 74, .5), (74, 76, 3), (80, 76, 1.5), (81.5, 79, .5), (82, 81, 1.5), (84, 78, 1.5), (86, 74, 1.5), (88, 79, 4.5)]
for at, n, d in tune: m.put(flute(n, d * beat * .96), at * beat + rng.normal(0, .012), .10, .22, .006)
save('music_lake', m.done(.30, 2.8, 3800, 9500), .62, 5)

n = 24
wind = loop_noise(n, lambda x: filt(x, 'bandpass', [160, 700]))
high = loop_noise(n, lambda x: filt(x, 'bandpass', [900, 2600]))
b = np.stack([wind * slow(n, .25, 1) * .9 + high * slow(n, 0, .5) ** 2 * .6 for _ in (0, 1)])
lap = Mix(n)
lap.b[:, :lap.n] = b * .5
for _ in range(16):                                        # small waves on stones
    d = rng.uniform(.5, 1.3)
    lap.put(filt(noise(d), 'bandpass', [300, 1500]) * np.sin(np.pi * T(d) / d) ** 2, rng.random() * n, rng.uniform(.12, .35), rng.uniform(-.8, .8), .008)
for _ in range(260):                                       # the fire in the pit
    lap.put(filt(noise(.014), 'highpass', 1500) * np.exp(-T(.014) * 330), rng.random() * n, rng.uniform(.05, .7) ** 2, rng.uniform(-.3, .5))
for at, base in ((4.2, 2900), (4.7, 3150), (15.1, 2500), (15.45, 2750), (15.8, 2500)):    # a bird, far off
    t = T(.22)
    lap.put(np.sin(2 * np.pi * (base * t + 260 * np.sin(2 * np.pi * 7 * t) / 40)) * np.sin(np.pi * t / .22) ** 2, at, .05, .6)
save('room_lake', lap.done(.15, 1.5, 3000, 9000), .42, 4)

# ---------------------------------------------------------------- the ship: slow glass and a very long fall

beat = 60 / 60
bars = 20
m = Mix(bars * 4 * beat)
song = [[33, 57, 64, 71, 72], [33, 57, 64, 71, 76], [29, 57, 60, 64, 71], [29, 53, 60, 67, 71], [26, 57, 60, 65, 72], [26, 53, 60, 64, 69], [31, 55, 62, 66, 71], [28, 56, 59, 62, 69],
        [33, 57, 64, 71, 72], [36, 55, 64, 71, 74], [29, 57, 60, 64, 67], [35, 54, 59, 62, 69], [28, 55, 59, 66, 71], [33, 57, 60, 64, 71], [26, 57, 62, 65, 72], [26, 57, 60, 65, 69],
        [29, 57, 60, 64, 72], [31, 55, 59, 62, 71], [33, 57, 64, 69, 71], [33, 57, 64, 71, 76]]
for b, ch in enumerate(song):
    t0 = b * 4 * beat
    m.put(pad(ch[1:], 7.2, 700 + 500 * np.sin(b / bars * np.pi), 6, attack=2.6), t0 - 1.2, .30, -.35, .017)
    m.put(pad([x + 12 for x in ch[2:4]], 7.2, 1500, 5, attack=3), t0 - 1.0, .10, .45, .021)
    t = T(6.5)
    m.put(np.tanh(1.4 * np.sin(2 * np.pi * hz(ch[0]) * t) + .3 * np.sin(4 * np.pi * hz(ch[0]) * t)) * np.minimum(1, t / .5) * np.minimum(1, (6.5 - t) / 2), t0, .26)
    if 3 < b < 18:                                         # a sequence that comes nearer and goes away
        near = np.sin((b - 3) / 15 * np.pi)
        for i in range(16):
            k = [1, 3, 2, 4, 3, 2, 4, 1][i % 8]
            note = ch[k] + (12 if i % 3 == 0 else 0)
            t = T(1.0)
            tone = filt(np.sign(np.sin(2 * np.pi * hz(note) * t)) * .5 + np.sin(2 * np.pi * hz(note) * t), 'lowpass', 700 + 2200 * near) * np.exp(-t * 5.5) * np.minimum(1, t * 300)
            for e in range(4): m.put(tone, t0 + i * beat / 4 + e * beat * .75, .085 * near * .5 ** e, (-1) ** e * .6)
    if b % 2 == 0: m.put(bell(ch[-1] + 12, 6, .7, 3.1, .15, .7), t0 + 2 * beat, .10, .5 if b % 4 else -.5)
save('music_ship', m.done(.55, 5.5, 4200, 11000), .60, 5)

n = 24
hum = Mix(n)
t = T(n)
for f, g in ((48, .5), (96, .22), (96.0833333, .2), (143.9583333, .10), (240, .05)):
    hum.b[0, :hum.n] += g * np.sin(2 * np.pi * f * t)
    hum.b[1, :hum.n] += g * np.sin(2 * np.pi * f * t + .7)
air = loop_noise(n, lambda x: filt(x, 'bandpass', [250, 1800]))
for c in (0, 1): hum.b[c, :hum.n] += air * slow(n, .5, 1) * .22
for at, notes in ((3, (84, 91)), (11.5, (79,)), (17, (91, 88, 91)), (21, (84,))):      # a panel wants something
    for k, x in enumerate(notes):
        t = T(.09)
        hum.put(np.sin(2 * np.pi * hz(x) * t) * np.sin(np.pi * t / .09), at + k * .12, .05, .7)
for at in (7.5, 19.2):                                     # the hull gives a little
    t = T(2.5)
    hum.put(np.sin(2 * np.pi * (62 + 5 * np.sin(t * 2.2)) * t) * np.exp(-((t - .9) / .5) ** 2), at, .25, -.5, .012)
save('room_ship', hum.done(.2, 2, 2500, 8000), .38, 4)

# ---------------------------------------------------------------- the submarine: a vibraphone at the bottom of the sea

beat = 60 / 63
bars = 20
m = Mix(bars * 4 * beat)
song = [[38, 60, 65, 69, 76], [38, 60, 65, 69, 74], [43, 59, 65, 69, 76], [43, 58, 64, 69, 74], [36, 58, 64, 67, 74], [41, 57, 60, 64, 72], [34, 57, 62, 65, 72], [33, 55, 61, 65, 70],
        [38, 60, 65, 69, 76], [35, 57, 62, 65, 69], [40, 56, 62, 66, 71], [33, 55, 61, 66, 71], [38, 57, 60, 65, 69], [39, 58, 62, 67, 72], [34, 57, 62, 65, 69], [33, 55, 61, 65, 70],
        [43, 58, 62, 65, 69], [36, 58, 64, 69, 74], [41, 57, 60, 67, 69], [33, 55, 61, 64, 70]]
for b, ch in enumerate(song):
    t0 = b * 4 * beat
    # Bass, slightly late
    for at, k, g in ((0, 0, .50), (2.5, 0, .30), (3.33, 7 if b % 2 else -2, .22)): m.put(filt(string(ch[0] + k, 2.6, 900, .994), 'lowpass', 700), t0 + at * beat + .02, g, 0)
    for i, (at, k) in enumerate(((0, 1), (.33, 2), (.67, 3), (1, 4), (2.67, 3), (3, 2)) if b % 2 == 0 else ((.67, 2), (1, 3), (2, 4), (3.33, 1))):
        m.put(bell(ch[k], 5, .8, 4.2, .32, .9), t0 + at * beat + rng.normal(0, .01), .17 * rng.uniform(.8, 1.05), -.5 + .28 * k, .007)
    m.put(pad(ch[1:4], 4 * beat + 3, 520, 5, attack=2), t0 - .9, .20, .2, .019)
    for i in range(4):                                     # brushes, heard through water
        sw = filt(noise(beat), 'bandpass', [900, 3200]) * np.sin(np.pi * T(beat) / beat) ** 2
        m.put(sw, t0 + i * beat, .022 if i % 2 else .012, .4)
    if b % 5 == 0:                                         # the sonar keeps time
        t = T(3.5)
        m.put(np.sin(2 * np.pi * 1174.7 * t) * np.exp(-t * 2.6) * np.minimum(1, t * 90), t0 + 2 * beat, .055, -.7, .02)
high = [(9.67, 81, 1.2), (11, 79, .6), (11.67, 76, 2.5), (25.67, 77, .7), (26.67, 79, .7), (27.67, 81, 3), (41.67, 78, .8), (43, 76, .8), (44, 73, 2.5), (57.67, 77, .8), (59, 76, .7), (60, 73, 3), (65.67, 81, .8), (67, 82, .8), (68, 79, 3), (74, 76, 1), (75.33, 74, 3)]
for at, n_, d in high: m.put(bell(n_, d * beat + 3, .5, 4.2, .35, .6), at * beat, .13, .15, .005)
save('music_sub', m.done(.45, 4.0, 2300, 6500), .62, 5)

n = 26
sea = Mix(n)
low = loop_noise(n, lambda x: filt(x, 'lowpass', 140, 3))
for c in (0, 1): sea.b[c, :sea.n] += low * slow(n, .5, 1) * 2.4 + loop_noise(n, lambda x: filt(x, 'bandpass', [200, 600])) * .06
sea.b[:, :sea.n] += .10 * np.sin(2 * np.pi * 54 * T(n))
for _ in range(9):                                         # strings of bubbles
    at, pan = rng.random() * n, rng.uniform(-.9, .9)
    for k in range(int(rng.integers(4, 14))):
        f = rng.uniform(350, 1100)
        d = 24 / f
        t = T(d)
        sea.put(np.sin(2 * np.pi * f * t * (1 + 5 * t)) * np.exp(-t / d * 5), at + k * rng.uniform(.04, .11), rng.uniform(.04, .13), pan)
for at, f in ((5.5, 92), (18.3, 71)):                      # iron under pressure
    t = T(2.2)
    x = np.sin(2 * np.pi * np.cumsum(f * (1 + .25 * np.sin(2.1 * t) + .02 * rng.standard_normal(len(t)).cumsum() / 60)) / SR)
    sea.put(filt(np.tanh(3 * x), 'bandpass', [150, 1100]) * np.exp(-((t - .8) / .42) ** 2), at, .09, .5, .015)
t = T(5)                                                   # and something very big, a long way off
sea.put(np.sin(2 * np.pi * np.cumsum(170 + 70 * np.sin(np.pi * t / 5) ** 2 + 8 * np.sin(2 * np.pi * 4 * t) * (t > 2.5)) / SR) * np.sin(np.pi * t / 5) ** 2, 11, .06, -.6, .02)
save('room_sub', sea.done(.6, 5, 900, 5000), .45, 4)
