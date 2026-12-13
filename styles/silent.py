#!/usr/bin/env python3
"""«عيشة قنديشة» as an old silent film.

The silhouette scenes are re-cut between intertitle cards, printed in black and white at 16 frames per
second and tinted the way silent films were (blue for night, red for the horror), then aged: grain, flicker,
gate weave, scratches, dust, a rounded gate and iris shots. The sound is a cinema pianist (synthesized
piano) over the clatter of the projector.

    python3 -I styles/silent.py test OUT.jpg 1 5 12 16 22.4 24
    python3 -I styles/silent.py render OUT.mp4
"""
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
from common import A, K, S, H, W  # noqa: E402

TAU = 2 * math.pi
FILM_FPS = 16
CARD_LINES = [['في ليلة مقمرة،', 'كان سعيد عائدًا وحده إلى الدوار'], ['فسمع امرأة تناديه باسمه', 'من جهة الوادي'],
              ['كانت جميلة، فاقترب منها،', 'ولم ينظر إلى قدميها'], ['يقولون إنها ما زالت تنادي', 'كل من يمشي وحده']]
# (kind, start, end, card index or story time at the start of the shot)
EDIT = [('card', 0.0, 3.0, 0), ('shot', 3.0, 7.8, 2.7), ('card', 7.8, 10.6, 1), ('shot', 10.6, 14.6, 11.2),
        ('card', 14.6, 17.4, 2), ('shot', 17.4, 25.4, 17.3), ('card', 25.4, 28.2, 3), ('title', 28.2, 30.0, None)]
SEPIA, BLUE, RED, TITLE_TINT = (1.0, 0.90, 0.74), (0.60, 0.77, 1.0), (1.0, 0.40, 0.30), (1.0, 0.46, 0.34)


def sm(x):
    return S.sm(x)


def segment(t):
    for seg in EDIT:
        if seg[1] <= t < seg[2]:
            return seg
    return EDIT[-1]


def story_time(t):
    """Output time -> story time of the silhouette film (None on cards)."""
    kind, s0, s1, a = segment(t)
    return a + (t - s0) if kind == 'shot' else None


