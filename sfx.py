#!/usr/bin/env python3
"""Procedural horror sound design for the 'Derb Al Modlim' kit.
Every sound is synthesized from noise and oscillators: no samples, no copyright."""
import os
import sys
import subprocess
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100


def N(d): return int(round(d * SR))
def tt(d): return np.arange(N(d)) / SR
def R(seed): return np.random.default_rng(int(seed))
def white(d, seed): return R(seed).standard_normal(N(d))


def colored(d, seed, beta):
    n = max(N(d), 4)
    X = np.fft.rfft(R(seed).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1]
    x = np.fft.irfft(X / f ** (beta / 2), n)
    return x / (np.std(x) + 1e-12)


def pink(d, seed): return colored(d, seed, 1.0)
def brown(d, seed): return colored(d, seed, 2.0)


def _sos(kind, f, o): return signal.butter(o, f, btype=kind, fs=SR, output='sos')
def lp(x, fc, o=2): return signal.sosfilt(_sos('low', fc, o), x, axis=0)
def hp(x, fc, o=2): return signal.sosfilt(_sos('high', fc, o), x, axis=0)
def bp(x, lo, hi, o=2): return signal.sosfilt(_sos('band', [lo, hi], o), x, axis=0)


def reson(x, f0, q):
    b, a = signal.iirpeak(f0, q, fs=SR)
    return signal.lfilter(b, a, x, axis=0)


def expdec(d, tau, att=0.003):
    e = np.exp(-tt(d) / tau)
    na = max(1, N(att))
    e[:na] *= np.linspace(0, 1, na)
    return e


def srand(d, seed, fc):
    """Smooth random curve in [0, 1] with features about 1/fc seconds long."""
    T = 1.0 / fc
    v = R(seed).random(int(np.ceil(d / T)) + 3)
    u = tt(d) / T
    i = np.floor(u).astype(int)
    w = (1 - np.cos(np.pi * (u - i))) / 2
    return v[i] * (1 - w) + v[i + 1] * w


def st(x, pan=0.0):
    if x.ndim == 2:
        return x
    a = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * np.sqrt(2)


def place(buf, x, at, gain=1.0, pan=0.0):
    x = st(x, pan)
    i = N(at)
    j = min(len(buf), i + len(x))
    if j > i:
        buf[i:j] += x[:j - i] * gain


def reverb(x, wet=0.3, rt=2.5, damp=4500, seed=11, pre=0.015):
    x = st(x)
    n, p = N(rt), N(pre)
    t = np.arange(n) / SR
    y = np.zeros((len(x) + n + p, 2))
    y[:len(x)] += x
    for c in range(2):
        ir = lp(R(seed + c).standard_normal(n) * 10 ** (-3 * t / rt), damp)
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
        conv = signal.fftconvolve(x[:, c], ir)
        y[p:p + len(conv), c] += wet * conv
    return y


