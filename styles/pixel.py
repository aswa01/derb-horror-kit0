#!/usr/bin/env python3
"""«عيشة قنديشة» as a pixel-art game scene (same story and timing as silhouette/kandicha.py).

The scene is drawn at 320x180 without anti-aliasing, quantised to a fixed palette with ordered dithering
(gradients, glows and mist become dither patterns), and scaled up six times with hard pixels. Captions are
typed into an RPG text box, the scare is a screen tear, and the soundtrack is chiptune: pulse, triangle and
noise channels, with text blips and 8-bit footsteps.

    python3 -I styles/pixel.py test OUT.jpg 3 12 18 22.4 23.5 29
    python3 -I styles/pixel.py render OUT.mp4
"""
import math
import os
import sys

import cairocffi as cairo
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
from common import A, K, S, H, W  # noqa: E402

TAU = 2 * math.pi
LW, LH, UP = 320, 180, 6
POSE_FPS = 10

PALETTE = np.array([
    (0, 0, 0), (12, 16, 38), (20, 28, 60), (32, 46, 86), (48, 70, 110), (70, 100, 135), (100, 130, 160),
    (250, 244, 214), (222, 210, 170), (180, 170, 140), (30, 40, 70), (22, 30, 52), (16, 40, 40), (40, 38, 60),
    (24, 56, 90), (40, 84, 120), (14, 26, 36), (12, 14, 20), (34, 24, 20), (150, 88, 40), (110, 62, 28),
    (220, 170, 130), (50, 36, 28), (240, 240, 248), (170, 180, 210), (230, 190, 160), (10, 8, 16), (110, 76, 46),
    (30, 24, 24), (255, 214, 110), (255, 170, 60), (200, 110, 40), (60, 6, 12), (110, 12, 18), (170, 30, 26),
    (230, 70, 40), (255, 120, 70), (255, 40, 20), (120, 140, 170), (90, 110, 140), (255, 255, 255), (16, 20, 48),
    (80, 20, 30), (140, 60, 60), (200, 150, 150)], np.float32)
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16 - 0.5


def build_lut():
    g = np.arange(32, dtype=np.float32) * 8 + 4
    r, gg, b = np.meshgrid(g, g, g, indexing='ij')
    pts = np.stack([r, gg, b], -1).reshape(-1, 3)
    w = np.array([0.30, 0.59, 0.11], np.float32) * 3
    d = (((pts[:, None, :] - PALETTE[None, :, :]) ** 2) * w).sum(-1)
    return d.argmin(1).reshape(32, 32, 32).astype(np.uint8)


