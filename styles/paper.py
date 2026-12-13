#!/usr/bin/env python3
"""«عيشة قنديشة» as a cut-paper theatre (same story and timing as silhouette/kandicha.py).

Every element is a piece of coloured paper on its own layer: it casts a soft shadow on the layers behind it,
carries its own paper grain, and catches a little light on its cut edge. Poses are held for 1/12 s like
stop motion, the woman rises through the stage floor and leaves as paper scraps, and the captions hang
on paper signs. Same soundtrack as the silhouette version, plus the swish of the signs.

    python3 -I styles/paper.py test OUT.jpg 3 12 22.6 24
    python3 -I styles/paper.py render OUT.mp4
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
ANIM_FPS = 12


def sm(x):
    return S.sm(x)


def tint(c, r):
    """A paper of colour c under the red light of the horror moment (r = 0..1)."""
    if r <= 0:
        return tuple(c)
    rc = (min(1.0, c[0] * 0.92 + 0.07), c[1] * 0.36, c[2] * 0.34)
    return tuple(a + (b - a) * r for a, b in zip(c, rc))


def tint_d(d, r):
    return {k: tint(v, r) for k, v in d.items()}


SKY_N = [(0.050, 0.065, 0.150), (0.075, 0.105, 0.215), (0.115, 0.165, 0.285), (0.170, 0.250, 0.360)]
SKY_R = [(0.090, 0.012, 0.025), (0.200, 0.025, 0.035), (0.360, 0.050, 0.050), (0.560, 0.100, 0.070)]
MOON_N, MOON_R = ((0.97, 0.93, 0.80), (0.88, 0.83, 0.69)), ((0.94, 0.36, 0.25), (0.80, 0.26, 0.18))
STAR = (0.97, 0.92, 0.76)
COL = dict(cloud=(0.24, 0.30, 0.43), bat=(0.03, 0.03, 0.05), far=(0.12, 0.21, 0.29), midh=(0.085, 0.15, 0.20),
           palm=(0.05, 0.12, 0.12), vill=(0.13, 0.15, 0.21), river=(0.11, 0.24, 0.34), bank=(0.06, 0.11, 0.13),
           refl=(0.64, 0.72, 0.78), ground=(0.055, 0.075, 0.07), tree=(0.12, 0.08, 0.06), frame=(0.025, 0.04, 0.035),
           vellum=(0.84, 0.89, 0.95), lantern=(0.10, 0.08, 0.06))
MAN = dict(body=(0.47, 0.31, 0.17), sleeve=(0.47, 0.31, 0.17), sleeve_back=(0.36, 0.23, 0.13), hood=(0.40, 0.26, 0.14),
           fold=(0.33, 0.21, 0.11), face=(0.66, 0.48, 0.35), eye=(0.08, 0.05, 0.04), legs=(0.18, 0.13, 0.10),
           brad=(0.86, 0.70, 0.32))
WOMAN = dict(body=(0.94, 0.92, 0.86), haik=(0.94, 0.92, 0.86), fold=(0.79, 0.77, 0.71), skin=(0.80, 0.62, 0.48),
             hair=(0.07, 0.05, 0.07), legs=(0.33, 0.24, 0.17), hoof=(0.10, 0.08, 0.07), eye=(0.12, 0.07, 0.05))
CAP_PAPER, CAP_INK = (0.93, 0.87, 0.73), (0.22, 0.12, 0.07)
TITLE_PAPER, TITLE_INK = (0.60, 0.07, 0.06), (0.97, 0.91, 0.78)


# ------------------------------------------------------------------ paper textures (seamless, 128 = neutral)
def make_tex(seed, size=1024):
    r = np.random.RandomState(seed)
    n = K.pnoise(size, size, 1.2, seed) * 0.45 + K.pnoise(size, size, 6, seed + 1, big=260) * 0.8 \
        + K.pnoise(size, size, 40, seed + 2, big=700) * 0.6
    fib = np.zeros((size + 64, size + 64), np.float32)
    for _ in range(1400):
        x, y = r.uniform(0, size, 2)
        a, L, bend = r.uniform(0, TAU), r.uniform(6, 28), r.uniform(-0.8, 0.8)
        pts = [[x + 32 + math.cos(a + bend * u) * L * u, y + 32 + math.sin(a + bend * u) * L * u] for u in np.linspace(0, 1, 7)]
        cv2.polylines(fib, [np.int32(pts)], False, float(r.choice([-1, 1]) * r.uniform(4, 11)), 1, cv2.LINE_AA)
    fib = fib[32:32 + size, 32:32 + size]
    return np.ascontiguousarray(np.clip(128 + n * 5.5 + fib, 0, 255).astype(np.uint8))


TEX = [make_tex(s) for s in (11, 12, 13)]
TEXOFF = [(0, 0), (371, 113), (617, 829), (241, 503), (903, 61), (55, 707)]
SURF, CTX = C.new_surface()


def comp_layer(img, draw, cam, p, k, uq, sk=0.5, sd=1.0, tk=1.0, ek=0.17, jit=0.5):
    """Draw one paper layer (world coordinates of parallax p) and lay it on img with its shadow."""
    C.clear(CTX)
    S.apply_layer(CTX, cam, p)
    r = np.random.RandomState(uq * 131 + k)
    CTX.translate(*(r.uniform(-jit, jit, 2)))
    draw(CTX)
    L = C.bgra(SURF)
    ecx, ecy, ez = S.layer_params(cam, p)
    shadow = None
    if sk > 0:
        q = cv2.resize(np.ascontiguousarray(L[..., 3]), (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        M = np.float32([[1, 0, 7 * ez * sd / 4], [0, 1, 9 * ez * sd / 4]])
        q = cv2.GaussianBlur(cv2.warpAffine(q, M, (W // 4, H // 4)), (0, 0), 1.4 * ez * sd)
        shadow = np.ascontiguousarray(cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR))
    ox, oy = TEXOFF[k % len(TEXOFF)]
    e = max(1, min(3, int(round(1.3 * ez))))
    C.paper_layer(img, L, shadow, sk, TEX[k % 3], 1.0 / ez, ecx - 960 / ez + ox, ecy - 540 / ez + oy, tk, ek, e, e)


# ------------------------------------------------------------------ additive light
_yy, _xx = np.mgrid[0:256, 0:256].astype(np.float32)
_d = np.sqrt((_xx - 127.5) ** 2 + (_yy - 127.5) ** 2) / 127.5
GLOW = np.clip(np.exp(-(_d * 3.2) ** 2) * 0.55 + np.exp(-(_d * 9.0) ** 2) * 0.45, 0, 1).astype(np.float32)
GLOW[_d > 1] = 0


def add_glow(img, x, y, r, col, a, sy=1.0):
    rx, ry = int(r), int(r * sy)
    if a <= 0.003 or rx < 2 or ry < 2:
        return
    x0, y0 = int(x) - rx, int(y) - ry
    bx0, by0, bx1, by1 = max(0, x0), max(0, y0), min(W, x0 + 2 * rx), min(H, y0 + 2 * ry)
    if bx1 <= bx0 or by1 <= by0:
        return
    g = cv2.resize(GLOW, (2 * rx, 2 * ry), interpolation=cv2.INTER_LINEAR)[by0 - y0:by1 - y0, bx0 - x0:bx1 - x0]
    add = (g[..., None] * (np.array(col, np.float32) * 255 * a)).astype(np.uint8)
    img[by0:by1, bx0:bx1] = cv2.add(img[by0:by1, bx0:bx1], add)


# ------------------------------------------------------------------ the sky, moon and stars: built once (night and red)
SKY_X0, SKY_Y0, SKY_W, SKY_H = -230, -170, 2380, 1440


def star_path(ctx, x, y, r, rot):
    pts = []
    for k in range(10):
        a = rot + k * math.pi / 5 - math.pi / 2
        rr = r if k % 2 == 0 else r * 0.42
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    S.poly(ctx, pts)


def build_sky(red):
    bands = SKY_R if red else SKY_N
    moon, crater = MOON_R if red else MOON_N
    img = np.empty((SKY_H, SKY_W, 3), np.uint8)
    img[:] = np.array(bands[3]) * 255
    surf, ctx = C.new_surface(SKY_W, SKY_H)

    def put(draw, k, sk=0.45):
        C.clear(ctx)
        ctx.identity_matrix()
        ctx.translate(-SKY_X0, -SKY_Y0)
        draw(ctx)
        L = C.bgra(surf)
        q = cv2.resize(np.ascontiguousarray(L[..., 3]), (SKY_W // 4, SKY_H // 4), interpolation=cv2.INTER_AREA)
        q = cv2.GaussianBlur(cv2.warpAffine(q, np.float32([[1, 0, 1.5], [0, 1, 2.0]]), (SKY_W // 4, SKY_H // 4)), (0, 0), 1.3)
        sh = np.ascontiguousarray(cv2.resize(q, (SKY_W, SKY_H), interpolation=cv2.INTER_LINEAR))
        ox, oy = TEXOFF[k]
        C.paper_layer(img, L, sh, sk, TEX[k % 3], 1.0, SKY_X0 + ox, SKY_Y0 + oy, 0.8, 0.18, 2, 2)

    for k, base in ((2, 470), (1, 300), (0, 140)):
        def band(c, k=k, base=base):
            c.move_to(-600, -600)
            for x in range(-600, 2600, 16):
                c.line_to(x, base + 17 * math.sin(x * 0.0045 + k * 1.7) + 7 * math.sin(x * 0.013 + k))
            c.line_to(2600, -600)
            c.close_path()
            c.set_source_rgb(*bands[k])
            c.fill()
        put(band, k)
    mx, my, mr = S.MOON
    halo = np.zeros((SKY_H, SKY_W, 3), np.uint8)
    hx, hy = int(mx - SKY_X0), int(my - SKY_Y0)
    g = cv2.resize(GLOW, (int(mr * 7), int(mr * 7)))
    hh = g.shape[0] // 2
    halo[hy - hh:hy - hh + g.shape[0], hx - hh:hx - hh + g.shape[1]] = (g[..., None] * np.array(moon) * 255 * 0.42).astype(np.uint8)
    img = cv2.add(img, halo)
    r = np.random.RandomState(9)

    def stars(c):
        c.set_source_rgb(*STAR)
        n = 0
        while n < 46:
            x, y = r.uniform(-200, 2350), r.uniform(-120, 600)
            if (x - mx) ** 2 + (y - my) ** 2 < 230 ** 2:
                continue
            star_path(c, x, y, r.uniform(3.5, 9.0), r.uniform(0, 1))
            c.fill()
            n += 1
    put(stars, 3, 0.35)

    def moon_disc(c):
        c.set_source_rgb(*moon)
        c.new_sub_path()
        c.arc(mx, my, mr, 0, TAU)
        c.fill()
        rr = np.random.RandomState(4)
        c.set_source_rgb(*crater)
        for _ in range(8):
            a, d, s = rr.uniform(0, TAU), rr.uniform(0, 0.7) * mr, rr.uniform(0.08, 0.2) * mr
            c.new_sub_path()
            c.arc(mx + math.cos(a) * d, my + math.sin(a) * d, s, 0, TAU)
            c.fill()
    put(moon_disc, 4, 0.5)
    return img


SKY = [build_sky(False), build_sky(True)]


def sky_layer(cam, red):
    ecx, ecy, ez = S.layer_params(cam, 0.03)
    src = SKY[0] if red <= 0 else (SKY[1] if red >= 1 else cv2.addWeighted(SKY[0], 1 - red, SKY[1], red, 0))
    M = np.float32([[ez, 0, (SKY_X0 - ecx) * ez + 960], [0, ez, (SKY_Y0 - ecy) * ez + 540]])
    return cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ------------------------------------------------------------------ paper pieces
def paper_cloud(ctx, x, y, s, seed, col):
    r = np.random.RandomState(seed)
    ctx.set_source_rgb(*col)
    w = 300 * s
    ctx.move_to(x - w / 2, y)
    n = 5
    for k in range(n):
        x0, x1 = x - w / 2 + w * k / n, x - w / 2 + w * (k + 1) / n
        hgt = (28 + 34 * math.sin(math.pi * (k + 0.5) / n)) * s * r.uniform(0.8, 1.15)
        ctx.curve_to(x0, y - hgt, x1, y - hgt, x1, y)
    ctx.close_path()
    ctx.fill()


def vellum(ctx, t, y0, amp, thick, col, a, seed):
    if a <= 0.003:
        return
    ctx.set_source_rgba(*col, a)
    xs = np.arange(-1400.0, 4400.0, 24.0)
    drift = t * (14 + 6 * seed)
    top = y0 + amp * np.sin((xs + drift) * 0.004 + seed) + 0.5 * amp * np.sin((xs + drift) * 0.011 + 2 * seed)
    bot = top + thick + 0.4 * amp * np.sin((xs - drift) * 0.007 + seed * 3)
    ctx.move_to(xs[0], top[0])
    for x, y in zip(xs[1:], top[1:]):
        ctx.line_to(x, y)
    for x, y in zip(xs[::-1], bot[::-1]):
        ctx.line_to(x, y)
    ctx.close_path()
    ctx.fill()


GLINTS = [(762, -18, 30), (774, 22, 44), (789, -30, 58), (806, 14, 80), (824, -42, 64), (843, 36, 96), (864, -8, 120)]


def reflection(ctx, cam, t, col):
    """Moon glints on the river: pointed slivers of pale paper, staggered and drifting."""
    ecx, ecy, ez = S.layer_params(cam, 0.8)
    sx = S.to_screen(cam, 0.03, S.MOON[0], S.MOON[1])[0]
    wx = (sx - 960) / ez + ecx
    ctx.set_source_rgb(*col)
    for k, (yy, dx, w) in enumerate(GLINTS):
        x = wx + dx * 1.6 + 10 * math.sin(t * 1.1 + k * 1.9)
        hh = 2.2 + 0.25 * k
        ctx.move_to(x - w / 2, yy)
        ctx.curve_to(x - w / 4, yy - hh, x + w / 4, yy - hh, x + w / 2, yy)
        ctx.curve_to(x + w / 4, yy + hh, x - w / 4, yy + hh, x - w / 2, yy)
        ctx.close_path()
        ctx.fill()


def ground_clip(ctx):
    ctx.move_to(S.WOMAN_X - 500, -1200)
    ctx.line_to(S.WOMAN_X + 500, -1200)
    for x in np.arange(S.WOMAN_X + 500, S.WOMAN_X - 501, -10.0):
        ctx.line_to(x, S.gy(x) + 2)
    ctx.close_path()
    ctx.clip()


def woman_rise(t):
    return 340 * (1 - sm((t - 11.3) / 1.4) ** 0.7) if t < 12.7 else 0.0


def draw_woman_layer(ctx, t, i, wc, ws):
    if 11.3 <= t < 24.45:
        ctx.save()
        ground_clip(ctx)
        ctx.translate(S.WOMAN_X, S.gy(S.WOMAN_X) + woman_rise(t))
        if ws['jitter']:
            r = np.random.RandomState(i + 5)
            ctx.translate(r.uniform(-5, 5), r.uniform(-3, 3))
        ctx.scale(-1, ws['stretch'])
        S.draw_woman(ctx, t, ws, wc)
        ctx.restore()
    u = t - 24.45
    if 0 <= u <= 2.2:
        for k, (lx, ly, vx, vy, r0, ember) in enumerate(S.PARTS):
            if ember:
                continue
            wx, wy = S.woman_to_world(24.45, lx, ly)
            x = wx + vx * u * 1.7 + 25 * math.sin(u * 2.5 + k)
            y = wy + vy * u * 1.4 - 45 * u * u
            s = r0 * 1.8 * max(0.0, 1 - u / 2.2)
            if s < 0.5:
                continue
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(k * 1.7 + u * (3 + k % 5))
            ctx.set_source_rgb(*(wc['hair'] if ly < -244 else wc['haik']))
            S.poly(ctx, [(-s, -s * 0.6), (s * 0.9, -s * 0.8), (s, s * 0.7), (-s * 0.7, s * 0.5)])
            ctx.fill()
            ctx.restore()


# ------------------------------------------------------------------ hanging paper signs for the text
def make_sign(lines, paper, ink, seed):
    """lines: [(text, font, size)]. Returns the sign as premultiplied RGB + alpha, with room for its shadow."""
    masks = [C.text_mask(t, f, s) for t, f, s in lines]
    tw = max(m.shape[1] for m in masks)
    gap = 14
    th = sum(m.shape[0] for m in masks) + gap * (len(masks) - 1)
    px, py, M = 58, 26, 30
    bw, bh = tw + 2 * px, th + 2 * py
    Wb, Hb = bw + 2 * M, bh + 2 * M
    surf, ctx = C.new_surface(Wb, Hb)
    r = np.random.RandomState(seed)
    pts = [(x, M + r.uniform(-1.6, 1.6)) for x in np.linspace(M, M + bw, 30)]
    pts += [(M + bw + r.uniform(-1.6, 1.6), y) for y in np.linspace(M, M + bh, 8)[1:]]
    pts += [(x, M + bh + r.uniform(-1.6, 1.6)) for x in np.linspace(M + bw, M, 30)[1:]]
    pts += [(M + r.uniform(-1.6, 1.6), y) for y in np.linspace(M + bh, M, 8)[1:-1]]
    S.poly(ctx, pts)
    ctx.set_source_rgb(*paper)
    ctx.fill()
    for xh in (M + 30, M + bw - 30):
        ctx.set_source_rgb(0.25, 0.2, 0.15)
        ctx.new_sub_path()
        ctx.arc(xh, M + 10, 4, 0, TAU)
        ctx.fill()
    L = C.bgra(surf)
    a = L[..., 3].astype(np.float32) / 255
    rgb = L[..., 2::-1].astype(np.float32)
    tex = TEX[1][:Hb, :Wb].astype(np.float32) if Hb <= 1024 else cv2.resize(TEX[1], (Wb, Hb)).astype(np.float32)
    if tex.shape[1] < Wb:
        tex = np.tile(tex, (1, Wb // tex.shape[1] + 1))[:, :Wb]
    rgb *= (1 + (tex[..., None] - 128) / 128)
    ta = np.zeros((Hb, Wb), np.float32)
    y = M + py
    for m in masks:
        x = M + px + (tw - m.shape[1]) // 2
        ta[y:y + m.shape[0], x:x + m.shape[1]] = np.maximum(ta[y:y + m.shape[0], x:x + m.shape[1]], m)
        y += m.shape[0] + gap
    ta *= 0.92 + 0.08 * (tex - 128) / 32
    ta = np.clip(ta, 0, 1) * a
    rgb = rgb * (1 - ta[..., None]) + np.array(ink, np.float32) * 255 * ta[..., None]
    return dict(img=np.dstack([rgb, a * 255]).astype(np.float32), w=Wb, h=Hb, bw=bw, bh=bh, M=M)


def comp_sign(img, B, cx, top, ang, vis=1.0):
    """Hang sign B from two threads, its top edge centred at (cx, top), swung by ang degrees."""
    piv = (B['w'] / 2.0, B['M'])
    R = cv2.getRotationMatrix2D(piv, ang, 1.0)
    R[0, 2] += cx - piv[0]
    R[1, 2] += top - piv[1]
    for xh in (B['M'] + 30, B['M'] + B['bw'] - 30):
        px_, py_ = R @ np.array([xh, B['M'] + 10, 1.0])
        cv2.line(img, (int(px_), -5), (int(px_), int(py_)), (40, 34, 28), 2, cv2.LINE_AA)
    corners = np.array([[0, 0, 1], [B['w'], 0, 1], [0, B['h'], 1], [B['w'], B['h'], 1]], np.float32) @ R.T
    x0, y0 = int(max(0, corners[:, 0].min())), int(max(0, corners[:, 1].min()))
    x1, y1 = int(min(W, corners[:, 0].max() + 30)), int(min(H, corners[:, 1].max() + 30))
    if x1 <= x0 or y1 <= y0:
        return
    R2 = R.copy()
    R2[0, 2] -= x0
    R2[1, 2] -= y0
    w = cv2.warpAffine(B['img'], R2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    a = w[..., 3] / 255 * vis
    sh = cv2.GaussianBlur(cv2.warpAffine(a, np.float32([[1, 0, 8], [0, 1, 11]]), (x1 - x0, y1 - y0)), (0, 0), 6)
    reg = img[y0:y1, x0:x1].astype(np.float32)
    reg *= (1 - 0.5 * sh)[..., None]
    reg = reg * (1 - a[..., None]) + w[..., :3] * vis
    img[y0:y1, x0:x1] = np.clip(reg + 0.5, 0, 255).astype(np.uint8)


CAP_SIGNS = [make_sign([(txt, C.F_CAIRO_M, 46)], CAP_PAPER, CAP_INK, 40 + k) for k, txt in enumerate(C.CAPTIONS)]
TITLE_SIGN = make_sign([(C.TITLE, C.F_CAIRO_B, 132), (C.BRAND, C.F_CAIRO_M, 40)], TITLE_PAPER, TITLE_INK, 50)


def sign_motion(t, t0, t1, rest, drop=0.45):
    if t < t0 or t > t1:
        return None
    u = (t - t0) / drop
    top = rest - (1 - sm(u)) * (rest + 260)
    v = (t - (t1 - 0.4)) / 0.4
    if v > 0:
        top -= sm(v) * (rest + 260)
    ang = 3.0 * math.exp(-2.6 * max(0.0, t - t0 - drop)) * math.sin(8.0 * (t - t0)) + 0.5 * math.sin(1.4 * t)
    return top, ang


# ------------------------------------------------------------------ frames
_cache = {'uq': None, 'img': None}


def render(i):
    t, iq = C.frame_time(i, ANIM_FPS)
    uq = int(round(t * ANIM_FPS))
    if _cache['uq'] == uq:
        return _cache['img']
    cam = S.camera(t, iq)
    red = S.keyed(t, [(21.85, 0.0), (22.3, 1.0)])
    rv = S.reveal(t)
    c = tint_d(COL, red)
    mc, wc = tint_d(MAN, 0.65 * red), tint_d(WOMAN, 0.65 * red)
    img = sky_layer(cam, red)
    k = iter(range(100))

    def clouds(ctx):
        for (x0, y0, s, seed) in S.CLOUDS:
            paper_cloud(ctx, x0 - 15 * t, y0 + 30, s, seed, c['cloud'])
    comp_layer(img, clouds, cam, 0.08, next(k), uq, sk=0.4)
    comp_layer(img, lambda ctx: S.draw_bats(ctx, {'near': c['bat']}, t), cam, 0.06, next(k), uq, sk=0.3)
    comp_layer(img, lambda ctx: S.draw_ridge(ctx, S.FAR_X, S.FAR_Y, c['far']), cam, 0.18, next(k), uq)

    def mid(ctx):
        S.draw_ridge(ctx, S.MID_X, S.MID_Y, c['midh'])
        S.draw_village(ctx, c['vill'], t)
        for (x, h, lean, seed) in S.PALMS:
            S.draw_palm(ctx, x, h, lean, seed, t, c['palm'])
    comp_layer(img, mid, cam, 0.45, next(k), uq)

    def river(ctx):
        S.draw_river(ctx, {'water_t': c['river'], 'water_b': c['river'], 'mid': c['bank']})
        reflection(ctx, cam, t, c['refl'])
    comp_layer(img, river, cam, 0.8, next(k), uq, sk=0.45)
    if rv > 0:
        bx, by, ez = S.to_screen(cam, 1.0, S.WOMAN_X - 6, S.G0 - 60)
        add_glow(img, bx, by, 300 * ez, S.mix3((0.95, 0.75, 0.6), (1.0, 0.35, 0.25), red), 0.65 * rv, 0.8)
    comp_layer(img, lambda ctx: vellum(ctx, t, 852, 9, 34, c['vellum'], 0.24 * (1 - 0.85 * rv), 1), cam, 0.9, next(k), uq,
               sk=0.12, ek=0.05)

    def ground(ctx):
        S.draw_ground(ctx, {'near': c['ground']}, t)
        S.draw_tree(ctx, {'near': c['tree']})
    comp_layer(img, ground, cam, 1.0, next(k), uq, sk=0.55)
    ws = S.woman_state(t)
    comp_layer(img, lambda ctx: draw_woman_layer(ctx, t, iq, wc, ws), cam, 1.0, next(k), uq, sk=0.55, jit=0.0)
    s, ln = S.STATES[iq], S.LANT[iq]
    f = S.lantern_f(t, iq)

    def man(ctx):
        S.draw_man(ctx, s, mc)
        if ln['held']:
            ctx.set_source_rgb(*c['lantern'])
            ctx.set_line_width(2.2)
            ctx.move_to(ln['hx'], ln['hy'])
            ctx.line_to(ln['hx'] + 12 * math.sin(ln['psi']), ln['hy'] + 12 * math.cos(ln['psi']))
            ctx.stroke()
        S.draw_lantern(ctx, ln['x'], ln['y'], ln['rot'], f, c['lantern'])
    comp_layer(img, man, cam, 1.0, next(k), uq, sk=0.55)
    comp_layer(img, lambda ctx: vellum(ctx, t, 905, 8, 30, c['vellum'], 0.17 * (1 - 0.9 * rv), 2), cam, 1.12, next(k), uq,
               sk=0.1, ek=0.05)
    comp_layer(img, lambda ctx: S.draw_framing(ctx, t, c['frame']), cam, 1.4, next(k), uq, sk=0.5, sd=1.4)
    lx, ly, ez = S.to_screen(cam, 1.0, ln['x'], ln['y'])
    add_glow(img, lx, ly, 280 * ez, S.WARM, 0.55 * f)
    gx, gyy, _ = S.to_screen(cam, 1.0, ln['x'], S.gy(ln['x']))
    add_glow(img, gx, gyy, 230 * ez, S.WARM, 0.25 * f, 0.22)
    if ws['eyes'] > 0 and t < 24.45:
        for ex in (-3.0, 7.0):
            wx, wy = S.woman_to_world(t, ex, -265)
            sx, sy, ez = S.to_screen(cam, 1.0, wx, wy)
            add_glow(img, sx, sy, 30 * ez, S.EYE, 0.95)
            cv2.circle(img, (int(sx), int(sy)), max(2, int(3 * ez)), (255, 120, 90), -1, cv2.LINE_AA)
    u = t - 24.45
    if 0 <= u <= 2.0:
        for (px, py, vx, vy, r0, ember) in S.PARTS:
            if ember:
                wx, wy = S.woman_to_world(24.45, px, py)
                sx, sy, ez = S.to_screen(cam, 1.0, wx + vx * u * 1.4, wy + vy * u * 1.6 - 20 * u * u)
                add_glow(img, sx, sy, 14 * ez, (1.0, 0.3, 0.1), max(0.0, 1 - u / 1.6))
    g = sm(t / 0.8) * S.keyed(t, [(25.8, 1.0), (26.6, 0.6)]) * (1 - sm((t - 29.3) / 0.7))
    if 23.38 <= t < 23.62:
        g *= 0.35 if uq % 2 else 1.25
    if t >= 21.88:
        fl = 0.35 * math.exp(-(t - 21.88) / 0.06) * 255
        if fl > 0.5:
            img = cv2.add(img, (fl, fl, fl, 0))
    if abs(g - 1) > 1e-3:
        img = cv2.convertScaleAbs(img, alpha=g)
    img = np.ascontiguousarray(img)
    rr = np.random.RandomState(uq * 31 + 7)
    K._lib.post_pass(W, H, img, S.VIG, S.GRAIN, 1024, 1024, int(rr.randint(1024)), int(rr.randint(1024)), 0.55)
    for B, (t0, t1) in zip(CAP_SIGNS, C.CAP_TIMES):
        m = sign_motion(t, t0, t1, 26)
        if m:
            comp_sign(img, B, W / 2, m[0], m[1])
    if t >= 27.6:
        m = sign_motion(t, 27.6, 31.0, 330, 0.55)
        fade = 1 - sm((t - 29.3) / 0.7)
        comp_sign(img, TITLE_SIGN, W / 2, m[0], m[1], fade)
    _cache['uq'], _cache['img'] = uq, img
    return img


def soundtrack():
    x = S.soundtrack()
    for k, (t0, t1) in enumerate(C.CAP_TIMES + [(27.6, 31.0)]):
        sw = A.hp(A.whoosh(0.6, 300 + k, 700, 5200)[:, 0], 600)
        A.place(x, sw, max(0.0, t0 - 0.05), 0.22, 0.0)
    return A.master(x, 0.89, 1.05)


if __name__ == '__main__':
    C.run(render, soundtrack)