def tvf(x, fc_fn, bw=0.5, nper=2048):
    """Time-varying band-pass: gaussian (in octaves) around fc_fn(time)."""
    f, ts, Z = signal.stft(x, SR, nperseg=nper, noverlap=nper * 3 // 4)
    fc = np.maximum(np.asarray(fc_fn(ts), float), 20.0)
    w = np.exp(-(np.log2(np.maximum(f, 1.0)[:, None] / fc[None, :]) / bw) ** 2)
    _, y = signal.istft(Z * w, SR, nperseg=nper, noverlap=nper * 3 // 4)
    y = y[:len(x)]
    return np.pad(y, (0, len(x) - len(y)))


def fade(x, fi=0.004, fo=0.03):
    x = st(x).copy()
    a, b = N(fi), N(fo)
    if a:
        x[:a] *= np.linspace(0, 1, a)[:, None]
    if b:
        x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x


def fit(x, d):
    x = st(x)
    n = N(d)
    return x[:n] if len(x) >= n else np.pad(x, ((0, n - len(x)), (0, 0)))


def master(x, peak=0.89, drive=1.3):
    x = st(x)
    x = x / (np.max(np.abs(x)) + 1e-12)
    x = np.tanh(x * drive) / np.tanh(drive)
    return x / (np.max(np.abs(x)) + 1e-12) * peak


def make_loop(gen, d, xf=2.0):
    """Seamless loop: the extra tail is crossfaded into the head."""
    x = st(gen(d + xf))
    n, m = N(d), N(xf)
    out = x[:n].copy()
    w = np.linspace(0, 1, m)[:, None]
    out[:m] = x[:m] * np.sqrt(w) + x[n:n + m] * np.sqrt(1 - w)
    return out


# ---------------------------------------------------------------- sounds
def drone(d, seed=1, f0=55.0):
    t = tt(d)
    def l(fc, s): return 0.35 + 0.65 * srand(d, seed + s, fc)
    x = (np.sin(2 * np.pi * f0 * t) * l(0.15, 1)
         + 0.8 * np.sin(2 * np.pi * f0 * 1.0595 * t + 1.3) * l(0.12, 2)
         + 0.35 * np.sin(2 * np.pi * f0 * 2 * t + 0.4) * l(0.2, 3)
         + 0.2 * np.sin(2 * np.pi * f0 * 2 * 1.0595 * t + 2.1) * l(0.18, 4)
         + 0.1 * np.sin(2 * np.pi * f0 * 3 * t) * l(0.1, 5))
    x = np.tanh(0.9 * x) + 0.35 * lp(brown(d, seed + 9), 110)
    x = x + bp(pink(d, seed + 7), 1800, 4200) * 0.04 * l(0.08, 6)
    return np.stack([x, np.roll(x, N(0.013))], 1)


def wind(d, seed=3, howl=0.8):
    base = pink(d, seed)
    x = np.zeros(N(d))
    for i, (lo, hi_, a) in enumerate([(110, 380, 1.0), (380, 950, 0.65), (950, 2400, 0.3)]):
        x += bp(base, lo, hi_) * a * (0.2 + 0.8 * srand(d, seed + 10 + i, 0.35 + 0.2 * i))
    if howl > 0:
        cen = srand(d, seed + 20, 0.25)
        tl = tt(d)
        y = tvf(white(d, seed + 21), lambda ts: 250 * 3.2 ** np.interp(ts, tl, cen), bw=0.12)
        y = y / (np.std(y) + 1e-12) * np.std(x) * howl
        x = x + y * (0.3 + 0.7 * srand(d, seed + 22, 0.3))
    x = x * (0.35 + 0.65 * srand(d, seed + 1, 0.2))
    return 0.5 * (st(x, -0.3) + st(np.roll(x, N(0.021)), 0.3))


def thump(fh=95.0, fl=42.0, dur=0.25, tau=0.07, seed=5):
    t = tt(dur)
    f = fl + (fh - fl) * np.exp(-t / 0.03)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / tau)
    a = N(0.004)
    x[:a] *= np.linspace(0, 1, a)
    x = x + lp(white(dur, seed), 350) * np.exp(-t / 0.012) * 0.25
    return lp(x, 200)


def heartbeat(d, bpm0, bpm1, seed=30):
    buf = np.zeros((N(d) + N(1), 2))
    t = 0.05
    while t < d - 0.15:
        bpm = bpm0 + (bpm1 - bpm0) * t / d
        place(buf, thump(seed=seed), t, 1.0)
        place(buf, thump(110, 48, 0.22, 0.055, seed + 1), t + min(0.3, 18.0 / bpm), 0.7)
        t += 60.0 / bpm
    return fit(reverb(buf[:N(d)], wet=0.12, rt=1.0), d)


def stinger(d=3.0, seed=7, screech=1.0, boom=1.0):
    t = tt(d)
    f = 30 + 95 * np.exp(-t / 0.11)
    bm = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.6)
    bm[:N(0.003)] *= np.linspace(0, 1, N(0.003))
    tr = bp(white(d, seed), 700, 7000) * np.exp(-t / 0.03)
    sc = np.zeros(N(d))
    for i, fr in enumerate([1760.0, 1864.7, 1975.5, 2093.0, 2217.5]):
        vib = 1 + 0.010 * np.sin(2 * np.pi * (5.5 + 0.8 * i) * t + i)
        gl = 1 - 0.07 * (1 - np.exp(-t / 0.7))
        sc += signal.sawtooth(2 * np.pi * np.cumsum(fr * vib * gl) / SR) * (0.6 + 0.1 * i)
    sc = bp(sc, 900, 6500) * expdec(d, 0.5, 0.004)
    sc = sc / (np.std(sc[:N(0.5)]) + 1e-12) * 0.22 * screech
    x = st(boom * bm + 0.55 * tr) + np.stack([sc * 1.1, sc * 0.9], 1)
    return reverb(x, wet=0.5, rt=2.6, damp=5000)


