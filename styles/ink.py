#!/usr/bin/env python3
"""«عيشة قنديشة» as an ink and wash drawing on old paper (same story and timing as silhouette/kandicha.py).

The scene is drawn into a map of ink density and outlines; each frame is then "re-drawn" by hand at 12
drawings per second: outlines and hatching boil a little from drawing to drawing, washes pool at their edges,
light is bare paper, the horror floods the sky with red ink, and the captions are written in Ruqaa script.

    python3 -I styles/ink.py test OUT.jpg 0.5 3 12 18 22.6 25
    python3 -I styles/ink.py render OUT.mp4
"""
import ctypes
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
ANIM_FPS = 12
INK, WASH, RED_INK = (0.10, 0.08, 0.075), (0.56, 0.51, 0.46), (0.86, 0.22, 0.16)
TITLE_RED = (0.62, 0.07, 0.05)
LAB = dict(sky=10, moon=22, cloud=34, bat=46, far=58, midh=70, palm=82, vill=94, win=106, river=118, bank=130, glint=142,
           ground=154, tree=166, man_body=178, man_sb=184, man_hood=190, man_face=196, man_legs=202, man_fold=187,
           w_haik=214, w_fold=219, w_skin=224, w_hair=232, w_legs=238, w_hoof=244, lantern=250, glass=253, frame=5)
VAL = dict(sky_top=0.36, sky_hor=0.07, moon=0.0, cloud=0.15, bat=0.95, far=0.40, midh=0.58, palm=0.74, vill=0.62, win=0.0,
           river=0.30, bank=0.62, glint=0.0, ground=0.88, tree=0.93, man_body=0.76, man_sb=0.84, man_hood=0.84, man_face=0.40,
           man_legs=0.92, man_fold=0.95, w_haik=0.09, w_fold=0.42, w_skin=0.28, w_hair=0.97, w_legs=0.86, w_hoof=1.0,
           lantern=0.95, glass=0.0, frame=1.0)
TH = np.array([0.27, 0.50, 0.72], np.float32)


def enc(name, vname=None, red=0.0):
    """An element 'colour' for the density map: R = ink density, G = label (for outlines), B = red ink."""
    return (VAL[vname or name], LAB[name] / 255.0, red)


def sm(x):
    return S.sm(x)