# ------------------------------------------------------------------ intertitle cards
def card_frame(ctx, title=False):
    x0, y0, x1, y1 = 170, 120, W - 170, H - 120
    ctx.set_source_rgb(0.93, 0.93, 0.93)
    ctx.set_line_width(3)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.stroke()
    ctx.set_line_width(1.5)
    ctx.rectangle(x0 + 16, y0 + 16, x1 - x0 - 32, y1 - y0 - 32)
    ctx.stroke()
    for (cx, cy, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(sx, sy)
        ctx.set_line_width(2)
        for rr in (34, 48):
            ctx.new_sub_path()
            ctx.arc(0, 0, rr, 0, math.pi / 2)
            ctx.stroke()
        S.poly(ctx, [(17, 6), (28, 17), (17, 28), (6, 17)])
        ctx.fill()
        ctx.restore()
    for cy, d in ((y0 + 16, 1), (y1 - 16, -1)):
        ctx.save()
        ctx.translate(W / 2, cy)
        ctx.scale(1, d)
        S.poly(ctx, [(0, -9), (16, 0), (0, 9), (-16, 0)])
        ctx.fill()
        for sxx in (-1, 1):
            ctx.new_sub_path()
            ctx.arc(sxx * 34, 0, 5, 0, TAU)
            ctx.fill()
            ctx.set_line_width(2)
            ctx.move_to(sxx * 46, 0)
            ctx.line_to(sxx * 150, 0)
            ctx.stroke()
        ctx.restore()


def build_card(lines, font, sizes, gap=30, title=False):
    surf, ctx = C.new_surface()
    ctx.set_source_rgb(0, 0, 0)
    ctx.paint()
    card_frame(ctx, title)
    img = C.bgra(surf)[..., 1].astype(np.float32)
    masks = [C.text_mask(t, font, s) for t, s in zip(lines, sizes)]
    tot = sum(m.shape[0] for m in masks) + gap * (len(masks) - 1)
    y = int(H / 2 - tot / 2)
    for k, m in enumerate(masks):
        x = int(W / 2 - m.shape[1] / 2)
        img[y:y + m.shape[0], x:x + m.shape[1]] = np.maximum(img[y:y + m.shape[0], x:x + m.shape[1]], m * 238)
        y += m.shape[0] + gap
        if title and k == 0:
            cv2.line(img, (int(W / 2 - 260), y - gap // 2), (int(W / 2 + 260), y - gap // 2), 200, 2, cv2.LINE_AA)
            cv2.circle(img, (W // 2, y - gap // 2), 7, 230, -1, cv2.LINE_AA)
    return np.clip(img, 0, 255).astype(np.uint8)


CARDS = [build_card(l, C.F_AMIRI, (92, 92)) for l in CARD_LINES]
TITLE_CARD = build_card([C.TITLE, C.BRAND], C.F_AMIRI, (190, 64), gap=56, title=True)


# ------------------------------------------------------------------ the film itself: grain, gate, scratches, dust
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_qx, _qy = np.maximum(np.abs(_xx - W / 2 + 0.5) - (W / 2 - 70), 0), np.maximum(np.abs(_yy - H / 2 + 0.5) - (H / 2 - 70), 0)
_sd = np.sqrt(_qx ** 2 + _qy ** 2) - 64
_u, _v = (_xx + 0.5) / W * 2 - 1, (_yy + 0.5) / H * 2 - 1
GATE = (np.clip(-_sd / 9.0, 0, 1) * (1 - 0.4 * K.smv((np.sqrt(_u * _u + 0.8 * _v * _v) - 0.5) / 0.85))).astype(np.float32)
DIST_X, DIST_Y = _xx, _yy
del _qx, _qy, _sd, _u, _v
_g = np.random.RandomState(5).randn(860, 1360).astype(np.float32)
_g = cv2.resize(cv2.GaussianBlur(_g, (0, 0), 0.7), (2040, 1290), interpolation=cv2.INTER_LINEAR)
FGRAIN = (_g / _g.std()).astype(np.float32)
LUT = np.clip(255 * np.clip((np.arange(256) / 255.0 - 0.03) * 1.5, 0, 1) ** 0.8, 0, 255).astype(np.uint8)


def make_scratches(seed):
    r = np.random.RandomState(seed)
    out, fu = [], 0
    while fu < 30 * FILM_FPS:
        fu += int(r.exponential(14)) + 2
        out.append(dict(f0=fu, n=int(r.randint(3, 26)), x=r.uniform(80, W - 80), dx=r.uniform(-2.5, 2.5),
                        val=r.choice([-1, 1]) * r.uniform(40, 120), w=int(r.choice([1, 1, 2, 3])), wob=r.uniform(0, 3)))
    return out


SCRATCHES = make_scratches(21)


def film(Y, fu, tint, iris=None, grain=12.0):
    """Age one 8-bit luminance frame and print it with a tint. Returns RGB uint8."""
    r = np.random.RandomState(fu * 977 + 5)
    Yf = cv2.GaussianBlur(Y, (0, 0), 0.85).astype(np.float32)
    Yf = cv2.warpAffine(Yf, np.float32([[1, 0, r.uniform(-1.6, 1.6)], [0, 1, r.uniform(-2.2, 2.2)]]), (W, H))
    Yf *= 1 + float(np.clip(r.randn() * 0.045, -0.11, 0.11))
    ox, oy = r.randint(0, 2040 - W), r.randint(0, 1290 - H)
    Yf += FGRAIN[oy:oy + H, ox:ox + W] * grain * (0.55 + 0.45 * np.clip(Yf / 150, 0, 1))
    for s in SCRATCHES:
        if s['f0'] <= fu < s['f0'] + s['n']:
            k = fu - s['f0']
            x = int(s['x'] + s['dx'] * k + 3 * math.sin(k * 0.9 + s['wob']))
            cv2.line(Yf, (x, 0), (x + int(r.uniform(-4, 4)), H), float(s['val']), s['w'], cv2.LINE_AA)
    for _ in range(r.poisson(7)):
        x, y, sz = int(r.uniform(0, W)), int(r.uniform(0, H)), r.uniform(1.0, 4.5)
        val = -170.0 if r.rand() < 0.75 else 140.0
        cv2.ellipse(Yf, (x, y), (int(sz + 0.5), int(sz * r.uniform(0.5, 1.4) + 0.5)), r.uniform(0, 180), 0, 360, val, -1, cv2.LINE_AA)
    if r.rand() < 0.07:
        x0, y0 = r.uniform(100, W - 100), r.uniform(100, H - 100)
        a, L = r.uniform(0, TAU), r.uniform(40, 140)
        pts = [[x0 + math.cos(a + 1.2 * math.sin(u * 3)) * L * u, y0 + math.sin(a + 1.2 * math.sin(u * 3)) * L * u] for u in np.linspace(0, 1, 12)]
        cv2.polylines(Yf, [np.int32(pts)], False, -150.0, 1, cv2.LINE_AA)
    Yf *= GATE
    if iris is not None:
        cx, cy, rad = iris
        d = np.sqrt((DIST_X - cx) ** 2 + (DIST_Y - cy) ** 2)
        Yf *= np.clip((rad - d) / 4.0, 0, 1)
    Yf = np.clip(Yf, 0, 255)
    y = Yf / 255.0
    out = np.empty((H, W, 3), np.uint8)
    for c in range(3):
        out[..., c] = np.clip(Yf * (tint[c] + (1 - tint[c]) * y * y * 0.55), 0, 255).astype(np.uint8)
    return out


def scene_luma(ts):
    i = min(int(round(ts * C.FPS)), C.NF - 1)
    rgb = S.render(i, text=False, glitch=False, post=False)
    Y = cv2.LUT(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), LUT)
    q = cv2.resize(Y, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
    bloom = cv2.GaussianBlur(np.maximum(q - 150, 0), (0, 0), 5) * 0.9
    Y = cv2.add(Y, cv2.resize(bloom, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.uint8))
    if 23.38 <= ts < 23.62:
        off = (-150, 95, 0, 0)[int((ts - 23.38) * FILM_FPS) % 4]
        if off:
            Y = np.roll(Y, off, 0)
            yb = off % H
            Y[max(0, yb - 22):yb + 22] = 0
    return Y


_cache = {'fu': None, 'img': None}


def render(i):
    t = i / C.FPS
    fu = int(math.floor(t * FILM_FPS + 1e-6))
    if _cache['fu'] == fu:
        return _cache['img']
    tq = fu / FILM_FPS
    kind, s0, s1, a = segment(tq)
    iris = None
    if kind == 'shot':
        ts = a + (tq - s0)
        Y = scene_luma(ts)
        tint = RED if ts >= 21.85 else BLUE
        if s0 == 3.0 and tq - s0 < 0.9:
            mx = S.to_screen(S.camera(ts, 0), 1.0, S.STATES[int(ts * C.FPS)]['x'], S.G0 - 150)
            iris = (mx[0], mx[1], 1250 * sm((tq - s0) / 0.9) ** 1.6)
        if s0 == 17.4 and s1 - tq < 0.55:
            j = min(int(round(ts * C.FPS)), C.NF - 1)
            ln = S.LANT[j]
            lx, ly, _ = S.to_screen(S.camera(ts, j), 1.0, ln['x'], ln['y'])
            iris = (lx, ly, 1400 * sm((s1 - tq) / 0.55) ** 1.4)
        fade = 1.0
    else:
        Y = CARDS[a] if kind == 'card' else TITLE_CARD
        tint = TITLE_TINT if kind == 'title' else SEPIA
        fade = sm((tq - s0) / 0.3) * (1 - sm((tq - (s1 - 0.3)) / 0.3)) if kind == 'card' else sm((tq - s0) / 0.3) * (1 - sm((tq - 29.3) / 0.6))
        if fade < 0.999:
            Y = cv2.convertScaleAbs(Y, alpha=fade)
    img = film(Y, fu, tint, iris)
    _cache['fu'], _cache['img'] = fu, img
    return img


# ------------------------------------------------------------------ the cinema pianist and the projector
NOTE_I = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def midi(n):
    k, acc = 1, 0
    if n[1] == '#':
        k, acc = 2, 1
    elif n[1] == 'b':
        k, acc = 2, -1
    return 12 * (int(n[k:]) + 1) + NOTE_I[n[0]] + acc


def piano(m, dur, vel, seed):
    f = 440.0 * 2 ** ((m - 69) / 12)
    n = A.N(dur)
    t = np.arange(n) / A.SR
    y = np.zeros(n)
    B = 0.0004 * (f / 261.6) ** 0.5
    for k in range(1, 15):
        fk = k * f * math.sqrt(1 + B * k * k)
        if fk > 11000:
            break
        amp = 1.0 / k ** (1.55 - 0.75 * vel)
        tau = min(6.0, 2.6 * (261.6 / f) ** 0.6) / (1 + 0.4 * (k - 1))
        env = 0.62 * np.exp(-t / (tau * 0.22)) + 0.38 * np.exp(-t / tau)
        y += amp * np.sin(2 * np.pi * fk * t + k * 0.7) * env
    nh = A.N(0.025)
    hit = A.bp(A.white(0.025, seed), min(1.5 * f, 4000), min(10 * f, 15000)) * np.exp(-np.arange(nh) / A.SR / 0.006)
    y[:nh] += hit * 0.25 * vel
    a = A.N(0.002)
    y[:a] *= np.linspace(0, 1, a)
    rl = min(n, A.N(0.08))
    y[-rl:] *= np.linspace(1, 0, rl)
    return y * vel


def score():
    ev = []

    def add(t, notes, dur, vel):
        for nn in ([notes] if isinstance(notes, str) else notes):
            ev.append((t, midi(nn), dur, vel))

    def oct_(n):
        return n[:-1] + str(int(n[-1]) + 1)
    for t, n in zip([0.25, 1.15, 2.05, 2.95, 3.85, 4.75, 5.65, 6.55], ['D2', 'A1', 'Bb1', 'A1', 'D2', 'F2', 'E2', 'A1']):
        add(t, [n, oct_(n)], 2.2, 0.55)
    for t, ch, v in [(0.7, ['D4', 'F4', 'A4'], 0.38), (2.5, ['D4', 'G4', 'Bb4'], 0.38), (4.3, ['F4', 'A4', 'D5'], 0.40),
                     (6.1, ['E4', 'G4', 'C#5'], 0.42)]:
        add(t, ch, 1.8, v)
    for t, n, d in [(6.95, 'A4', 0.4), (7.25, 'Bb4', 0.4), (7.55, 'A4', 1.0)]:
        add(t, n, d, 0.45)
    add(7.85, ['D2', 'A2'], 4.0, 0.45)
    add(11.0, ['Bb1', 'F2'], 4.0, 0.45)
    for t, n, d, v in [(8.0, 'A5', 1.0, 0.42), (9.0, 'G#5', 0.5, 0.36), (9.5, 'A5', 0.5, 0.38), (10.0, 'C6', 1.2, 0.45),
                       (11.2, 'B5', 0.4, 0.36), (11.6, 'A5', 0.6, 0.38), (12.2, 'F5', 1.4, 0.40), (13.6, 'E5', 1.2, 0.38)]:
        add(t, n, d, min(1.0, v * 1.35))
    t, k = 11.0, 0
    while t < 14.6:
        add(t, 'D4' if k % 2 == 0 else 'F4', 0.3, 0.14 + 0.06 * (t - 11.0) / 3.6)
        t, k = t + 1 / 8, k + 1
    t, k = 14.6, 0
    while t < 21.8:
        add(t, 'D2' if k % 2 == 0 else 'D3', 0.3, 0.16 + 0.6 * ((t - 14.6) / 7.2) ** 1.5)
        t, k = t + 1 / 12, k + 1
    base = midi('D4')
    for j, (t, v) in enumerate(zip([15.0, 15.9, 16.8, 17.6, 18.35, 19.05, 19.7, 20.3, 20.85, 21.35],
                                   np.linspace(0.35, 0.82, 10))):
        for iv in (0, 3, 6):
            ev.append((t, base + j + iv, 1.0, float(v)))
    for tt, sc in ((21.85, 1.0), (22.15, 0.8)):
        add(tt, ['D1', 'Eb1', 'A1', 'D2'], 4.0, 1.0 * sc)
        add(tt, ['C#5', 'D5', 'G#5', 'A5', 'D6'], 4.0, 1.0 * sc)
    for j in range(24):
        ev.append((22.5 + j * 0.065, midi('D6') - j, 0.3, 0.55))
    add(23.48, ['C#4', 'E4', 'G4', 'Bb4'], 2.0, 0.95)
    add(23.48, ['A1', 'A2'], 2.0, 0.9)
    if S.LANT_HIT:
        add(S.LANT_HIT + 0.1, ['B6', 'C7'], 0.6, 0.8)
    t, k = 24.0, 0
    while t < 25.4:
        add(t, 'D2' if k % 2 == 0 else 'Ab2', 0.3, 0.6 - 0.3 * (t - 24.0) / 1.4)
        t, k = t + 1 / 14, k + 1
    add(25.5, ['D2', 'A2'], 3.0, 0.38)
    for t, n, d, v in [(25.7, 'A5', 0.8, 0.33), (26.5, 'G#5', 0.5, 0.30), (27.0, 'A5', 0.5, 0.31), (27.5, 'F5', 1.2, 0.32)]:
        add(t, n, d, v * 1.35)
    add(27.0, ['D4', 'F4', 'A4'], 1.5, 0.25)
    add(28.25, ['D1', 'D2', 'A2'], 3.0, 0.9)
    add(28.25, ['D4', 'F4', 'A4', 'D5'], 3.0, 0.75)
    return ev


def projector(d, seed=90):
    out = np.zeros((A.N(d), 2))
    r = A.R(seed)
    click = A.bp(A.white(0.004, seed), 1500, 7000)
    for k in range(int(d * FILM_FPS)):
        A.place(out, click * r.uniform(0.5, 1.0), k / FILM_FPS + r.uniform(0, 0.003), 0.05, r.uniform(-0.2, 0.2))
    t = A.tt(d)
    hum = sum(np.sin(2 * np.pi * 50 * h * t + h) / h for h in (1, 2, 3, 5)) * 0.012
    hiss = A.hp(A.pink(d, seed + 1), 2500) * 0.02
    return out + A.st(hum + hiss + A.lp(A.white(d, seed + 2), 300) * 0.01 * (0.6 + 0.4 * np.sin(2 * np.pi * FILM_FPS * t)))


def soundtrack():
    D = C.DUR
    mus = np.zeros((A.N(D) + A.N(6), 2))
    for k, (t, m, dur, vel) in enumerate(score()):
        A.place(mus, piano(m, dur, vel, 700 + k), t, 1.0, float(np.clip((m - 60) / 40.0, -0.5, 0.5)))
    mus = A.reverb(mus, wet=0.22, rt=1.8, damp=5000)[:A.N(D)]
    mus = mus / (np.max(np.abs(mus)) + 1e-9)
    x = mus + projector(D) * 0.6
    tl = A.tt(D)
    x = x * (np.clip(tl / 0.3, 0, 1) * (1 - np.clip((tl - 29.2) / 0.8, 0, 1)))[:, None]
    return A.master(x, 0.89, 1.1)


if __name__ == '__main__':
    C.run(render, soundtrack)