def riser(d=6.0, hit=4.0, seed=8):
    t = tt(hit)
    y = tvf(white(hit, seed), lambda ts: 160 * 40 ** np.clip(ts / hit, 0, 1), bw=0.55)
    env = (t / hit) ** 2.2
    y = y / (np.std(y[-N(0.5):]) + 1e-12) * 0.35 * env
    ton = sum(np.sin(2 * np.pi * np.cumsum(110 * 2 ** k * 2 ** (t / hit)) / SR) * 0.5 ** k for k in range(4))
    buf = np.zeros((N(d) + N(5), 2))
    place(buf, y + ton * env * 0.22, 0)
    place(buf, stinger(d - hit + 0.3, seed + 1), hit)
    return fade(buf[:N(d)], 0.01, 0.3)


def reverse_swell(d=2.0, seed=9):
    t = tt(0.4)
    h = bp(white(0.4, seed), 300, 6000) * np.exp(-t / 0.05) + np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.15)
    h = h + 0.4 * (np.sin(2 * np.pi * 622.25 * t) + np.sin(2 * np.pi * 659.26 * t)) * np.exp(-t / 0.3)
    y = fit(reverb(h, wet=1.2, rt=d * 0.95, damp=7000, seed=seed), d)[::-1].copy()
    y[-N(0.004):] *= np.linspace(1, 0, N(0.004))[:, None]
    return y


VOW = [(800, 1150, 2900), (400, 2000, 2600), (300, 2300, 3000), (450, 800, 2830), (350, 600, 2700)]


def whisper(d=6.0, seed=12):
    r = R(seed)
    buf = np.zeros((N(d) + N(1), 2))
    t = 0.08
    while t < d - 0.25:
        syl = r.uniform(0.12, 0.34)
        nz = white(syl, r.integers(1 << 30))
        if r.random() < 0.3:
            y = hp(nz, 3200) * 0.7 + bp(nz, 4500, 9000) * 0.4
        else:
            F = VOW[int(r.integers(len(VOW)))]
            y = sum(reson(nz, f, 7) * g for f, g in zip(F, (1.0, 0.7, 0.35))) + hp(nz, 2500) * 0.12
        e = np.sin(np.pi * np.linspace(0, 1, len(y))) ** 1.5
        place(buf, y * e / (np.std(y) + 1e-12), t, r.uniform(0.4, 1.0), r.uniform(-0.8, 0.8))
        t += syl * r.uniform(0.7, 1.05) + (r.uniform(0.15, 0.5) if r.random() < 0.25 else 0)
    return fit(reverb(buf[:N(d)], wet=0.55, rt=2.0, damp=6000), d)


def whoosh(d=1.2, seed=13, f_lo=250, f_hi=2600):
    tc, sg = d * 0.55, d * 0.2
    y = tvf(pink(d, seed), lambda ts: f_lo + (f_hi - f_lo) * np.exp(-((ts - tc) / sg) ** 2), bw=0.9)
    t = tt(d)
    y = y * np.exp(-((t - tc) / (d * 0.22)) ** 2)
    a = (np.clip(t / d * 2 - 1, -1, 1) * 0.8 + 1) * np.pi / 4
    out = np.stack([y * np.cos(a), y * np.sin(a)], 1) * np.sqrt(2)
    return fit(reverb(out, wet=0.2, rt=1.2), d)


