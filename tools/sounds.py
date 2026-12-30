"""Synthesises every sound in the game. python sounds.py OUT_DIR"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(11)


def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output='sos'), x)


def T(s):
    return np.arange(int(s * SR)) / SR


def noise(s):
    return rng.standard_normal(int(s * SR))


def put(buf, x, at, g=1.0):
    i = max(0, int(at * SR))
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i:i + n] += x[:n] * g


ROOM = np.exp(-T(.55) * 9) * filt(noise(.55), 'lowpass', 3800) * .035
ROOM[0] = 1


def save(name, x, peak=.8, room=True, loop=False, q=5):
    if room:
        x = fftconvolve(x, ROOM)
    if not loop:
        n = min(len(x), int(.02 * SR))
        x[-n:] *= np.linspace(1, 0, n)
    x = x / np.abs(x).max() * peak
    p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-c:a', 'libvorbis', '-q:a', str(q), str(out / f'{name}.ogg')], stdin=subprocess.PIPE)
    p.communicate(x.astype(np.float32).tobytes())


def clay(f=1.0, g=1.0):
    """One clay chip touching another."""
    t = T(.09)
    x = sum(a * np.sin(2 * np.pi * h * f * t + rng.random() * 6) * np.exp(-t * d) for h, a, d in
            [(3150, .6, 95), (4720, .5, 120), (6900, .35, 160), (1480, .35, 80)])
    return g * (x + filt(noise(.09), 'highpass', 2500) * np.exp(-t * 420) * .8)


def chips(n, spread, dur):
    b = np.zeros(int(dur * SR))
    at = np.sort(rng.random(n) ** 1.2) * spread
    for a in at:
        put(b, clay(rng.uniform(.88, 1.14), rng.uniform(.4, 1)), a)
    put(b, filt(noise(.05), 'lowpass', 400) * np.exp(-T(.05) * 90), at[0], .9)
    return b


for i in range(4):
    save(f'chip{i}', chips(3 + i, .05 + .03 * i, .35), .55)
save('chips_push', chips(16, .38, .8), .7)
x = chips(60, 1.0, 1.7)
put(x, filt(noise(1.0), 'bandpass', [500, 2500]) * np.sin(np.pi * T(1.0)), 0, .15)
save('chips_allin', x, .85)
save('chips_win', chips(40, .8, 1.4), .75)

for i in range(3):   # card slides over felt, then lands
    t = T(.20)
    x = filt(noise(.20), 'bandpass', [1400 + 300 * i, 7000]) * np.exp(-((t - .06) / .045) ** 2)
    put(x, filt(noise(.03), 'bandpass', [700, 5000]) * np.exp(-T(.03) * 160), .12, 1.5)
    save(f'card{i}', x, .5)
t = T(.16)
x = filt(noise(.16), 'bandpass', [900, 9000]) * np.exp(-t * 60) * .7
put(x, filt(noise(.05), 'lowpass', 1800) * np.exp(-T(.05) * 120), .05, 2.2)
save('flip', x, .7)
x = np.zeros(int(1.3 * SR))
for k in range(26):
    put(x, filt(noise(.022), 'bandpass', [1800, 8000]) * np.exp(-T(.022) * 170), .05 + k * .022 + rng.random() * .004, .5 + .5 * np.sin(k / 26 * np.pi))
put(x, filt(noise(.35), 'bandpass', [700, 4500]) * np.sin(np.pi * T(.35) / .35) ** 2, .72, .35)
save('shuffle', x, .55)

def knock(f):
    t = T(.14)
    return np.sin(2 * np.pi * f * t * (1 - t)) * np.exp(-t * 48) + .5 * np.sin(2 * np.pi * f * 2.7 * t) * np.exp(-t * 90) + filt(noise(.14), 'lowpass', 1200) * np.exp(-t * 150)
x = np.zeros(int(.5 * SR))
put(x, knock(150), 0), put(x, knock(160), .16, .85)
save('check', x, .7)
save('fold', filt(noise(.32), 'bandpass', [900, 6000]) * np.sin(np.pi * T(.32) / .32) ** 1.5 * np.exp(-T(.32) * 5), .4)

t = T(1.6)                                             # a glass touched by a spoon
save('turn', sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in [(1046.5, .7, 4), (2093, .3, 6), (2830, .22, 7), (5210, .1, 12)]), .28)
save('hover', filt(noise(.03), 'bandpass', [2500, 7000]) * np.exp(-T(.03) * 200), .12, False)
save('click', knock(320)[:3000] + clay(.8, .4)[:3000], .35, False)

def heart():
    t = T(.35)
    return np.sin(2 * np.pi * (58 - 25 * t) * t) * np.exp(-t * 14)
x = np.zeros(int(1.0 * SR)); put(x, heart(), 0), put(x, heart(), .24, .7)
save('heart', x, .8, False)

t = T(2.6)                                             # trapdoor
x = np.zeros(int(3.0 * SR))
put(x, clay(.35, 1.4), 0), put(x, knock(90), .02, 2)
put(x, np.sign(np.sin(2 * np.pi * np.cumsum(70 + 60 * T(.5)) / SR)) * filt(noise(.5), 'lowpass', 900) * .5, .10)
put(x, np.sin(2 * np.pi * np.cumsum(520 * np.exp(-T(1.1) * 1.4)) / SR) * np.exp(-T(1.1) * 1.8) * .22, .35)
put(x, filt(noise(1.0), 'lowpass', 700) * np.sin(np.pi * T(1.0)) * .4, .4)
put(x, heart(), 1.55, 2.4), put(x, filt(noise(.6), 'lowpass', 320) * np.exp(-T(.6) * 9), 1.55, 3)
put(x, knock(75), 2.1, 1.5), put(x, knock(80), 2.22, 1.0)
save('trapdoor', x, .95)

# --- music: a trio in the next room ------------------------------------------
BPM, BARS = 76, 16
beat = 60 / BPM
total = BARS * 4 * beat
N = int(total * SR)
mix = np.zeros(N + SR * 4)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)


def pluck(m, dur, g):
    f = hz(m)
    n = int(dur * SR)
    p = int(SR / f)
    b = filt(rng.standard_normal(p * 3), 'lowpass', 1400)[p:2 * p]
    y = np.zeros(n)
    y[:p] = b / np.abs(b).max()
    for s in range(p, n, p):                          # string loses its highs every period
        prev = y[s - p:s]
        cur = .5 * prev + .5 * np.roll(prev, 1)
        y[s:s + p] = cur[:min(p, n - s)] * .993
    t = T(dur)[:n]
    y = y * np.minimum(1, (dur - t) * 14) + .5 * np.sin(2 * np.pi * f * t) * np.exp(-t * 3.2)
    return filt(y, 'lowpass', 900) * g


def rhodes(m, dur, g):
    f, t = hz(m), T(dur + .5)
    env = np.exp(-t * 1.6) * np.minimum(1, np.maximum(0, (dur + .4 - t)) * 6)
    x = np.sin(2 * np.pi * f * t + 1.3 * np.exp(-t * 5) * np.sin(2 * np.pi * f * t) + .25 * np.exp(-t * 18) * np.sin(2 * np.pi * f * 14 * t))
    return x * env * g * (1 + .16 * np.sin(2 * np.pi * 4.6 * t))


prog = [(48, [63, 67, 70, 74]), (48, [63, 67, 70, 74]), (53, [63, 68, 72, 75]), (53, [63, 68, 72, 75]),
        (48, [63, 67, 70, 74]), (45, [60, 63, 67, 72]), (44, [60, 63, 67, 72]), (43, [59, 63, 65, 68]),
        (51, [62, 65, 67, 70]), (48, [63, 67, 70, 74]), (53, [60, 63, 68, 70]), (46, [62, 65, 68, 72]),
        (44, [60, 63, 67, 70]), (50, [60, 65, 68, 72]), (43, [59, 63, 65, 68]), (48, [63, 67, 70, 74])]
sw = 2 / 3
for b, (root, ch) in enumerate(prog):
    t0 = b * 4 * beat
    nxt = prog[(b + 1) % BARS][0]
    line = [root, root + (7 if b % 2 else 3), root + (10 if b % 3 else 7), nxt + (1 if b % 2 else -1)]
    for i, m in enumerate(line):
        m = m - 12 if m > 50 else m
        put(mix, pluck(m, beat * .96, .95 if i % 2 == 0 else .8), t0 + i * beat + rng.normal(0, .006))
        if b % 4 == 3 and i == 3:
            put(mix, pluck(m, beat * .3, .45), t0 + (i + sw) * beat)
    hits = [(0 + sw, 1.6), (2 + sw, .9)] if b % 2 else [(0, 2.4), (3 + sw, .4)]
    for at, d in hits:
        for m in ch:
            put(mix, rhodes(m, d * beat, .105), t0 + at * beat + rng.random() * .012)
    for i in range(4):                                 # brushes
        sweep = filt(noise(beat), 'bandpass', [2200, 9000]) * (.25 + np.sin(np.pi * T(beat)[:int(beat * SR)] / beat) ** 2) * .035
        put(mix, sweep, t0 + i * beat)
        if i % 2:
            put(mix, filt(noise(.12), 'bandpass', [1500, 8000]) * np.exp(-T(.12) * 38), t0 + i * beat, .13)
            put(mix, filt(noise(.05), 'highpass', 6000) * np.exp(-T(.05) * 90), t0 + i * beat, .10)
        for off in ([0, sw] if i % 2 else [0]):
            t = T(.5)
            ride = sum(np.sin(2 * np.pi * f * t + f) for f in (3170, 4433, 5871, 7219)) * np.exp(-t * 9) * .012
            put(mix, ride, t0 + (i + off) * beat)
mel = [(1.67, 79, 1), (3, 77, .6), (3.67, 75, 2.6), (8.67, 72, .6), (9.67, 75, .6), (10.67, 77, 2), (17.67, 79, .6), (18.67, 82, .6), (19.67, 84, 2.4), (25, 82, .6),
       (25.67, 79, .6), (27, 77, 2), (33.67, 79, .6), (35, 77, .6), (35.67, 74, 2), (41.67, 75, .6), (43, 72, .6), (43.67, 70, 2), (50, 72, .6), (51.67, 75, 1), (53, 74, 2), (57.67, 71, .6), (59, 74, .6), (60, 72, 3)]
for at, m, d in mel:
    t = T(d * beat + .8)
    v = (np.sin(2 * np.pi * hz(m) * t) + .35 * np.sin(2 * np.pi * hz(m) * 4 * t) * np.exp(-t * 7)) * np.exp(-t * 1.7) * (1 + .28 * np.sin(2 * np.pi * 5.2 * t))
    put(mix, v, at * beat + rng.normal(0, .012), .13)
wet = fftconvolve(mix, np.exp(-T(1.4) * 4.2) * filt(noise(1.4), 'lowpass', 2600) * .012)[:len(mix)]
mix = filt(mix * .9 + wet, 'lowpass', 5200)
mix[:len(mix) - N] += mix[N:]
save('music', mix[:N], .6, False, True, 4)

# --- the room: rain on a basement window, a hum, a few crackles ---------------
n = 14
x = filt(noise(n), 'bandpass', [500, 5000]) * .10 + filt(noise(n), 'lowpass', 180) * .5
for _ in range(420):
    put(x, filt(noise(.012), 'highpass', 2000) * np.exp(-T(.012) * 400), rng.random() * (n - .1), rng.uniform(.05, .5) ** 2)
x += .05 * np.sin(2 * np.pi * 60 * T(n)) + .02 * np.sin(2 * np.pi * 180 * T(n))
f = int(1.0 * SR)
x[:f] = x[:f] * np.linspace(0, 1, f) ** .5 + x[-f:] * np.linspace(1, 0, f) ** .5
save('room', x[:-f], .35, False, True, 3)

# --- a cigarette that thinks it is a fuse: ten seconds, getting worse --------
n = 10.0
t = T(n)
k = t / n
x = filt(noise(n), 'bandpass', [2600, 9500]) * (.10 + .30 * k ** 1.6) * (1 + .5 * filt(noise(n), 'lowpass', 14) / .03 * .12)
at = 0.0
while at < n - .05:                                    # spits, closer and closer together
    put(x, filt(noise(.03), 'highpass', 1800) * np.exp(-T(.03) * 230), at, rng.uniform(.2, .9) * (.35 + .65 * at / n))
    at += rng.exponential(.16 - .13 * at / n) + .004
x += np.sin(2 * np.pi * (70 + 50 * k) * t) * .05 * k
save('fuse', x, .75, False)
t = T(.9)
save('sizzle', filt(noise(.9), 'bandpass', [900, 7000]) * np.exp(-t * 5) + np.sin(2 * np.pi * 62 * t) * np.exp(-t * 16) * 2.2, .7)

# --- table manners ------------------------------------------------------------
t = T(1.1)
save('clink', sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in [(2210, .6, 7), (3473, .5, 9), (5120, .35, 13), (7340, .2, 20)]) + np.r_[np.zeros(1200), clay(1.3)[:len(t) - 1200], np.zeros(max(0, len(t) - 1200 - len(clay())))][:len(t)] * .3, .5)
t = T(.10)
save('tap', np.sin(2 * np.pi * 240 * t) * np.exp(-t * 60) + filt(noise(.10), 'bandpass', [600, 3500]) * np.exp(-t * 130) * .5, .45)
t = T(.7)
x = np.sin(2 * np.pi * (58 + 60 * np.exp(-t * 30)) * t) * np.exp(-t * 9) + filt(noise(.7), 'lowpass', 900) * np.exp(-t * 26) * 1.5
for _ in range(14):
    put(x, clay(rng.uniform(.8, 1.2)), rng.uniform(.05, .35), rng.uniform(.05, .22))
save('slam', x, .95)
t = T(.22)
save('kiss', filt(noise(.22), 'bandpass', [1400, 5200]) * np.exp(-((t - .13) / .012) ** 2) + .5 * np.sin(2 * np.pi * (900 + 5200 * t) * t) * np.exp(-((t - .10) / .035) ** 2), .5)

# --- the dealer ---------------------------------------------------------------
x = np.zeros(int(1.5 * SR))                            # a riffle: two halves run into each other, faster and faster, then the bridge
at = .04
for k in range(52):
    g = .35 + .65 * np.sin((k + 2) / 54 * np.pi)
    put(x, filt(noise(.016), 'bandpass', [2200 + 25 * k, 9500]) * np.exp(-T(.016) * 230), at, g)
    put(x, filt(noise(.02), 'lowpass', 900) * np.exp(-T(.02) * 200), at, g * .5)
    at += .0205 - .0085 * np.sin(k / 52 * np.pi) + rng.random() * .003
put(x, filt(noise(.26), 'bandpass', [1500, 7000]) * np.sin(np.pi * T(.26) / .26) ** 2 * (1 + .6 * np.sign(np.sin(2 * np.pi * 95 * T(.26)))), at + .05, .5)
put(x, knock(240), at + .30, .5)
save('riffle', x, .6)
x = np.zeros(int(1.1 * SR))                            # the rake: a wooden edge over cloth, chips in front of it
t = T(.8)
put(x, filt(noise(.8), 'bandpass', [260, 1900]) * np.sin(np.pi * t / .8) ** .8, 0, .55)
for a in np.sort(rng.random(34)) * .72: put(x, clay(rng.uniform(.84, 1.05), rng.uniform(.15, .55)), a)
put(x, knock(130), .74, .25)
save('rake', x, .7)
t = T(.42)                                             # three cards pushed apart
x = filt(noise(.42), 'bandpass', [1600, 8000]) * np.sin(np.pi * t / .42) ** 1.4
for a in (.10, .20): put(x, filt(noise(.02), 'bandpass', [2000, 8000]) * np.exp(-T(.02) * 180), a, 1.8)
save('spread', x, .42)
x = np.zeros(int(.6 * SR))                             # a chip falls into a brass box
put(x, clay(.8, 1), 0), put(x, clay(1.1, .6), .06), put(x, clay(.95, .35), .10)
t = T(.5)
put(x, sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in [(860, .5, 14), (2310, .35, 18), (3920, .2, 24)]), .004, .8)
save('tipbox', x, .6)
