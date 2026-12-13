#!/usr/bin/env python3
"""«عيشة قنديشة» as a motion comic.

Two comic pages fill up panel by panel; the panel being read is animated (15 drawings per second) while the
earlier ones stay printed. Flat colours, heavy black outlines, halftone skies, caption boxes, a whisper balloon
and sound-effect lettering. The story beats come from silhouette/kandicha.py, re-framed for each panel.

    python3 -I styles/comic.py test OUT.jpg 2 9 13 17 20.5 22.8 26 29
    python3 -I styles/comic.py render OUT.mp4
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
DRAW_FPS = 15
PS = 1.7          # pages are drawn 1.7x larger so the camera can push into a panel and stay sharp
PAPER = (0.95, 0.93, 0.86)
YELLOW, BLACK = (0.99, 0.88, 0.33), (0.0, 0.0, 0.0)


def sm(x):
    return S.sm(x)


def tint(c, r, k=1.0):
    r = r * k
    if r <= 0:
        return tuple(c)
    rc = (min(1.0, c[0] * 0.9 + 0.12), c[1] * 0.3, c[2] * 0.28)
    return tuple(a + (b - a) * r for a, b in zip(c, rc))


COL = dict(sky=(0.07, 0.11, 0.29), dots=(0.24, 0.42, 0.68), moon=(1.0, 0.96, 0.74), crater=(0.93, 0.85, 0.52),
           cloud=(0.30, 0.34, 0.56), far=(0.22, 0.22, 0.44), midh=(0.14, 0.16, 0.33), palm=(0.06, 0.21, 0.21),
           vill=(0.26, 0.22, 0.36), win=(1.0, 0.85, 0.35), river=(0.12, 0.31, 0.52), bank=(0.08, 0.16, 0.22),
           glint=(0.78, 0.90, 1.0), ground=(0.10, 0.10, 0.15), tree=(0.20, 0.13, 0.10), frame=(0.03, 0.03, 0.05),
           lantern=(0.15, 0.12, 0.10), glass=(1.0, 0.86, 0.36), bat=(0.02, 0.02, 0.04))
SKY_R, DOTS_R, MOON_R = (0.36, 0.02, 0.05), (0.98, 0.42, 0.10), (1.0, 0.30, 0.16)
MAN = dict(body=(0.66, 0.38, 0.16), sleeve=(0.66, 0.38, 0.16), sleeve_back=(0.52, 0.29, 0.12), hood=(0.55, 0.31, 0.13),
           fold=(0.45, 0.25, 0.10), face=(0.90, 0.70, 0.54), eye=(0.0, 0.0, 0.0), legs=(0.24, 0.17, 0.12))
WOMAN = dict(body=(0.97, 0.97, 0.99), haik=(0.97, 0.97, 0.99), fold=(0.68, 0.74, 0.86), skin=(0.94, 0.78, 0.64),
             hair=(0.05, 0.04, 0.08), legs=(0.44, 0.30, 0.18), hoof=(0.12, 0.10, 0.10), eye=(0.0, 0.0, 0.0))

M, G = 36, 20
PAGES = [
    dict(t0=0.0, t1=14.5, panels=[
        dict(rect=(M, M, W - M, 470), t0=0.0, t1=4.5, anim=(0.0, 4.5), cam=[(0.0, (950.0, 575.0, 1920.0)), (4.5, (1010.0, 575.0, 1780.0))],
             caption=0),
        dict(rect=(M, 470 + G, 640, H - M), t0=4.5, t1=8.0, anim=(4.5, 8.0), follow=(70.0, 770.0, 660.0)),
        dict(rect=(660, 470 + G, 1262, H - M), t0=8.0, t1=11.5, anim=(11.0, 14.5), cam=[(0.0, (1612.0, 745.0, 800.0)), (3.5, (1606.0, 740.0, 720.0))],
             balloon=11.6),
        dict(rect=(1282, 470 + G, W - M, H - M), t0=11.5, t1=14.5, anim=(12.4, 15.4), follow=(30.0, 660.0, 300.0), caption=1),
    ]),
    dict(t0=14.5, t1=30.0, panels=[
        dict(rect=(M, M, 1100, 520), t0=14.5, t1=19.3, anim=(16.4, 21.2), cam=[(0.0, (1430.0, 710.0, 1300.0)), (4.8, (1480.0, 725.0, 1120.0))],
             caption=2),
        dict(rect=(1120, M, W - M, 520), t0=19.3, t1=22.2, anim=(21.2, 23.3), cam=[(0.0, (1598.0, 862.0, 420.0)), (2.9, (1600.0, 865.0, 380.0))],
             sfx=('آآآه', 21.8, YELLOW, -9, 0.3, 0.24, 0.26)),
        dict(rect=(M, 540, 620, H - M), t0=22.2, t1=23.4, anim=(23.3, 24.42), cam=[(0.0, (1597.0, 645.0, 330.0)), (1.2, (1597.0, 645.0, 280.0))],
             sfx=('ششش', 23.45, (0.92, 0.10, 0.08), 7, 0.5, 0.86, 0.22), speed=True),
        dict(rect=(640, 540, W - M, H - M), t0=23.4, t1=27.6, anim=(23.95, 28.15),
             cam=[(0.0, (1330.0, 670.0, 1500.0)), (4.2, (1300.0, 660.0, 1650.0))], caption=3, cap_at=25.4,
             sfx=('طاخ', S.LANT_HIT or 24.55, (1.0, 1.0, 1.0), -4, 0, 0, 0.15)),
    ]),
]


def panel_time(P, t):
    """Output time -> story time inside panel P (linear, so a panel can play slower than life)."""
    u = (t - P['t0']) / (P['t1'] - P['t0'])
    return P['anim'][0] + (P['anim'][1] - P['anim'][0]) * min(1.0, max(0.0, u))


def panel_cam(P, t, ts, iq):
    if 'follow' in P:
        dx, cy, vw = P['follow']
        return S.STATES[iq]['x'] + dx, cy, vw
    lt = t - P['t0']
    return S.keyed(lt, P['cam'])


# ------------------------------------------------------------------ halftone and outlines
def halftone_field(pw, ph, spacing=11.0 * PS):
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    u, v = (xx + yy) / math.sqrt(2), (xx - yy) / math.sqrt(2)
    du, dv = np.mod(u, spacing) - spacing / 2, np.mod(v, spacing) - spacing / 2
    return np.sqrt(du * du + dv * dv) / (spacing / 2)


HT = {}


def sky_image(pw, ph, tr, red):
    """Flat night sky with halftone dots that grow towards the horizon and the moon."""
    key = (pw, ph)
    if key not in HT:
        HT[key] = halftone_field(pw, ph)
    d = HT[key]
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    s, ox, oy = tr(0.03)
    wy = (yy - oy) / s
    wx = (xx - ox) / s
    glow = np.clip((wy - 120) / 640.0, 0, 1) ** 1.6 * 0.85
    md = np.sqrt((wx - S.MOON[0]) ** 2 + (wy - S.MOON[1]) ** 2)
    glow = np.maximum(glow, np.clip(1 - (md - S.MOON[2]) / 330.0, 0, 1) ** 1.5 * 0.9)
    dots = d < np.sqrt(glow) * 1.05
    base = np.array(tint(COL['sky'], 0) if red <= 0 else S.mix3(COL['sky'], SKY_R, red), np.float32)
    dc = np.array(S.mix3(COL['dots'], DOTS_R, red), np.float32)
    img = np.empty((ph, pw, 3), np.float32)
    img[:] = base
    img[dots] = dc
    return img


def outlines(layer_bgra, thick=3):
    """Black lines wherever colour or coverage changes."""
    g = cv2.morphologyEx(layer_bgra, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    e = np.max(g, axis=2)
    e = cv2.threshold(e, 22, 255, cv2.THRESH_BINARY)[1]
    if thick > 2:
        e = cv2.dilate(e, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (thick - 1, thick - 1)))
    return cv2.GaussianBlur(e, (0, 0), 0.6).astype(np.float32) / 255


# ------------------------------------------------------------------ lettering
def lettering(txt, font, size, fill, outline=6, shadow=(0.0, 0.0, 0.0), sh_off=(5, 6), dots=0):
    a = C.text_mask(txt, font, size)
    if dots:
        h, w = a.shape
        pad = int(size * 0.55 * dots) + 6
        a2 = np.zeros((h, w + pad), np.float32)
        a2[:, pad:] = a
        for k in range(dots):
            cv2.circle(a2, (int(pad - size * 0.18 - k * size * 0.4), int(h * 0.72)), max(2, int(size * 0.08)), 1.0, -1, cv2.LINE_AA)
        a = a2
    m = outline + max(abs(sh_off[0]), abs(sh_off[1])) + 4
    a = np.pad(a, m)
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * outline + 1, 2 * outline + 1))
    ol = cv2.dilate(a, ker)
    sh = np.roll(np.roll(ol, sh_off[1], 0), sh_off[0], 1)
    rgb = np.zeros(a.shape + (3,), np.float32)
    alpha = np.clip(np.maximum(ol, sh), 0, 1)
    rgb[:] = np.array(shadow, np.float32)
    rgb = rgb * (sh * (1 - ol))[..., None] + np.array(BLACK, np.float32) * (ol * (1 - a))[..., None] + np.array(fill, np.float32) * a[..., None]
    return dict(rgb=rgb * 255, a=alpha)


def stamp(img, L, cx, cy, ang=0.0, scale=1.0, vis=1.0):
    h, w = L['a'].shape
    R = cv2.getRotationMatrix2D((w / 2, h / 2), ang, scale)
    R[0, 2] += cx - w / 2
    R[1, 2] += cy - h / 2
    Hh, Ww = img.shape[:2]
    rgb = cv2.warpAffine(L['rgb'], R, (Ww, Hh))
    a = cv2.warpAffine(L['a'], R, (Ww, Hh))[..., None] * vis
    img[:] = (img.astype(np.float32) * (1 - a) + rgb * a).astype(np.uint8)


def caption_box(txt, maxw):
    a, sz = K.fit_alpha(txt, C.F_LALEZAR, maxw - 40, int(40 * PS))
    h, w = a.shape
    bw, bh = w + 34, h + 18
    img = np.zeros((bh + 8, bw + 8, 3), np.float32)
    al = np.zeros((bh + 8, bw + 8), np.float32)
    cv2.rectangle(img, (6, 6), (bw + 7, bh + 7), (0, 0, 0), -1)
    cv2.rectangle(al, (6, 6), (bw + 7, bh + 7), 1.0, -1)
    cv2.rectangle(img, (0, 0), (bw, bh), (0, 0, 0), -1)
    cv2.rectangle(al, (0, 0), (bw, bh), 1.0, -1)
    cv2.rectangle(img, (3, 3), (bw - 3, bh - 3), tuple(c * 255 for c in YELLOW), -1)
    img[9:9 + h, 17:17 + w] = img[9:9 + h, 17:17 + w] * (1 - a[..., None])
    return dict(rgb=img, a=al)


def paste(img, L, x, y, vis=1.0):
    h, w = L['a'].shape
    Hh, Ww = img.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(Ww, x + w), min(Hh, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    a = L['a'][y0 - y:y1 - y, x0 - x:x1 - x, None] * vis
    reg = img[y0:y1, x0:x1].astype(np.float32)
    img[y0:y1, x0:x1] = (reg * (1 - a) + L['rgb'][y0 - y:y1 - y, x0 - x:x1 - x] * a).astype(np.uint8)


def balloon(img, x, y, tx, ty, vis):
    """Whisper balloon (wavy, dashed edge) centred at (x, y) with a tail to (tx, ty)."""
    if vis <= 0.01:
        return
    T = BALLOON_TXT
    h, w = T['a'].shape
    rw, rh = w * 0.62 + 30 * PS, h * 0.75 + 26 * PS
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, img.shape[1], img.shape[0])
    ctx = cairo.Context(surf)
    pts = []
    for k in range(64):
        a = k / 64 * TAU
        rr = 1 + 0.06 * math.sin(a * 9)
        pts.append((x + math.cos(a) * rw * rr, y + math.sin(a) * rh * rr))
    S.poly(ctx, pts)
    ctx.set_source_rgb(1, 1, 1)
    ctx.fill_preserve()
    ctx.set_source_rgb(0, 0, 0)
    ctx.set_line_width(3 * PS)
    ctx.set_dash([10 * PS, 7 * PS])
    ctx.stroke()
    ctx.set_dash([])
    ang = math.atan2(ty - y, tx - x)
    bx, by = x + math.cos(ang) * rw * 0.85, y + math.sin(ang) * rh * 0.85
    for k, s in enumerate((1.0, 0.65, 0.4)):
        u = 0.25 + 0.27 * k
        cx_, cy_ = bx + (tx - bx) * u, by + (ty - by) * u
        ctx.new_sub_path()
        ctx.arc(cx_, cy_, 11 * s * PS, 0, TAU)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill_preserve()
        ctx.set_source_rgb(0, 0, 0)
        ctx.set_line_width(2.5 * PS)
        ctx.stroke()
    L = C.bgra(surf)
    a = L[..., 3:4].astype(np.float32) / 255 * vis
    img[:] = (img.astype(np.float32) * (1 - a) + L[..., 2::-1].astype(np.float32) * vis).astype(np.uint8)
    paste(img, dict(rgb=np.zeros((h, w, 3), np.float32), a=T['a']), int(x - w / 2), int(y - h / 2), vis)


BALLOON_TXT = dict(a=None)
_b = C.text_mask('سعيد', C.F_LALEZAR, int(52 * PS))
_pad = int(64 * PS)
_bb = np.zeros((_b.shape[0], _b.shape[1] + _pad), np.float32)
_bb[:, _pad:] = _b
for _k in range(3):
    cv2.circle(_bb, (int(_pad - 12 * PS - _k * 17 * PS), int(_b.shape[0] * 0.75)), int(4 * PS), 1.0, -1, cv2.LINE_AA)
BALLOON_TXT['a'] = _bb
CAP_BOX = {}


def speed_lines(img, seed):
    h, w = img.shape[:2]
    r = np.random.RandomState(seed)
    cx, cy = w / 2, h / 2
    R = math.hypot(w, h) / 2
    pts = []
    for k in range(70):
        a = r.uniform(0, TAU)
        r0 = R * r.uniform(0.42, 0.6)
        da = r.uniform(0.006, 0.02)
        pts.append(np.int32([[cx + math.cos(a - da) * R * 1.1, cy + math.sin(a - da) * R * 1.1],
                             [cx + math.cos(a) * r0, cy + math.sin(a) * r0],
                             [cx + math.cos(a + da) * R * 1.1, cy + math.sin(a + da) * R * 1.1]]))
    cv2.fillPoly(img, pts, (0, 0, 0), cv2.LINE_AA)


# ------------------------------------------------------------------ one panel
def render_panel(P, t):
    x0, y0, x1, y1 = P['rect']
    pw, ph = int((x1 - x0) * PS), int((y1 - y0) * PS)
    ts = panel_time(P, t)
    ts = math.floor(ts * DRAW_FPS + 1e-6) / DRAW_FPS
    iq = min(int(round(ts * C.FPS)), C.NF - 1)
    cx, cy, vw = panel_cam(P, t, ts, iq)
    z = 1920.0 / vw
    s0 = pw / 1920.0
    red = S.keyed(ts, [(21.85, 0.0), (22.3, 1.0)])

    def tr(p):
        ecx, ecy = cx * p + 960 * (1 - p), cy * p + 540 * (1 - p)
        s = s0 * (1 + (z - 1) * p)
        return s, pw / 2 - ecx * s, ph / 2 - ecy * s

    def apply(ctx, p):
        s, ox, oy = tr(p)
        ctx.identity_matrix()
        ctx.translate(ox, oy)
        ctx.scale(s, s)
    c = {k: tint(v, red) for k, v in COL.items()}
    mc = {k: tint(v, red, 0.55) for k, v in MAN.items()}
    wc = {k: tint(v, red, 0.55) for k, v in WOMAN.items()}
    sky = sky_image(pw, ph, tr, red)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pw, ph)
    ctx = cairo.Context(surf)
    apply(ctx, 0.03)
    mx, my, mr = S.MOON
    ctx.set_source_rgb(*S.mix3(COL['moon'], MOON_R, red))
    ctx.new_sub_path()
    ctx.arc(mx, my, mr, 0, TAU)
    ctx.fill()
    rr = np.random.RandomState(4)
    ctx.set_source_rgb(*S.mix3(COL['crater'], (0.85, 0.2, 0.1), red))
    for _ in range(7):
        a, d, sz = rr.uniform(0, TAU), rr.uniform(0, 0.7) * mr, rr.uniform(0.08, 0.2) * mr
        ctx.new_sub_path()
        ctx.arc(mx + math.cos(a) * d, my + math.sin(a) * d, sz, 0, TAU)
        ctx.fill()
    apply(ctx, 0.08)
    for (x, y, sc, seed) in S.CLOUDS:
        r = np.random.RandomState(seed)
        xx, yy, w = x - 15 * ts, y + 30, 300 * sc
        ctx.move_to(xx - w / 2, yy)
        for k in range(5):
            xa, xb = xx - w / 2 + w * k / 5, xx - w / 2 + w * (k + 1) / 5
            hg = (26 + 30 * math.sin(math.pi * (k + 0.5) / 5)) * sc * r.uniform(0.8, 1.15)
            ctx.curve_to(xa, yy - hg, xb, yy - hg, xb, yy)
        ctx.close_path()
        ctx.set_source_rgb(*c['cloud'])
        ctx.fill()
    apply(ctx, 0.06)
    S.draw_bats(ctx, {'near': c['bat']}, ts)
    apply(ctx, 0.18)
    S.draw_ridge(ctx, S.FAR_X, S.FAR_Y, c['far'])
    apply(ctx, 0.45)
    S.draw_ridge(ctx, S.MID_X, S.MID_Y, c['midh'])
    ctx.set_source_rgb(*c['vill'])
    for x, w, h in S.HOUSES:
        yb = S.mid_y(x + w / 2) + 6
        ctx.rectangle(x, yb - h, w, h + 30)
    x, w, h = S.MINARET
    yb = S.mid_y(x) + 6
    ctx.rectangle(x, yb - h, w, h + 30)
    ctx.rectangle(x - 3, yb - h - 4, w + 6, 6)
    ctx.rectangle(x + 4, yb - h - 18, w - 8, 14)
    ctx.fill()
    ctx.set_source_rgb(*c['win'])
    for x, w, h in S.HOUSES[1::2]:
        yb = S.mid_y(x + w / 2) + 6
        ctx.rectangle(x + w * 0.35, yb - h * 0.62, 5, 6)
    ctx.fill()
    for (x, h, lean, seed) in S.PALMS:
        S.draw_palm(ctx, x, h, lean, seed, ts, c['palm'])
    apply(ctx, 0.8)
    S.draw_river(ctx, {'water_t': c['river'], 'water_b': c['river'], 'mid': c['bank']})
    apply(ctx, 1.0)
    S.draw_ground(ctx, {'near': c['ground']}, ts)
    S.draw_tree(ctx, {'near': c['tree']})
    ws = S.woman_state(ts)
    if ws['alpha'] > 0.02 and ts < 24.45:
        ctx.save()
        ctx.translate(S.WOMAN_X, S.gy(S.WOMAN_X))
        if ws['jitter']:
            r = np.random.RandomState(iq + 5)
            ctx.translate(r.uniform(-5, 5), r.uniform(-3, 3))
        ctx.scale(-1, ws['stretch'])
        ctx.push_group()
        S.draw_woman(ctx, ts, ws, wc)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(min(1.0, ws['alpha'] * 1.3))
        ctx.restore()
    st, ln = S.STATES[iq], S.LANT[iq]
    S.draw_man(ctx, st, mc)
    if ln['held']:
        ctx.set_source_rgb(*c['lantern'])
        ctx.set_line_width(2)
        ctx.move_to(ln['hx'], ln['hy'])
        ctx.line_to(ln['hx'] + 12 * math.sin(ln['psi']), ln['hy'] + 12 * math.cos(ln['psi']))
        ctx.stroke()
    f = S.lantern_f(ts, iq)
    ctx.save()
    ctx.translate(ln['x'], ln['y'])
    ctx.rotate(ln['rot'])
    ctx.set_source_rgb(*c['lantern'])
    S.poly(ctx, [(-7, -12), (7, -12), (0, -21)])
    ctx.fill()
    ctx.rectangle(-10, -12, 20, 3)
    ctx.rectangle(-10, 11, 20, 3)
    ctx.fill()
    S.poly(ctx, [(-7, 14), (7, 14), (0, 21)])
    ctx.fill()
    ctx.set_source_rgb(*[v * (0.25 + 0.75 * min(1.0, f)) for v in COL['glass']])
    ctx.rectangle(-8.5, -9, 17, 20)
    ctx.fill()
    ctx.restore()
    if ws['eyes'] > 0 and ts < 24.45:
        for ex in (-3.0, 7.0):
            ctx.save()
            ctx.translate(*S.woman_to_world(ts, ex, -265))
            ctx.set_source_rgb(1.0, 0.1, 0.05)
            ctx.new_sub_path()
            ctx.arc(0, 0, 4.5, 0, TAU)
            ctx.fill()
            ctx.set_source_rgb(1.0, 0.9, 0.5)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1.6, 0, TAU)
            ctx.fill()
            ctx.restore()
    u = ts - 24.45
    if 0 <= u <= 2.0:
        for k, (lx, ly, vx, vy, r0, ember) in enumerate(S.PARTS):
            wx, wy = S.woman_to_world(24.45, lx, ly)
            x, y = wx + vx * u * 1.5, wy + vy * u * 1.4 - 30 * u * u
            sz = r0 * (1.6 if not ember else 0.8) * max(0.0, 1 - u / 1.8)
            if sz < 0.4:
                continue
            ctx.set_source_rgb(*((1.0, 0.35, 0.1) if ember else S.mix3((0.25, 0.22, 0.3), (0.5, 0.05, 0.05), red)))
            ctx.new_sub_path()
            ctx.arc(x, y, sz, 0, TAU)
            ctx.fill()
    apply(ctx, 1.4)
    S.draw_framing(ctx, ts, c['frame'])
    surf.flush()
    L = np.frombuffer(surf.get_data(), np.uint8).reshape(ph, pw, 4)
    a = L[..., 3:4].astype(np.float32) / 255
    img = sky * 255 * (1 - a) + L[..., 2::-1].astype(np.float32)
    e = outlines(L, 5)
    img = img * (1 - e[..., None])
    lx, ly = ln['x'], ln['y']
    s, ox, oy = tr(1.0)
    gx, gy_ = lx * s + ox, ly * s + oy
    rg = 90 * s * 6 * (0.6 + 0.4 * min(1.0, f))
    if f > 0.05:
        yy, xx = np.ogrid[0:ph, 0:pw]
        dd = np.sqrt((xx - gx) ** 2 + (yy - gy_) ** 2) / max(rg, 1)
        lg = np.clip(1 - dd, 0, 1) ** 2 * 0.55 * min(1.0, f)
        img = img + lg[..., None] * np.array([255, 190, 80], np.float32)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if P.get('speed'):
        speed_lines(img, int(ts * DRAW_FPS))
    if 'balloon' in P and ts >= P['balloon']:
        hx, hy = S.woman_to_world(ts, 2, -263)
        bx, by = hx * s + ox, hy * s + oy
        balloon(img, int(pw * 0.30), int(ph * 0.20), bx - 18 * s, by, sm((ts - P['balloon']) / 0.3))
    if 'sfx' in P:
        txt, t_on, col, ang, fx, fy, fs = P['sfx']
        if ts >= t_on:
            key = (txt, P['rect'])
            if key not in CAP_BOX:
                CAP_BOX[key] = lettering(txt, C.F_LALEZAR, int(ph * fs), col, outline=int(7 * PS),
                                         shadow=(0.75, 0.05, 0.05) if col != (0.92, 0.10, 0.08) else (0, 0, 0), sh_off=(int(5 * PS), int(6 * PS)))
            u = (ts - t_on) / 0.25
            sc = 1.5 - 0.5 * sm(u)
            if txt == 'طاخ':
                lxx, lyy = S.LANT[iq]['x'] * s + ox, S.LANT[iq]['y'] * s + oy - 70 * PS
                stamp(img, CAP_BOX[key], lxx, lyy, ang, sc, sm(u) * (1 - sm((ts - t_on - 0.9) / 0.3)))
            else:
                stamp(img, CAP_BOX[key], pw * fx, ph * fy, ang, sc, min(1.0, u * 2))
    if 'caption' in P and ts >= P.get('cap_at', -1):
        k = P['caption']
        key = ('cap', k)
        if key not in CAP_BOX:
            CAP_BOX[key] = caption_box(C.CAPTIONS[k], min(pw - 60, int(1100 * PS)))
        B = CAP_BOX[key]
        vis = sm((ts - P.get('cap_at', P['anim'][0])) / 0.3) if 'cap_at' in P else 1.0
        paste(img, B, pw - B['a'].shape[1] - int(14 * PS), int(14 * PS), vis)
    return img


# ------------------------------------------------------------------ pages
HP, WP = int(H * PS), int(W * PS)


def page_bg():
    pg = np.empty((HP, WP, 3), np.uint8)
    pg[:] = np.array(PAPER) * 255
    n = K.pnoise(H // 2, W // 2, 2, 7) * 3
    pg = np.clip(pg.astype(np.float32) + cv2.resize(n, (WP, HP))[..., None], 0, 255).astype(np.uint8)
    return pg


PAGE_BG = page_bg()
FROZEN = {}


def compose_page(pi, t):
    page = PAGE_BG.copy()
    pg = PAGES[pi]
    for k, P in enumerate(pg['panels']):
        if t < P['t0']:
            continue
        x0, y0, x1, y1 = [int(v * PS) for v in P['rect']]
        if t >= P['t1']:
            key = (pi, k)
            if key not in FROZEN:
                FROZEN[key] = render_panel(P, P['t1'] - 1e-3)
            im = FROZEN[key]
        else:
            im = render_panel(P, t)
        pop = sm((t - P['t0']) / 0.22)
        im = im[:y1 - y0, :x1 - x0]
        x1, y1 = x0 + im.shape[1], y0 + im.shape[0]
        cv2.rectangle(page, (x0 + 15, y0 + 15), (x1 + 15, y1 + 15), (40, 36, 30), -1)
        if pop < 1:
            sc = 0.9 + 0.1 * pop
            Mx = cv2.getRotationMatrix2D(((x1 - x0) / 2, (y1 - y0) / 2), 0, sc)
            im = cv2.warpAffine(im, Mx, (x1 - x0, y1 - y0), borderValue=tuple(int(v * 255) for v in PAPER))
            page[y0:y1, x0:x1] = cv2.addWeighted(page[y0:y1, x0:x1], 1 - pop, im, pop, 0)
        else:
            page[y0:y1, x0:x1] = im
        cv2.rectangle(page, (x0, y0), (x1 - 1, y1 - 1), (0, 0, 0), 8)
    return page


FULL = (W / 2.0, H / 2.0, 1.0)


def panel_view(P):
    x0, y0, x1, y1 = P['rect']
    pw, ph = x1 - x0, y1 - y0
    z = max(1.0, min(1.7, 0.9 * W / pw, 0.9 * H / ph))
    cx = min(max((x0 + x1) / 2, W / (2 * z)), W - W / (2 * z))
    cy = min(max((y0 + y1) / 2, H / (2 * z)), H - H / (2 * z))
    return (cx, cy, z)


def cam_keys(pi):
    pg = PAGES[pi]
    views = [panel_view(P) for P in pg['panels']]
    keys = [(pg['t0'], FULL)] if pi else [(0.0, views[0])]
    if pi:
        keys += [(pg['t0'] + 0.55, FULL), (pg['t0'] + 1.0, views[0])]
    for k in range(1, len(views)):
        t0 = pg['panels'][k]['t0']
        keys += [(t0, views[k - 1]), (t0 + 0.45, views[k])]
    end = 14.5 if pi == 0 else 27.6
    keys += [(end - (0.6 if pi == 0 else 0.0), views[-1]), (end - (0.05 if pi == 0 else -0.4), FULL)]
    return keys


CAMS = [cam_keys(0), cam_keys(1)]


def view(pi, t):
    page = compose_page(pi, t)
    cx, cy, z = S.keyed(t, CAMS[pi])
    Mx = np.float32([[z / PS, 0, W / 2 - cx * z], [0, z / PS, H / 2 - cy * z]])
    return cv2.warpAffine(page, Mx, (W, H), flags=cv2.INTER_AREA if z < PS else cv2.INTER_LINEAR,
                          borderValue=tuple(int(v * 255) for v in PAPER))


TITLE_L = lettering(C.TITLE, C.F_LALEZAR, 200, YELLOW, outline=7, shadow=(0.78, 0.05, 0.05), sh_off=(9, 11))
BRAND_L = lettering(C.BRAND, C.F_LALEZAR, 70, (1.0, 1.0, 1.0), outline=6, shadow=(0, 0, 0), sh_off=(4, 5))
_cache = {'k': None, 'img': None}


def render(i):
    t = i / C.FPS
    k = int(math.floor(t * DRAW_FPS + 1e-6))
    if _cache['k'] == k:
        return _cache['img']
    tq = k / DRAW_FPS
    if tq < 14.5:
        img = view(0, tq)
    else:
        img = view(1, tq)
    if 14.5 <= tq < 15.0:
        u = sm((tq - 14.5) / 0.5)
        old = view(0, 14.49)
        off = int(u * W)
        frame = np.empty_like(img)
        frame[:, :W - off] = old[:, off:]
        frame[:, W - off:] = img[:, :off]
        if 0 < off < W:
            x = W - off
            frame[:, max(0, x - 30):x] = (frame[:, max(0, x - 30):x].astype(np.float32) * 0.55).astype(np.uint8)
        img = frame
    if tq >= 27.6:
        u = tq - 27.6
        img = cv2.convertScaleAbs(img, alpha=1 - 0.65 * sm(u / 0.4))
        img = img.copy()
        stamp(img, TITLE_L, W / 2, H * 0.43, -3, 1.6 - 0.6 * sm(u / 0.3), min(1.0, u / 0.15))
        stamp(img, BRAND_L, W / 2, H * 0.43 + 175, 0, 1.0, sm((u - 0.4) / 0.3))
    if tq < 0.3:
        img = cv2.convertScaleAbs(img, alpha=sm(tq / 0.3))
    if tq >= 29.3:
        img = cv2.convertScaleAbs(img, alpha=1 - sm((tq - 29.3) / 0.7))
    _cache['k'], _cache['img'] = k, img
    return img


# ------------------------------------------------------------------ sound
def out_time(pi, k, ts):
    P = PAGES[pi]['panels'][k]
    a0, a1 = P['anim']
    return P['t0'] + (ts - a0) / (a1 - a0) * (P['t1'] - P['t0'])


def soundtrack():
    D = C.DUR
    tl = A.tt(D)
    b = np.zeros((A.N(D) + A.N(8), 2))
    nature = np.interp(tl, [0, 19.9, 20.25, 30], [1, 1, 0, 0])[:, None]
    A.place(b, S.crickets(D, 61) * nature, 0, 1.0)
    A.place(b, S.river_sound(D, 62) * nature, 0, 0.7)
    A.place(b, A.wind(D, 63, 0.5) * np.interp(tl, [0, 20, 21, 30], [0.25, 0.25, 0.5, 0.45])[:, None], 0, 0.6)
    A.place(b, A.drone(D, 64, 46.25) * np.interp(tl, [0, 8, 14.5, 20.1, 20.5, 27.5, 30], [0.15, 0.25, 0.35, 0.55, 0.7, 0.6, 0.0])[:, None], 0, 0.7)
    for pi, pg in enumerate(PAGES):
        for k, P in enumerate(pg['panels']):
            slap = A.lp(A.white(0.12, 800 + 10 * pi + k), 2500) * A.expdec(0.12, 0.025)
            A.place(b, slap, P['t0'], 0.25, 0.0)
    for pi, k in ((0, 0), (0, 1)):
        P = PAGES[pi]['panels'][k]
        for i in range(int(P['anim'][0] * C.FPS) + 1, int(P['anim'][1] * C.FPS)):
            s0, s1 = S.STATES[i - 1], S.STATES[i]
            if abs(s1['v']) > 3 and math.floor((s1['phi'] - math.pi / 2) / math.pi) > math.floor((s0['phi'] - math.pi / 2) / math.pi):
                A.place(b, S.step_sound(500 + i, False), out_time(pi, k, s1['t']), 0.22, -0.3)
    A.place(b, S.ghost_call(2.2, 66), out_time(0, 2, 11.6), 0.95, 0.4)
    A.place(b, A.whoosh(0.6, 71, 300, 3000), 14.45, 0.45)
    A.place(b, A.heartbeat(5.0, 70, 124, 68), 14.6, 0.6)
    t_rev = out_time(1, 1, 21.85)
    A.place(b, A.reverse_swell(1.2, 69), t_rev - 1.15, 0.6)
    A.place(b, A.stinger(3.0, 70), t_rev, 1.0)
    A.place(b, A.whisper(1.4, 76), 22.2, 0.45)
    A.place(b, A.glitch(0.25, 71), out_time(1, 2, 23.4), 0.35)
    A.place(b, A.whoosh(0.8, 72, 150, 1500), 23.35, 0.5)
    A.place(b, S.clank(73), out_time(1, 3, S.LANT_HIT or 24.55), 0.5)
    for i in range(int(24.25 * C.FPS), int(26.0 * C.FPS)):
        s0, s1 = S.STATES[i - 1], S.STATES[i]
        if math.floor((s1['phi'] - math.pi / 2) / math.pi) > math.floor((s0['phi'] - math.pi / 2) / math.pi):
            A.place(b, S.step_sound(900 + i, True), out_time(1, 3, s1['t']), 0.42, -0.5)
    A.place(b, A.whoosh(1.4, 75, 300, 3000), out_time(1, 3, 24.4), 0.4)
    A.place(b, A.lantern_off(1.0, 77), out_time(1, 3, 25.75), 0.5)
    A.place(b, A.stinger(2.4, 78, screech=0.0, boom=1.0), 27.6, 0.7)
    x = b[:A.N(D)] * (np.clip(tl / 0.4, 0, 1) * (1 - np.clip((tl - 29.2) / 0.8, 0, 1)))[:, None]
    return A.master(x, 0.89, 1.15)


if __name__ == '__main__':
    C.run(render, soundtrack)