def glitch(d=0.8, seed=14):
    r = R(seed)
    buf = np.zeros((N(d), 2))
    t = 0.0
    while t < d:
        seg = r.uniform(0.02, 0.08)
        n, i = N(seg), N(t)
        k = int(r.choice(4, p=[0.4, 0.25, 0.2, 0.15]))
        if k == 0:
            y = white(seg, r.integers(1 << 30)) * 0.6
        elif k == 1:
            y = signal.square(2 * np.pi * r.uniform(300, 3000) * tt(seg)) * 0.35
        elif k == 2:
            raw = white(seg, r.integers(1 << 30))
            step = int(r.integers(20, 200))
            y = np.repeat(raw[::step], step)[:n] * 0.5
            y = np.pad(y, (0, n - len(y)))
        else:
            y = np.zeros(n)
        j = min(len(buf), i + n)
        if j > i:
            buf[i:j] += st(y[:j - i], r.uniform(-0.6, 0.6))
        t += seg
    buf += st(0.12 * signal.sawtooth(2 * np.pi * 50 * tt(d)) * (srand(d, seed + 3, 12) > 0.4))
    return fade(hp(buf, 120), 0.003, 0.02)


def thunder(d=6.0, seed=15):
    t = tt(d)
    crack = hp(white(d, seed), 1500) * np.exp(-t / 0.04) * 0.8 + bp(white(d, seed + 1), 400, 3000) * np.exp(-t / 0.12) * 0.5
    rum = lp(brown(d, seed + 2), 140)
    env = np.zeros(N(d))
    for t0, a, tau in [(0.05, 1.0, 0.9), (0.6, 0.7, 0.8), (1.4, 0.55, 1.1), (2.3, 0.4, 1.3)]:
        u = np.clip(t - t0, 0, None)
        env += a * (t > t0) * (1 - np.exp(-u / 0.08)) * np.exp(-u / tau)
    x = crack + rum / (np.std(rum) + 1e-12) * 0.55 * env
    return fit(reverb(x, wet=0.35, rt=3.0), d)


def creak(d=2.5, seed=16, res=(520, 1240, 2100)):
    r = R(seed)
    imp = np.zeros(N(d))
    t = 0.02
    while t < d - 0.02:
        imp[N(t)] = r.uniform(0.5, 1.0)
        t += r.uniform(0.8, 1.2) / (14 + 42 * np.sin(np.pi * t / d) ** 2)
    y = sum(reson(imp, f, 30) * g for f, g in zip(res, (1.0, 0.6, 0.35)))
    y = hp(y, 200) * np.sin(np.pi * tt(d) / d) ** 0.6
    y = y / (np.max(np.abs(y)) + 1e-12)
    return fit(reverb(y, wet=0.25, rt=1.5), d)


NOTE = {'A4': 440.0, 'B4': 493.88, 'C5': 523.25, 'D5': 587.33, 'E5': 659.26, 'F5': 698.46,
        'G#5': 830.61, 'A5': 880.0, 'B5': 987.77, 'C6': 1046.5}


def music_box(d=12.0, seed=17):
    seq = ['A4', 'C5', 'E5', 'A5', 'G#5', 'E5', 'F5', 'E5', 'D5', 'C5', 'B4', 'E5',
           'A4', 'C5', 'E5', 'A5', 'B5', 'C6', 'B5', 'G#5', 'E5', 'D5', 'C5', 'B4', 'A4']
    r = R(seed)
    buf = np.zeros((N(d) + N(3), 2))
    t = 0.25
    tn = tt(2.2)
    for i, nm in enumerate(seq):
        f = NOTE[nm] * (1 - 0.003 * i) * (1 + r.normal(0, 0.002))
        x = sum(a * np.sin(2 * np.pi * f * m * tn) * np.exp(-tn / dec)
                for m, a, dec in [(1, 1.0, 1.4), (2.756, 0.32, 0.5), (5.404, 0.14, 0.22), (8.93, 0.06, 0.1)])
        x[:N(0.002)] *= np.linspace(0, 1, N(0.002))
        place(buf, x, t, 0.45, -0.25 + 0.5 * (i % 2))
        place(buf, hp(white(0.02, i + 500), 3000) * expdec(0.02, 0.004), t, 0.05)
        t += 0.34 * (1 + 0.04 * i)
        if t > d - 1.2:
            break
    return fit(reverb(buf, wet=0.45, rt=3.0, damp=6000), d)