# ------------------------------------------------------------------ paper, hatching
def make_paper(seed=3):
    base = np.array([0.935, 0.885, 0.765], np.float32)
    st = K.pnoise(H // 4, W // 4, 18, seed, big=500)
    st = cv2.resize(st, (W, H), interpolation=cv2.INTER_CUBIC)
    fine = K.pnoise(H, W, 1.0, seed + 1) * 0.6 + K.pnoise(H, W, 5, seed + 2, big=200) * 0.4
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = (xx + 0.5) / W * 2 - 1, (yy + 0.5) / H * 2 - 1
    edge = K.smv((np.maximum(np.abs(u), np.abs(v)) - 0.7) / 0.3)
    shade = 1 - 0.05 * np.clip(st, -2, 2) - 0.018 * fine - 0.16 * edge
    tone = np.stack([shade, shade * (1 - 0.02 * edge), shade * (1 - 0.06 * edge)], -1)
    return np.ascontiguousarray(np.clip(base * tone * 255, 0, 255).astype(np.uint8))


def make_hatch(angle, spacing, seed, w=2240, h=1420):
    img = np.zeros((h, w), np.uint8)
    r = np.random.RandomState(seed)
    diag = int(math.hypot(w, h)) // 2 + 20
    cx, cy = w / 2, h / 2
    off = -diag
    while off < diag:
        a = angle + r.uniform(-0.03, 0.03)
        dx, dy = math.cos(a), math.sin(a)
        nx, ny = -dy, dx
        s = -diag + r.uniform(0, 40)
        while s < diag:
            L = r.uniform(50, 220)
            x0, y0 = cx + nx * off + dx * s, cy + ny * off + dy * s
            x1, y1 = cx + nx * off + dx * (s + L), cy + ny * off + dy * (s + L)
            wob = r.uniform(-1.2, 1.2)
            cv2.line(img, (int((x0) * 16), int((y0) * 16)), (int((x1 + nx * wob) * 16), int((y1 + ny * wob) * 16)),
                     int(r.uniform(150, 255)), 1, cv2.LINE_AA, shift=4)
            s += L + (r.uniform(2, 14) if r.rand() < 0.5 else 0)
        off += spacing * r.uniform(0.8, 1.2)
    return np.ascontiguousarray(img)


PAPER = make_paper()
HATCH = [make_hatch(math.radians(-38), 8.5, 1), make_hatch(math.radians(52), 9.5, 2), make_hatch(math.radians(-8), 7.5, 3)]
HW, HH = HATCH[0].shape[1], HATCH[0].shape[0]
_lib = C.lib()
_U8 = np.ctypeslib.ndpointer(dtype=np.uint8, flags='C_CONTIGUOUS')
_F = np.ctypeslib.ndpointer(dtype=np.float32, flags='C_CONTIGUOUS')
_I = np.ctypeslib.ndpointer(dtype=np.int32, flags='C_CONTIGUOUS')
_lib.ink_compose.argtypes = [ctypes.c_int, ctypes.c_int, _U8, _U8, _U8, _U8, _U8, _U8, _U8, _U8, ctypes.c_int, _I, _I,
                             _U8, _U8, _F, _F, _F, _F, _F]
_lib.ink_compose.restype = None
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
GLOW = None


def radial(cx, cy, r, sy=1.0):
    """Soft disc mask (float32, full frame) — only the bounding box is computed."""
    m = np.zeros((H, W), np.float32)
    x0, x1 = int(max(0, cx - r)), int(min(W, cx + r + 1))
    y0, y1 = int(max(0, cy - r * sy)), int(min(H, cy + r * sy + 1))
    if x1 <= x0 or y1 <= y0:
        return m
    d = np.sqrt(((_xx[y0:y1, x0:x1] - cx) / r) ** 2 + ((_yy[y0:y1, x0:x1] - cy) / (r * sy)) ** 2)
    m[y0:y1, x0:x1] = np.clip(1 - d, 0, 1) ** 2
    return m


# ------------------------------------------------------------------ the density map
SURF, CTX = C.new_surface()


def ink_lantern(ctx, x, y, rot):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.set_source_rgb(*enc('lantern'))
    S.poly(ctx, [(-7, -12), (7, -12), (0, -21)])
    ctx.fill()
    ctx.rectangle(-10, -12, 20, 3)
    ctx.rectangle(-10, 11, 20, 3)
    ctx.fill()
    S.poly(ctx, [(-7, 14), (7, 14), (0, 21)])
    ctx.fill()
    ctx.set_source_rgb(*enc('glass'))
    ctx.rectangle(-8.5, -9, 17, 20)
    ctx.fill()
    ctx.set_source_rgb(*enc('lantern'))
    ctx.set_line_width(1.6)
    for xx in (-3, 3):
        ctx.move_to(xx, -9)
        ctx.line_to(xx, 11)
    ctx.stroke()
    ctx.restore()


def density(t, iq, cam, red):
    ctx = CTX
    ctx.identity_matrix()
    ctx.set_operator(cairo.OPERATOR_SOURCE)
    S.apply_layer(ctx, cam, 0.03)
    g = cairo.LinearGradient(0, -150, 0, 760)
    g.add_color_stop_rgb(0, VAL['sky_top'] + 0.22 * red, LAB['sky'] / 255, red)
    g.add_color_stop_rgb(1, VAL['sky_hor'] + 0.36 * red, LAB['sky'] / 255, red)
    ctx.set_source(g)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER)
    mx, my, mr = S.MOON
    ctx.set_source_rgb(0.52 * red, LAB['moon'] / 255, red)
    ctx.new_sub_path()
    ctx.arc(mx, my, mr, 0, TAU)
    ctx.fill()
    rr = np.random.RandomState(4)
    ctx.set_source_rgb(0.14 + 0.25 * red, LAB['moon'] / 255 + 0.02, red)
    for _ in range(7):
        a, d, s = rr.uniform(0, TAU), rr.uniform(0, 0.7) * mr, rr.uniform(0.08, 0.2) * mr
        ctx.new_sub_path()
        ctx.arc(mx + math.cos(a) * d, my + math.sin(a) * d, s, 0, TAU)
        ctx.fill()
    S.apply_layer(ctx, cam, 0.08)
    ctx.set_source_rgb(*enc('cloud', red=red))
    for (x0, y0, s, seed) in S.CLOUDS:
        r = np.random.RandomState(seed)
        x, y, w = x0 - 15 * t, y0 + 30, 300 * s
        ctx.move_to(x - w / 2, y)
        for k in range(5):
            xa, xb = x - w / 2 + w * k / 5, x - w / 2 + w * (k + 1) / 5
            hg = (26 + 30 * math.sin(math.pi * (k + 0.5) / 5)) * s * r.uniform(0.8, 1.15)
            ctx.curve_to(xa, y - hg, xb, y - hg, xb, y)
        ctx.close_path()
        ctx.fill()
    S.apply_layer(ctx, cam, 0.06)
    S.draw_bats(ctx, {'near': enc('bat')}, t)
    S.apply_layer(ctx, cam, 0.18)
    S.draw_ridge(ctx, S.FAR_X, S.FAR_Y, enc('far', red=0.75 * red))
    S.apply_layer(ctx, cam, 0.45)
    S.draw_ridge(ctx, S.MID_X, S.MID_Y, enc('midh', red=0.45 * red))
    ctx.set_source_rgb(*enc('vill'))
    for x, w, h in S.HOUSES:
        yb = S.mid_y(x + w / 2) + 6
        ctx.rectangle(x, yb - h, w, h + 30)
    x, w, h = S.MINARET
    yb = S.mid_y(x) + 6
    ctx.rectangle(x, yb - h, w, h + 30)
    ctx.rectangle(x - 3, yb - h - 4, w + 6, 6)
    ctx.rectangle(x + 4, yb - h - 18, w - 8, 14)
    ctx.fill()
    ctx.set_source_rgb(*enc('win'))
    for x, w, h in S.HOUSES[1::2]:
        yb = S.mid_y(x + w / 2) + 6
        ctx.rectangle(x + w * 0.35, yb - h * 0.62, 5, 6)
    ctx.fill()
    for (x, h, lean, seed) in S.PALMS:
        S.draw_palm(ctx, x, h, lean, seed, t, enc('palm'))
    S.apply_layer(ctx, cam, 0.8)
    S.draw_river(ctx, {'water_t': enc('river', red=0.5 * red), 'water_b': enc('river', red=0.5 * red), 'mid': enc('bank')})
    S.apply_layer(ctx, cam, 1.0)
    S.draw_ground(ctx, {'near': enc('ground')}, t)
    S.draw_tree(ctx, {'near': enc('tree')})
    ws = S.woman_state(t)
    if ws['alpha'] > 0.02 and t < 24.45:
        ctx.save()
        ctx.translate(S.WOMAN_X, S.gy(S.WOMAN_X))
        if ws['jitter']:
            r = np.random.RandomState(iq + 5)
            ctx.translate(r.uniform(-5, 5), r.uniform(-3, 3))
        ctx.scale(-1, ws['stretch'])
        wc = dict(body=enc('w_haik'), haik=enc('w_haik'), fold=enc('w_fold'), skin=enc('w_skin'), hair=enc('w_hair'),
                  legs=enc('w_legs'), hoof=enc('w_hoof'), eye=enc('w_hair'))
        S.draw_woman(ctx, t, ws, wc)
        ctx.restore()
    s, ln = S.STATES[iq], S.LANT[iq]
    mc = dict(body=enc('man_body'), sleeve=enc('man_body'), sleeve_back=enc('man_sb'), hood=enc('man_hood'),
              fold=enc('man_fold'), face=enc('man_face'), eye=enc('man_legs'), legs=enc('man_legs'))
    S.draw_man(ctx, s, mc)
    if ln['held']:
        ctx.set_source_rgb(*enc('lantern'))
        ctx.set_line_width(2)
        ctx.move_to(ln['hx'], ln['hy'])
        ctx.line_to(ln['hx'] + 12 * math.sin(ln['psi']), ln['hy'] + 12 * math.cos(ln['psi']))
        ctx.stroke()
    ink_lantern(ctx, ln['x'], ln['y'], ln['rot'])
    S.apply_layer(ctx, cam, 1.4)
    S.draw_framing(ctx, t, enc('frame'))
    SURF.flush()
    a = np.frombuffer(SURF.get_data(), np.uint8).reshape(H, W, 4)
    return a[..., 2].copy(), a[..., 1].copy(), a[..., 0].copy(), ws, s, ln