LUT = build_lut()
DITHER = np.tile(BAYER, (LH // 4 + 1, LW // 4 + 1))[:LH, :LW]


def quantize(img, spread=20.0):
    """RGB float (0..255) -> palette colours with 4x4 ordered dither."""
    x = np.clip(img + DITHER[..., None] * spread, 0, 255).astype(np.int32) >> 3
    return PALETTE[LUT[x[..., 0], x[..., 1], x[..., 2]]]


def sm(x):
    return S.sm(x)


def tint(c, r, k=1.0):
    r = r * k
    if r <= 0:
        return tuple(c)
    rc = (min(1.0, c[0] * 0.95 + 0.1), c[1] * 0.3, c[2] * 0.3)
    return tuple(a + (b - a) * r for a, b in zip(c, rc))


def P(*rgb):
    return tuple(v / 255 for v in rgb)


COL = dict(sky_top=P(12, 16, 38), sky_hor=P(70, 100, 135), moon=P(250, 244, 214), crater=P(222, 210, 170),
           cloud=P(48, 70, 110), far=P(30, 40, 70), midh=P(22, 30, 52), palm=P(16, 40, 40), vill=P(40, 38, 60),
           win=P(255, 214, 110), river=P(24, 56, 90), bank=P(14, 26, 36), ground=P(12, 14, 20), tree=P(34, 24, 20),
           frame=P(0, 0, 0), lantern=P(30, 24, 24), glass=P(255, 214, 110), bat=P(0, 0, 0), star=P(250, 244, 214))
SKY_R = (P(60, 6, 12), P(230, 70, 40))
MAN = dict(body=P(150, 88, 40), sleeve=P(150, 88, 40), sleeve_back=P(110, 62, 28), hood=P(110, 62, 28),
           face=P(220, 170, 130), eye=P(0, 0, 0), legs=P(50, 36, 28))
WOMAN = dict(body=P(240, 240, 248), haik=P(240, 240, 248), fold=P(170, 180, 210), skin=P(230, 190, 160),
             hair=P(10, 8, 16), legs=P(110, 76, 46), hoof=P(30, 24, 24), eye=P(0, 0, 0))
STARS = np.random.RandomState(31).rand(60, 3)
SURF = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH)
CTX = cairo.Context(SURF)
CTX.set_antialias(cairo.ANTIALIAS_NONE)
MIST = (K.pnoise(64, 512, 3, 12, big=60, sx=2.0) * 0.5 + 0.5).astype(np.float32)


def transform(cam, p):
    ecx, ecy, ez = S.layer_params(cam, p)
    s = ez / UP
    return s, round(LW / 2 - ecx * s), round(LH / 2 - ecy * s)


def apply(ctx, cam, p):
    s, ox, oy = transform(cam, p)
    ctx.identity_matrix()
    ctx.translate(ox, oy)
    ctx.scale(s, s)


def to_low(cam, p, x, y):
    s, ox, oy = transform(cam, p)
    return x * s + ox, y * s + oy, s


def scene(t, i, cam, red):
    tp = math.floor(t * POSE_FPS) / POSE_FPS
    ip = min(int(round(tp * C.FPS)), C.NF - 1)
    c = {k: tint(v, red) for k, v in COL.items()}
    mc = {k: tint(v, red, 0.5) for k, v in MAN.items()}
    wc = {k: tint(v, red, 0.5) for k, v in WOMAN.items()}
    ctx = CTX
    apply(ctx, cam, 0.03)
    g = cairo.LinearGradient(0, -150, 0, 760)
    g.add_color_stop_rgb(0, *S.mix3(COL['sky_top'], SKY_R[0], red))
    g.add_color_stop_rgb(1, *S.mix3(COL['sky_hor'], SKY_R[1], red))
    ctx.set_source(g)
    ctx.paint()
    mx, my, mr = S.MOON
    rg = cairo.RadialGradient(mx, my, mr, mx, my, mr * 3.2)
    mcol = S.mix3(COL['moon'], P(255, 120, 70), red)
    rg.add_color_stop_rgba(0, *mcol, 0.35)
    rg.add_color_stop_rgba(1, *mcol, 0.0)
    ctx.set_source(rg)
    ctx.paint()
    for k, (u, v, b) in enumerate(STARS):
        x, y = -300 + u * 2600, -60 + v * 560
        if (x - mx) ** 2 + (y - my) ** 2 < 260 ** 2 or math.sin(t * (1 + 2 * b) + k * 2.1) < -0.6:
            continue
        ctx.set_source_rgb(*c['star'])
        ctx.rectangle(x, y, UP * 0.9, UP * 0.9)
        ctx.fill()
    ctx.set_source_rgb(*mcol)
    ctx.new_sub_path()
    ctx.arc(mx, my, mr, 0, TAU)
    ctx.fill()
    rr = np.random.RandomState(4)
    ctx.set_source_rgb(*S.mix3(COL['crater'], P(230, 70, 40), red))
    for _ in range(6):
        a, d, sz = rr.uniform(0, TAU), rr.uniform(0, 0.7) * mr, rr.uniform(0.1, 0.22) * mr
        ctx.new_sub_path()
        ctx.arc(mx + math.cos(a) * d, my + math.sin(a) * d, sz, 0, TAU)
        ctx.fill()
    apply(ctx, cam, 0.08)
    ctx.set_source_rgb(*c['cloud'])
    for (x0, y0, sc, seed) in S.CLOUDS:
        x, y, w = x0 - 15 * t, y0 + 30, 300 * sc
        ctx.rectangle(x - w / 2, y - 18 * sc, w, 18 * sc)
        ctx.rectangle(x - w / 3, y - 36 * sc, w * 0.62, 20 * sc)
        ctx.rectangle(x - w / 7, y - 50 * sc, w * 0.3, 16 * sc)
        ctx.fill()
    apply(ctx, cam, 0.06)
    S.draw_bats(ctx, {'near': c['bat']}, tp)
    apply(ctx, cam, 0.18)
    S.draw_ridge(ctx, S.FAR_X, S.FAR_Y, c['far'])
    apply(ctx, cam, 0.45)
    S.draw_ridge(ctx, S.MID_X, S.MID_Y, c['midh'])
    ctx.set_source_rgb(*c['vill'])
    for x, w, h in S.HOUSES:
        yb = S.mid_y(x + w / 2) + 6
        ctx.rectangle(x, yb - h, w, h + 30)
    x, w, h = S.MINARET
    yb = S.mid_y(x) + 6
    ctx.rectangle(x, yb - h, w, h + 30)
    ctx.rectangle(x - 3, yb - h - 6, w + 6, 8)
    ctx.fill()
    ctx.set_source_rgb(*c['win'])
    for x, w, h in S.HOUSES[1::2]:
        yb = S.mid_y(x + w / 2) + 6
        ctx.rectangle(x + w * 0.35, yb - h * 0.62, 7, 7)
    ctx.fill()
    for (x, h, lean, seed) in S.PALMS:
        S.draw_palm(ctx, x, h, lean, seed, tp, c['palm'])
    apply(ctx, cam, 0.8)
    S.draw_river(ctx, {'water_t': c['river'], 'water_b': c['river'], 'mid': c['bank']})
    apply(ctx, cam, 1.0)
    S.draw_ground(ctx, {'near': c['ground']}, tp)
    S.draw_tree(ctx, {'near': c['tree']})
    ws = S.woman_state(tp)
    if ws['alpha'] > 0.02 and tp < 24.45:
        ctx.save()
        ctx.translate(S.WOMAN_X, S.gy(S.WOMAN_X))
        if ws['jitter']:
            r = np.random.RandomState(ip + 5)
            ctx.translate(r.uniform(-6, 6), 0)
        ctx.scale(-1, ws['stretch'])
        if ws['alpha'] < 0.99:
            ctx.push_group()
            S.draw_woman(ctx, tp, ws, wc)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(1.0 if (ip // 2) % 3 else 0.0) if ws['alpha'] > 0.5 else ctx.paint_with_alpha(0.0 if (ip // 2) % 2 else 1.0)
        else:
            S.draw_woman(ctx, tp, ws, wc)
        ctx.restore()
    st = dict(S.STATES[i])
    st['phi'] = S.STATES[ip]['phi']
    s_, ox, _ = transform(cam, 1.0)
    st['x'] = (round(st['x'] * s_ + ox) - ox) / s_
    S.draw_man(ctx, st, mc)
    ln = S.LANT[i]
    hx, hy = S.man_hand_world(st)
    lx, ly = (hx + 30 * math.sin(ln['psi']), hy + 30 * math.cos(ln['psi'])) if ln['held'] else (ln['x'], ln['y'])
    ctx.set_source_rgb(*c['lantern'])
    if ln['held']:
        ctx.set_line_width(UP * 0.9)
        ctx.move_to(hx, hy)
        ctx.line_to(lx, ly - 12)
        ctx.stroke()
    ctx.rectangle(lx - 11, ly - 15, 22, 30)
    ctx.fill()
    f = S.lantern_f(t, i)
    ctx.set_source_rgb(*[v * (0.2 + 0.8 * min(1.0, f)) for v in COL['glass']])
    ctx.rectangle(lx - 6, ly - 9, 12, 18)
    ctx.fill()
    if ws['eyes'] > 0 and tp < 24.45:
        ctx.set_source_rgb(*P(255, 40, 20))
        for ex in (-3.0, 7.0):
            x, y = S.woman_to_world(tp, ex, -265)
            ctx.rectangle(x - UP * 0.6, y - UP * 0.6, UP * 1.2, UP * 1.2)
        ctx.fill()
    u = tp - 24.45
    if 0 <= u <= 2.0:
        for k, (px, py, vx, vy, r0, ember) in enumerate(S.PARTS[::3]):
            wx, wy = S.woman_to_world(24.45, px, py)
            x, y = wx + vx * u * 1.5, wy + vy * u * 1.4 - 30 * u * u
            if (k + int(u * 10)) % 4 == 0 and u > 1.0:
                continue
            ctx.set_source_rgb(*(P(255, 120, 70) if ember or k % 3 == 0 else tint(P(170, 180, 210), red, 0.6)))
            ctx.rectangle(x, y, UP * 1.0, UP * 1.0)
            ctx.fill()
    apply(ctx, cam, 1.4)
    S.draw_framing(ctx, tp, c['frame'])
    SURF.flush()
    img = np.frombuffer(SURF.get_data(), np.uint8).reshape(LH, LW, 4)[..., 2::-1].astype(np.float32)
    top = to_low(cam, 0.8, 0, 745)[1]
    bot = to_low(cam, 1.0, 0, S.G0)[1]
    yq = np.arange(LH, dtype=np.float32)[:, None]
    prof = np.exp(-((yq - (top + bot) / 2 - 2) / max(3.0, (bot - top) * 0.55)) ** 2) * 0.2 * (1 - 0.8 * S.reveal(t))
    q = np.take(MIST, (np.arange(LW) + int(t * 4)) % 512, axis=1)
    q = cv2.resize(q, (LW, LH), interpolation=cv2.INTER_LINEAR)
    img += (prof * q)[..., None] * np.array(tint(P(120, 140, 170), red, 0.6), np.float32) * 255
    yy, xx = np.mgrid[0:LH, 0:LW].astype(np.float32)
    f = min(1.0, S.lantern_f(t, i))
    if f > 0.05:
        gx, gy_, s = to_low(cam, 1.0, lx, ly)
        d = np.sqrt((xx - gx) ** 2 + (yy - gy_) ** 2) / (120 * s)
        gl = np.clip(1 - d, 0, 1) ** 2 * f
        img = img * (1 + 1.1 * gl)[..., None] + (gl ** 3 * 70)[..., None] * np.array([1.0, 0.75, 0.35], np.float32)
    rv = S.reveal(t)
    if rv > 0:
        bx, by, s = to_low(cam, 1.0, S.WOMAN_X, S.G0 - 55)
        d = np.sqrt(((xx - bx) / (230 * s)) ** 2 + ((yy - by) / (170 * s)) ** 2)
        img += (np.clip(1 - d, 0, 1) ** 2 * 0.7 * rv)[..., None] * np.array(P(255, 120, 70), np.float32) * 255
    return img


# ------------------------------------------------------------------ text box and title (640x360 grid, 3x pixels)
def pixel_text(txt, font, size, thr=0.45):
    a = C.text_mask(txt, font, size)
    return (a > thr).astype(np.float32)


def text_box(txt):
    m = pixel_text(txt, C.F_CAIRO_B, 17)
    h, w = m.shape
    bw, bh = w + 22, h + 14
    box = np.zeros((bh, bw, 3), np.float32)
    al = np.ones((bh, bw), np.float32)
    box[:] = (255, 255, 255)
    box[1:-1, 1:-1] = (0, 0, 0)
    box[2:-2, 2:-2] = (16, 20, 48)
    return dict(box=box, a=al, txt=m, ox=11, oy=7)


BOXES = [text_box(c) for c in C.CAPTIONS]
TITLE_M = pixel_text(C.TITLE, C.F_LALEZAR, 46, 0.5)
BRAND_M = pixel_text(C.BRAND, C.F_CAIRO_B, 17)


def outline(m, r=1):
    return cv2.dilate(m, np.ones((2 * r + 1, 2 * r + 1), np.float32))


def put(grid, m, x, y, col, alpha=1.0):
    h, w = m.shape
    gh, gw = grid.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(gw, x + w), min(gh, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    a = m[y0 - y:y1 - y, x0 - x:x1 - x, None] * alpha
    grid[y0:y1, x0:x1] = grid[y0:y1, x0:x1] * (1 - a) + np.array(col, np.float32) * a


def typed(k, t):
    t0, t1 = C.CAP_TIMES[k]
    n = BOXES[k]['txt'].shape[1]
    return t0, t1, min(1.0, (t - t0) * 300 / max(n, 1))


_tear = np.random.RandomState(77)


def render(i):
    t = i / C.FPS
    cam = S.camera(t, i)
    red = S.keyed(t, [(21.85, 0.0), (22.3, 1.0)])
    img = scene(t, i, cam, red)
    if 21.88 <= t < 21.96:
        img[:] = 255
    q = quantize(img)
    if 23.38 <= t < 23.62:
        r = np.random.RandomState(i)
        for _ in range(6):
            y0, hh = r.randint(0, LH - 10), r.randint(2, 12)
            q[y0:y0 + hh] = np.roll(q[y0:y0 + hh], r.randint(-30, 30), 1)
        if int((t - 23.38) * C.FPS) in (1, 4):
            q = 255 - q
    g = sm(t / 0.6) * (1 - sm((t - 29.3) / 0.7)) * S.keyed(t, [(25.8, 1.0), (26.6, 0.7)])
    g = math.floor(g * 4 + 0.5) / 4
    if g < 1:
        q = q * g
    grid = cv2.resize(q, (640, 360), interpolation=cv2.INTER_NEAREST)
    for k in range(4):
        t0, t1, rv = typed(k, t)
        if t0 <= t <= t1:
            B = BOXES[k]
            bh, bw = B['box'].shape[:2]
            x, y = 320 - bw // 2, 8
            put(grid, B['a'], x, y, (0, 0, 0), 1.0)
            grid[y:y + bh, x:x + bw] = B['box']
            m = B['txt'].copy()
            w = m.shape[1]
            m[:, :int(w * (1 - rv))] = 0
            put(grid, m, x + B['ox'], y + B['oy'], (255, 255, 255))
    if t >= 27.6:
        u = t - 27.6
        vis = 1.0 if (u > 0.5 or int(u * 12) % 2 == 0) else 0.0
        fade = 1 - sm((t - 29.3) / 0.7)
        if vis * fade > 0:
            h, w = TITLE_M.shape
            x, y = 320 - w // 2, 150 - h // 2
            put(grid, outline(TITLE_M, 2), x + 3, y + 3, (0, 0, 0), fade)
            put(grid, outline(TITLE_M, 2), x, y, (60, 6, 12), fade)
            put(grid, TITLE_M, x, y, (230, 30, 26), fade)
            put(grid, TITLE_M[:max(1, h // 3)], x, y, (255, 120, 70), fade * 0.0)
        if u > 0.8:
            h, w = BRAND_M.shape
            put(grid, outline(BRAND_M, 1), 320 - w // 2, 215, (0, 0, 0), fade)
            put(grid, BRAND_M, 320 - w // 2, 215, (255, 255, 255), fade)
    out = cv2.resize(grid.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)
    out[2::3] = (out[2::3].astype(np.uint16) * 7 // 8).astype(np.uint8)
    return out


# ------------------------------------------------------------------ chiptune
NOTE_I = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def hz(n):
    k, acc = 1, 0
    if n[1] == '#':
        k, acc = 2, 1
    elif n[1] == 'b':
        k, acc = 2, -1
    return 440.0 * 2 ** ((12 * (int(n[k:]) + 1) + NOTE_I[n[0]] + acc - 69) / 12)


def env(n, a=0.004, d=0.08, s=0.6, r=0.05):
    e = np.full(n, s, np.float64)
    na, nd, nr = A.N(a), A.N(d), A.N(r)
    e[:na] = np.linspace(0, 1, na)
    e[na:na + nd] = np.linspace(1, s, len(e[na:na + nd]))
    if nr < n:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def pulse(f, dur, duty=0.25, vib=0.0, sweep=None):
    n = A.N(dur)
    t = np.arange(n) / A.SR
    fr = np.full(n, float(f))
    if sweep is not None:
        fr = f * (sweep / f) ** (t / dur)
    if vib:
        fr = fr * (1 + vib * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.15, 0, 1))
    ph = np.cumsum(fr) / A.SR
    return np.where(np.mod(ph, 1.0) < duty, 1.0, -1.0)


def tri(f, dur):
    ph = np.mod(np.arange(A.N(dur)) * f / A.SR, 1.0)
    return 4 * np.abs(ph - 0.5) - 1


def noise(dur, rate=8000, seed=0):
    n = A.N(dur)
    hold = max(1, int(A.SR / rate))
    v = A.R(seed).choice([-1.0, 1.0], n // hold + 2)
    return np.repeat(v, hold)[:n]


def chiptune():
    D = C.DUR
    buf = np.zeros((A.N(D) + A.N(4), 2))

    def add(x, t, g, pan=0.0):
        A.place(buf, x, t, g, pan)
    eighth = 60 / 96 / 2
    bass = ['D2', 'D2', 'A1', 'A1', 'Bb1', 'Bb1', 'A1', 'A1']
    arps = [['D4', 'F4', 'A4', 'F4'], ['D4', 'F4', 'A4', 'F4'], ['D4', 'G4', 'Bb4', 'G4'], ['C#4', 'E4', 'A4', 'E4']]
    t, k = 0.2, 0
    while t < 11.2:
        n = bass[k % 8]
        add(tri(hz(n), eighth * 0.9) * env(A.N(eighth * 0.9), d=0.05, s=0.8), t, 0.13)
        bar = (k // 8) % 4
        add(pulse(hz(arps[bar][k % 4]), eighth * 0.8, 0.25) * env(A.N(eighth * 0.8), d=0.1, s=0.3), t, 0.045, 0.3)
        t, k = t + eighth, k + 1
    add(tri(hz('D2'), 5.0) * env(A.N(5.0), d=0.3, s=0.7, r=0.8), 11.3, 0.13)
    for tt, n, d in [(11.6, 'A5', 0.6), (12.2, 'G#5', 0.3), (12.5, 'A5', 0.3), (12.8, 'C6', 0.8), (13.6, 'B5', 0.3),
                     (13.9, 'A5', 0.4), (14.3, 'F5', 0.9), (15.2, 'E5', 0.8)]:
        x = pulse(hz(n), d, 0.125, vib=0.012) * env(A.N(d), d=0.2, s=0.7, r=0.15)
        add(x, tt, 0.10, -0.2)
        add(x, tt + 0.25, 0.045, 0.4)
        add(x, tt + 0.5, 0.02, -0.4)
    hb, bpm = 16.5, 70.0
    while hb < 21.8:
        for off, g in ((0.0, 0.34), (0.22, 0.22)):
            add(tri(hz('D2'), 0.12) * env(A.N(0.12), d=0.05, s=0.3, r=0.04), hb + off, g)
        bpm = 70 + (124 - 70) * (hb - 16.5) / 5.3
        hb += 60 / bpm
    base = 62
    t, j = 16.6, 0
    while t < 21.8:
        step = int((t - 16.6) / 0.6)
        notes = [base + step, base + step + 3, base + step + 6, base + step + 9]
        f = 440 * 2 ** ((notes[j % 4] - 69) / 12)
        add(pulse(f, 0.11, 0.5) * env(A.N(0.11), d=0.05, s=0.4), t, 0.03 + 0.07 * (t - 16.6) / 5.2, 0.25)
        t, j = t + 0.125, j + 1
    t = 19.0
    while t < 21.8:
        add(noise(0.03, 12000, int(t * 100)) * env(A.N(0.03), d=0.02, s=0.1, r=0.01), t, 0.05, 0.4)
        t += 0.125
    add(noise(0.7, 6000, 5) * env(A.N(0.7), a=0.002, d=0.5, s=0.0, r=0.1), 21.85, 0.9)
    for n in ('D3', 'Eb3', 'A3', 'D4', 'G#4'):
        add(pulse(hz(n), 0.8, 0.5) * env(A.N(0.8), d=0.6, s=0.1, r=0.1), 21.85, 0.12)
    add(pulse(1200, 0.8, 0.5, sweep=80) * env(A.N(0.8), d=0.7, s=0.1), 21.9, 0.2)
    t, j = 22.4, 0
    dim = ['C#5', 'E5', 'G5', 'Bb5']
    while t < 25.4:
        add(pulse(hz(dim[j % 4] if (j // 4) % 2 == 0 else dim[3 - j % 4]), 0.06, 0.25) * env(A.N(0.06), d=0.03, s=0.4), t, 0.06, 0.2)
        if j % 2 == 0:
            add(tri(hz('D2' if (j // 2) % 2 == 0 else 'Ab2'), 0.11) * env(A.N(0.11), d=0.05, s=0.6), t, 0.17)
        t, j = t + 0.0625, j + 1
    add(noise(0.25, 20000, 9) * env(A.N(0.25), d=0.2, s=0.2), 23.4, 0.25)
    if S.LANT_HIT:
        add(noise(0.08, 16000, 3) * env(A.N(0.08), d=0.06, s=0.0), S.LANT_HIT, 0.3)
        add(pulse(2093, 0.15, 0.125) * env(A.N(0.15), d=0.12, s=0.0), S.LANT_HIT, 0.08)
    add(pulse(800, 0.6, 0.5, sweep=50) * env(A.N(0.6), d=0.5, s=0.2), 25.75, 0.1)
    for tt, n, d in [(25.9, 'A5', 0.6), (26.6, 'G#5', 0.3), (27.0, 'A5', 0.3), (27.35, 'F5', 0.6)]:
        x = pulse(hz(n), d, 0.125, vib=0.012) * env(A.N(d), d=0.2, s=0.6, r=0.15)
        add(x, tt, 0.06, -0.2)
        add(x, tt + 0.3, 0.03, 0.4)
    for k, n in enumerate(['D5', 'A4', 'F4', 'D4']):
        add(pulse(hz(n), 0.24, 0.25) * env(A.N(0.24), d=0.1, s=0.5), 27.6 + k * 0.25, 0.12)
    add(tri(hz('D2'), 1.6) * env(A.N(1.6), d=0.3, s=0.7, r=0.6), 28.6, 0.35)
    add(pulse(hz('D3'), 1.6, 0.5) * env(A.N(1.6), d=0.5, s=0.3, r=0.6), 28.6, 0.06)
    for i in range(1, C.NF):
        s0, s1 = S.STATES[i - 1], S.STATES[i]
        if abs(s1['v']) > 3 and math.floor((s1['phi'] - math.pi / 2) / math.pi) > math.floor((s0['phi'] - math.pi / 2) / math.pi):
            add(noise(0.035, 3000 if s1['run'] else 2200, i) * env(A.N(0.035), d=0.025, s=0.0, r=0.01), s1['t'], 0.16 if s1['run'] else 0.09, -0.2)
    for k in range(4):
        t0, t1 = C.CAP_TIMES[k]
        n = BOXES[k]['txt'].shape[1]
        dur = n / 300
        tt = t0
        while tt < t0 + dur:
            add(pulse(880 * (1 + 0.1 * ((int(tt * 30) % 3) - 1)), 0.025, 0.5) * env(A.N(0.025), d=0.02, s=0.0), tt, 0.035, 0.0)
            tt += 0.055
    x = buf[:A.N(D)]
    x = A.lp(x, 9000)
    x = x + A.reverb(x, wet=0.15, rt=0.9)[:A.N(D)] * 0.5
    tl = A.tt(D)
    x = x * (np.clip(tl / 0.3, 0, 1) * (1 - np.clip((tl - 29.2) / 0.8, 0, 1)))[:, None]
    return A.master(x, 0.89, 1.05)


if __name__ == '__main__':
    C.run(render, chiptune)