def tension_loop(d=16.0, bpm=120, seed=19):
    beat = 60.0 / bpm
    buf = np.zeros((N(d) + N(2), 2))
    for b in range(int(round(d / beat))):
        t0 = b * beat
        p = lp(signal.sawtooth(2 * np.pi * 55 * tt(0.35)), 300) * expdec(0.35, 0.09)
        place(buf, p, t0, 0.8 if b % 4 == 0 else 0.55)
        place(buf, hp(white(0.03, seed + b), 3000) * expdec(0.03, 0.006), t0 + beat / 2, 0.22, 0.3)
    tail = buf[N(d):].copy()
    buf = buf[:N(d)]
    buf[:len(tail)] += tail

    def pad(dd):
        t = tt(dd)
        trem = 0.6 + 0.4 * np.sin(2 * np.pi * 6 * t)
        y = (np.sin(2 * np.pi * 1567.98 * t) + np.sin(2 * np.pi * 1661.22 * t)) * 0.04 * trem
        return st(y + 0.12 * np.sin(2 * np.pi * 55 * t) + 0.25 * lp(brown(dd, seed + 99), 90))
    return buf + make_loop(pad, d, 2.0)


def lantern_off(d=1.2, seed=18):
    t = tt(d)
    x = hp(white(d, seed), 1800) * np.exp(-t / 0.12) * 0.5 * (t < 0.45)
    x = x + bp(white(d, seed + 1), 200, 2000) * np.exp(-t / 0.01) * 0.4
    x = x + np.sin(2 * np.pi * np.cumsum(45 + 40 * np.exp(-t / 0.05)) / SR) * np.exp(-t / 0.25) * 0.9
    return fit(reverb(x, wet=0.3, rt=1.6), d)


def buzz(d=0.5, seed=20):
    t = tt(d)
    gate = (srand(d, seed, 25) > 0.45).astype(float)
    y = bp(signal.sawtooth(2 * np.pi * 100 * t) * 0.5 + signal.square(2 * np.pi * 50 * t) * 0.3, 90, 3000)
    y = y * gate + hp(white(d, seed + 1), 2000) * 0.15 * gate
    return fade(st(y), 0.002, 0.02)


def ambience(d, seed=40):
    buf = np.zeros((N(d) + N(8), 2))
    place(buf, drone(d, seed), 0, 0.55)
    place(buf, wind(d, seed + 1, 0.6), 0, 0.5)
    r = R(seed + 2)
    t = 3.0
    while t < d - 3:
        k, s = int(r.integers(3)), int(r.integers(1 << 30))
        if k == 0:
            place(buf, creak(float(r.uniform(1.5, 2.5)), s), t, 0.18)
        elif k == 1:
            place(buf, whisper(float(r.uniform(1.0, 2.0)), s), t, 0.12)
        else:
            place(buf, lp(thunder(4.0, s), 300), t, 0.25)
        t += float(r.uniform(6, 11))
    return buf[:N(d)]


# ---------------------------------------------------------------- intro / outro soundtracks
def ramp(d, a): return np.clip(tt(d) / a, 0, 1)[:, None]