# ------------------------------------------------------------------ text written in ink
def make_text(txt, font, size, col):
    a = C.text_mask(txt, font, size)
    a = cv2.GaussianBlur(a, (0, 0), 0.55)
    return dict(a=a.astype(np.float32), col=np.array(col, np.float32) * 255)


def clear_paper(img, cx, cy, w, h, amt):
    """Rub the drawing back towards bare paper behind a line of text (soft-edged)."""
    x0, y0 = int(max(0, cx - w / 2 - 70)), int(max(0, cy - h / 2 - 45))
    x1, y1 = int(min(W, cx + w / 2 + 70)), int(min(H, cy + h / 2 + 45))
    m = np.zeros((y1 - y0, x1 - x0), np.float32)
    cv2.ellipse(m, (m.shape[1] // 2, m.shape[0] // 2), (m.shape[1] // 2 - 20, m.shape[0] // 2 - 10), 0, 0, 360, 1.0, -1)
    m = np.clip(cv2.GaussianBlur(m, (0, 0), 22) * 1.35, 0, 1)[..., None] * amt
    reg = img[y0:y1, x0:x1].astype(np.float32)
    img[y0:y1, x0:x1] = (reg * (1 - m) + PAPER[y0:y1, x0:x1] * m).astype(np.uint8)


def put_text(img, T, cx, cy, vis, reveal=1.0, seed=0, clear=0.85):
    if vis <= 0.003:
        return
    a = T['a']
    h, w = a.shape
    if clear > 0:
        clear_paper(img, cx, cy, w, h, clear * vis)
    if reveal < 1:
        xs = np.arange(w, dtype=np.float32)
        a = a * np.clip(((xs - (1 - reveal) * w) / 18.0), 0, 1)[None, :]
    r = np.random.RandomState(seed)
    x0, y0 = int(cx - w / 2 + r.uniform(-1, 1)), int(cy - h / 2 + r.uniform(-1, 1))
    bx0, by0, bx1, by1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    ac = a[by0 - y0:by1 - y0, bx0 - x0:bx1 - x0, None] * vis
    reg = img[by0:by1, bx0:bx1].astype(np.float32)
    img[by0:by1, bx0:bx1] = np.clip(reg * (1 - ac) + T['col'] * ac, 0, 255).astype(np.uint8)


CAP_T = [make_text(c, C.F_RUQAA, 70, INK) for c in C.CAPTIONS]
TITLE_T = make_text(C.TITLE, C.F_RUQAA, 190, TITLE_RED)
BRAND_T = make_text(C.BRAND, C.F_RUQAA, 64, INK)


def tint_mul(img, mask, col, amt):
    """Watercolour accent: multiply the paper and ink under mask by col."""
    if amt <= 0.003:
        return img
    m = (mask * amt)[..., None]
    return np.clip(img.astype(np.float32) * (1 - m * (1 - np.array(col, np.float32))), 0, 255).astype(np.uint8)


def splats(img, seed, n):
    r = np.random.RandomState(seed)
    for _ in range(n):
        x, y, s = r.uniform(100, W - 100), r.uniform(80, H - 80), r.uniform(6, 22)
        col = tuple(int(c * 255) for c in INK)
        cv2.circle(img, (int(x), int(y)), int(s), col, -1, cv2.LINE_AA)
        for _ in range(int(r.randint(3, 9))):
            a, d = r.uniform(0, TAU), r.uniform(1.2, 3.0) * s
            cv2.circle(img, (int(x + math.cos(a) * d), int(y + math.sin(a) * d)), max(1, int(s * r.uniform(0.1, 0.35))), col, -1, cv2.LINE_AA)


_cache = {'uq': None, 'img': None}


def render(i):
    t, iq = C.frame_time(i, ANIM_FPS)
    uq = int(round(t * ANIM_FPS))
    if _cache['uq'] == uq:
        return _cache['img']
    cam = S.camera(t, iq)
    red = S.keyed(t, [(21.85, 0.0), (22.3, 1.0)])
    V, G, R, ws, s, ln = density(t, iq, cam, red)
    Vf = V.astype(np.float32)
    mx, my, ez0 = S.to_screen(cam, 0.03, S.MOON[0], S.MOON[1])
    Vf *= 1 - 0.75 * radial(mx, my, 330 * ez0) * (1 - 0.6 * red)
    f = S.lantern_f(t, iq)
    lx, ly, ez = S.to_screen(cam, 1.0, ln['x'], ln['y'])
    lamp = radial(lx, ly, 240 * ez) * min(1.0, f)
    Vf *= 1 - 0.85 * lamp
    P = dict(S.palette(red))
    P['mist'] = (1.0, 1.0, 1.0)
    mist = S.mist_layer(P, cam, t)[..., 0].astype(np.float32) * (1 - 0.7 * S.reveal(t))
    Vf -= mist * 1.4
    sml = S.smoke_layer(cam, t)
    if sml is not None:
        Vf = np.maximum(Vf, sml * 235)
    V = np.clip(Vf, 0, 255).astype(np.uint8)
    lines = cv2.morphologyEx(G, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    lines = cv2.convertScaleAbs(lines, alpha=255 / 10.0)
    r = np.random.RandomState(uq * 17 + 3)
    amp = 1.7 * (4.0 if 23.38 <= t < 23.62 else 1.0)
    dx = cv2.resize((r.randn(28, 48) * amp).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    dy = cv2.resize((r.randn(28, 48) * amp).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    mapx, mapy = _xx + dx, _yy + dy
    V = cv2.remap(V, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    R = cv2.remap(R, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    lines = cv2.remap(lines, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    Vb = cv2.GaussianBlur(V, (0, 0), 1.3)
    q = cv2.resize(V, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    Vbb = cv2.resize(cv2.GaussianBlur(q, (0, 0), 2.6), (W, H), interpolation=cv2.INTER_LINEAR)
    ks = np.array([0.78 * sm((t - 0.5) / 0.6), 0.9 * sm((t - 0.25) / 0.6), 0.95 * sm(t / 0.5)], np.float32)
    rh = np.random.RandomState((uq // 3) * 29 + 1)
    ox = np.array([rh.randint(0, HW - W) for _ in range(3)], np.int32)
    oy = np.array([rh.randint(0, HH - H) for _ in range(3)], np.int32)
    out = np.empty((H, W, 3), np.uint8)
    _lib.ink_compose(W, H, np.ascontiguousarray(V), np.ascontiguousarray(Vb), np.ascontiguousarray(Vbb), np.ascontiguousarray(R),
                     np.ascontiguousarray(lines), HATCH[0], HATCH[1], HATCH[2], HW, ox, oy, PAPER, out, ks, TH,
                     np.array(WASH, np.float32), np.array(RED_INK, np.float32), np.array(INK, np.float32))
    out = tint_mul(out, lamp, (1.0, 0.78, 0.38), 0.85 * ks[0])
    if ws['eyes'] > 0 and t < 24.45:
        for ex in (-3.0, 7.0):
            wx, wy = S.woman_to_world(t, ex, -265)
            sx, sy, ez = S.to_screen(cam, 1.0, wx, wy)
            out = tint_mul(out, radial(sx, sy, 40 * ez), (1.0, 0.25, 0.18), 0.9)
            cv2.circle(out, (int(sx), int(sy)), max(2, int(3.2 * ez)), (190, 20, 14), -1, cv2.LINE_AA)
    u = t - 24.45
    if 0 <= u <= 2.0:
        for (px, py, vx, vy, r0, ember) in S.PARTS:
            if ember:
                wx, wy = S.woman_to_world(24.45, px, py)
                sx, sy, ez = S.to_screen(cam, 1.0, wx + vx * u * 1.4, wy + vy * u * 1.6 - 20 * u * u)
                if 0 <= sx < W and 0 <= sy < H and u < 1.6:
                    cv2.circle(out, (int(sx), int(sy)), max(1, int(2.4 * ez)), (170, 25, 16), -1, cv2.LINE_AA)
    if 23.38 <= t < 23.62:
        splats(out, uq, 5)
    if t >= 21.88:
        fl = 0.55 * math.exp(-(t - 21.88) / 0.07)
        if fl > 0.01:
            out = cv2.addWeighted(out, 1 - fl, PAPER, fl, 0)
    for k, (T, (t0, t1)) in enumerate(zip(CAP_T, C.CAP_TIMES)):
        if t0 <= t <= t1:
            put_text(out, T, W / 2, 0.095 * H, 1 - sm((t - (t1 - 0.45)) / 0.45), min(1.0, (t - t0) / 0.9), uq * 3 + k)
    if t >= 27.6:
        fade = 1 - sm((t - 29.3) / 0.7)
        put_text(out, TITLE_T, W / 2, 0.40 * H, fade, min(1.0, (t - 27.6) / 0.9), uq * 5)
        put_text(out, BRAND_T, W / 2, 0.40 * H + 150, fade * sm((t - 28.3) / 0.4), 1.0, uq * 7)
    g = 1 - sm((t - 29.3) / 0.7)
    if g < 0.999:
        out = cv2.convertScaleAbs(out, alpha=g)
    _cache['uq'], _cache['img'] = uq, out
    return out


def soundtrack():
    x = S.soundtrack()
    for k, (t0, t1) in enumerate(C.CAP_TIMES + [(27.6, 31.0)]):
        d = 0.9
        scr = A.bp(A.white(d, 400 + k), 2500, 9000) * (0.4 + 0.6 * A.srand(d, 410 + k, 18)) * np.sin(np.pi * A.tt(d) / d) ** 0.5
        A.place(x, scr, t0, 0.05, 0.0)
    scr = A.bp(A.white(1.2, 420), 2000, 8000) * (0.4 + 0.6 * A.srand(1.2, 421, 14)) * np.sin(np.pi * A.tt(1.2) / 1.2)
    A.place(x, scr, 0.0, 0.07, -0.2)
    return A.master(x, 0.89, 1.05)


if __name__ == '__main__':
    C.run(render, soundtrack)