def intro_mix(D=6.0):
    b = np.zeros((N(D) + N(6), 2))
    place(b, wind(D, 101, 0.7) * ramp(D, 0.8), 0, 0.32)
    place(b, drone(D, 102) * ramp(D, 1.0), 0, 0.38)
    place(b, creak(1.6, 103), 0.85, 0.3)
    place(b, whisper(1.7, 104), 1.32, 0.42)
    place(b, reverse_swell(0.9, 105), 2.22, 0.55)
    place(b, lantern_off(1.0, 106), 2.90, 0.55)
    place(b, stinger(2.9, 107), 3.12, 1.0)
    place(b, glitch(0.22, 108), 3.12, 0.3)
    place(b, buzz(0.46, 109), 3.30, 0.18)
    place(b, whoosh(1.1, 110, 140, 900), 3.70, 0.45)
    x = b[:N(D)] * (1 - np.clip((tt(D) - 5.25) / 0.7, 0, 1))[:, None]
    return master(x, 0.89, 1.2)


def outro_mix(D=5.0):
    b = np.zeros((N(D) + N(6), 2))
    place(b, wind(D, 201, 0.6) * ramp(D, 0.6), 0, 0.5)
    place(b, drone(D, 202, 49.0) * ramp(D, 0.8), 0, 0.5)
    place(b, whoosh(1.0, 203, 160, 1000), 0.30, 0.45)
    place(b, creak(1.8, 204), 1.7, 0.25)
    place(b, whisper(1.6, 205), 2.4, 0.35)
    place(b, lantern_off(1.0, 206), 4.02, 0.7)
    place(b, stinger(2.0, 207, screech=0.0, boom=1.0), 4.08, 0.55)
    x = b[:N(D)] * (1 - np.clip((tt(D) - 4.45) / 0.5, 0, 1))[:, None]
    return master(x, 0.89, 1.2)


PACK = [
    ('01_ambience_dark_loop_40s', lambda: make_loop(lambda d: ambience(d, 40), 40.0, 3.0)),
    ('02_wind_howl_20s', lambda: fade(wind(20.0, 3, 1.0), 0.5, 1.0)),
    ('03_heartbeat_slow', lambda: heartbeat(12.0, 62, 66, 30)),
    ('04_heartbeat_fast', lambda: heartbeat(10.0, 105, 150, 31)),
    ('05_jumpscare_stinger', lambda: fit(stinger(3.0, 7), 4.5)),
    ('06_riser_to_hit', lambda: riser(6.0, 4.0, 8)),
    ('07_reverse_swell', lambda: reverse_swell(2.2, 9)),
    ('08_ghost_whispers', lambda: whisper(7.0, 12)),
    ('09_whoosh_dark_1', lambda: whoosh(1.2, 13, 200, 2200)),
    ('10_whoosh_dark_2', lambda: whoosh(0.9, 21, 120, 1200)),
    ('11_glitch_static', lambda: glitch(0.8, 14)),
    ('12_thunder', lambda: thunder(6.0, 15)),
    ('13_metal_creak', lambda: creak(2.8, 16)),
    ('14_music_box_creepy', lambda: music_box(12.0, 17)),
    ('15_tension_pulse_loop_16s', lambda: tension_loop(16.0, 120, 19)),
    ('16_lantern_off', lambda: lantern_off(1.4, 18)),
]


def save_wav(path, x):
    wavfile.write(path, SR, (np.clip(st(x), -1, 1) * 32767).astype(np.int16))


def to_mp3(wav, mp3):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-codec:a', 'libmp3lame', '-b:a', '320k', mp3], check=True)


if __name__ == '__main__':
    what, out = sys.argv[1], sys.argv[2]
    if what == 'pack':
        os.makedirs(out, exist_ok=True)
        tmp = os.path.join(out, '_tmp.wav')
        for name, gen in PACK:
            save_wav(tmp, master(gen(), 0.89, 1.15))
            to_mp3(tmp, os.path.join(out, name + '.mp3'))
            print('ok', name, flush=True)
        os.remove(tmp)
    elif what == 'intro':
        save_wav(out, intro_mix())
    elif what == 'outro':
        save_wav(out, outro_mix())
