#!/usr/bin/env python3
"""«عيشة قنديشة»: a 30-second shadow-puppet (silhouette) horror short for the channel «الدرب المظلم».

Every frame is drawn as vector silhouettes with cairo: a moonlit valley with palms and a douar,
a river, a dead tree, a hooded man carrying a lantern, and Aicha Kandicha whose hooves are revealed.
Mist, grain, glitch and the Arabic captions come from the kit (scene.py); the soundtrack is
synthesized with sfx.py, so nothing here is borrowed from anyone.

Usage (from the repository root, after ./setup.sh):
    python3 -I silhouette/kandicha.py test OUT.jpg 3 12 22 24
    python3 -I silhouette/kandicha.py render OUT.mp4
"""
import math
import os
import subprocess
import sys

import cairocffi as cairo
import cv2
import numpy as np
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import scene as K  # noqa: E402  text layers, grain/vignette kernel, glitch
import sfx as A    # noqa: E402  sound synthesis toolkit

W, H, FPS, DUR = 1920, 1080, 30, 30.0
NF = int(round(DUR * FPS))
G0 = 900.0
TAU = 2 * math.pi


def sm(x):
    x = min(1.0, max(0.0, float(x)))
    return x * x * (3 - 2 * x)


def lerp(a, b, u):
    return a + (b - a) * u


def mix3(c1, c2, u):
    return tuple(lerp(a, b, u) for a, b in zip(c1, c2))


def keyed(t, keys):
    """Smooth interpolation through [(time, value), ...]; values are floats or tuples."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = sm((t - t0) / max(t1 - t0, 1e-6))
            return tuple(lerp(a, b, u) for a, b in zip(v0, v1)) if isinstance(v0, tuple) else lerp(v0, v1, u)
    return keys[-1][1]


# ------------------------------------------------------------------ palette (night teal -> blood red)
PAL_N = dict(sky_top=(0.047, 0.07, 0.133), sky_hor=(0.22, 0.37, 0.44), moon=(0.93, 0.91, 0.82),
             far=(0.115, 0.185, 0.245), mid=(0.065, 0.11, 0.15), near=(0.014, 0.018, 0.026),
             water_t=(0.07, 0.13, 0.17), water_b=(0.025, 0.045, 0.065), star=(0.85, 0.88, 0.95),
             mist=(0.55, 0.62, 0.68))
PAL_R = dict(sky_top=(0.09, 0.01, 0.02), sky_hor=(0.56, 0.11, 0.08), moon=(0.93, 0.32, 0.22),
             far=(0.20, 0.04, 0.05), mid=(0.11, 0.02, 0.03), near=(0.03, 0.004, 0.006),
             water_t=(0.24, 0.045, 0.04), water_b=(0.09, 0.012, 0.015), star=(0.9, 0.6, 0.55),
             mist=(0.55, 0.25, 0.22))
WARM = (0.98, 0.64, 0.30)
EYE = (1.0, 0.16, 0.08)


def palette(r):
    return {k: mix3(PAL_N[k], PAL_R[k], r) for k in PAL_N}


# ------------------------------------------------------------------ camera with parallax layers
CAM = [(0.0, (900.0, 540.0, 1.00)), (11.0, (1120.0, 540.0, 1.04)), (21.0, (1330.0, 560.0, 1.22)),
       (21.6, (1598.0, 812.0, 3.25)), (23.35, (1604.0, 815.0, 3.4)), (23.8, (1420.0, 570.0, 1.35)),
       (26.0, (1240.0, 560.0, 1.32)), (30.0, (1230.0, 560.0, 1.28))]


def camera(t, i):
    cx, cy, z = keyed(t, CAM)
    sh = 0.0
    if 21.88 <= t < 22.3:
        sh = 9 * (1 - (t - 21.88) / 0.42)
    if 23.38 <= t < 23.8:
        sh = 12 * (1 - (t - 23.38) / 0.42)
    if sh > 0:
        r = np.random.RandomState(i)
        cx += r.uniform(-sh, sh) / z
        cy += r.uniform(-sh, sh) / z
    return cx, cy, z


def layer_params(cam, p):
    cx, cy, z = cam
    return cx * p + 960 * (1 - p), cy * p + 540 * (1 - p), 1 + (z - 1) * p


def apply_layer(ctx, cam, p):
    ecx, ecy, ez = layer_params(cam, p)
    ctx.identity_matrix()
    ctx.translate(W / 2, H / 2)
    ctx.scale(ez, ez)
    ctx.translate(-ecx, -ecy)


def to_screen(cam, p, x, y):
    ecx, ecy, ez = layer_params(cam, p)
    return (x - ecx) * ez + W / 2, (y - ecy) * ez + H / 2, ez


# ------------------------------------------------------------------ world geometry (built once)
def ridge(xs, seed, terms):
    r = np.random.RandomState(seed)
    y = np.zeros_like(xs)
    for a, f, sharp in terms:
        s = np.sin(xs * f + r.uniform(0, TAU))
        y += a * (np.abs(s) if sharp else 0.5 * (s + 1))
    return y


FAR_X = np.arange(-1600.0, 4200.0, 14.0)
FAR_Y = 700 - ridge(FAR_X, 3, [(110, 0.0019, True), (45, 0.0061, True), (16, 0.017, False), (6, 0.045, False)])
MID_X = np.arange(-1600.0, 4200.0, 12.0)
MID_Y = 722 - ridge(MID_X, 5, [(58, 0.0033, False), (30, 0.009, False), (8, 0.03, False)])


def mid_y(x):
    return float(np.interp(x, MID_X, MID_Y))


def gy(x):
    return G0 + 5 * math.sin(x * 0.009) + 3 * math.sin(x * 0.031)


PALMS = [(-80, 230, -0.07, 1), (230, 290, 0.06, 2), (540, 215, -0.04, 3), (990, 270, 0.09, 4),
         (1370, 205, -0.06, 5), (2280, 260, 0.05, 6), (2600, 235, -0.08, 7)]
HOUSES = [(1760, 46, 34), (1800, 60, 46), (1855, 40, 30), (1890, 70, 52), (1955, 48, 38), (2000, 64, 44), (2058, 42, 30)]
MINARET = (1932, 18, 118)
MOON = (1250.0, 290.0, 118.0)
CLOUDS = [(1400.0, 390.0, 0.9, 1), (520.0, 205.0, 0.8, 2), (2350.0, 250.0, 1.2, 3)]
STARS = np.random.RandomState(9).rand(170, 3)
REFL = np.random.RandomState(43).rand(90, 6)
WOMAN_X = 1600.0


def gen_reeds():
    r = np.random.RandomState(21)
    out = []
    for _ in range(300):
        x = r.uniform(-900, 3600)
        tall = r.rand() < 0.18
        out.append((x, gy(x) + r.uniform(-2, 10), r.uniform(70, 130) if tall else r.uniform(16, 60),
                    r.uniform(-0.25, 0.25), r.uniform(0, TAU), r.uniform(2.2, 4.5), tall))
    return out


def gen_tree(x0, y0, seed):
    r = np.random.RandomState(seed)
    segs = []

    def br(x, y, ang, L, w, d):
        n = 4
        for k in range(n):
            ang += r.uniform(-0.22, 0.22)
            nx, ny = x + math.sin(ang) * L / n, y - math.cos(ang) * L / n
            segs.append((x, y, nx, ny, w * (1 - 0.3 * (k + 1) / n)))
            x, y = nx, ny
        if d > 0:
            nb = 2 if r.rand() < 0.7 else 3
            for j in range(nb):
                br(x, y, ang + r.uniform(-0.6, 0.6) + (j - (nb - 1) / 2) * 0.5, L * r.uniform(0.6, 0.78), w * 0.64, d - 1)
    br(x0, y0, -0.1, 215, 30, 6)
    return segs


def gen_framing():
    r = np.random.RandomState(31)
    blades = []
    for cx in (-150, 420, 1050, 1530, 2120, 2700):
        for _ in range(7):
            blades.append((cx + r.uniform(-70, 70), r.uniform(170, 300), r.uniform(-0.55, 0.55), r.uniform(8, 16)))
    return blades


REEDS, TREE, FRAMING = gen_reeds(), gen_tree(1705.0, gy(1705.0) + 4, 13), gen_framing()


# ------------------------------------------------------------------ drawing helpers
def poly(ctx, pts):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def glow(ctx, x, y, r, col, a):
    if a <= 0.002 or r < 1:
        return
    ctx.set_operator(cairo.OPERATOR_ADD)
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *col, a)
    g.add_color_stop_rgba(0.12, *col, a * 0.55)
    g.add_color_stop_rgba(0.4, *col, a * 0.15)
    g.add_color_stop_rgba(1, *col, 0)
    ctx.set_source(g)
    ctx.new_sub_path()
    ctx.arc(x, y, r, 0, TAU)
    ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)


def draw_sky(ctx, P, t):
    g = cairo.LinearGradient(0, -150, 0, 760)
    g.add_color_stop_rgb(0.0, *P['sky_top'])
    g.add_color_stop_rgb(0.7, *mix3(P['sky_top'], P['sky_hor'], 0.55))
    g.add_color_stop_rgb(1.0, *P['sky_hor'])
    ctx.set_source(g)
    ctx.rectangle(-4000, -3000, 12000, 8000)
    ctx.fill()
    for k, (u, v, b) in enumerate(STARS):
        x, y = -300 + u * 2600, -60 + v * 560
        if (x - MOON[0]) ** 2 + (y - MOON[1]) ** 2 < 300 ** 2:
            continue
        tw = 0.55 + 0.45 * math.sin(t * (1.3 + b * 2) + k)
        ctx.set_source_rgba(*P['star'], 0.25 + 0.6 * b * tw)
        ctx.new_sub_path()
        ctx.arc(x, y, 0.8 + 1.1 * b, 0, TAU)
        ctx.fill()
    mx, my, mr = MOON
    glow(ctx, mx, my, mr * 4.6, P['moon'], 0.40)
    ctx.set_source_rgb(*P['moon'])
    ctx.new_sub_path()
    ctx.arc(mx, my, mr, 0, TAU)
    ctx.fill()
    r = np.random.RandomState(4)
    for _ in range(9):
        a, d, s = r.uniform(0, TAU), r.uniform(0, 0.75) * mr, r.uniform(0.07, 0.2) * mr
        ctx.set_source_rgba(*[c * 0.86 for c in P['moon']], 0.55)
        ctx.new_sub_path()
        ctx.arc(mx + math.cos(a) * d, my + math.sin(a) * d, s, 0, TAU)
        ctx.fill()


def draw_bats(ctx, P, t):
    if not 1.5 <= t <= 8.5:
        return
    col = P['near']
    for i in range(3):
        x = 820 + i * 70 + (t - 1.5) * 95
        y = 330 - i * 26 - (t - 1.5) * 22 + 10 * math.sin(t * 3 + i)
        f = math.sin(t * TAU * 5.5 + i * 1.3)
        s = 1.1 + 0.15 * i
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(s, s)
        ctx.set_source_rgb(*col)
        ctx.new_sub_path()
        ctx.arc(0, 0, 4, 0, TAU)
        ctx.fill()
        poly(ctx, [(-3, -2), (-2, -7), (0, -3), (2, -7), (3, -2)])
        ctx.fill()
        for sd in (-1, 1):
            poly(ctx, [(0, -1), (sd * 8, -6 * f - 2), (sd * 18, -11 * f - 1), (sd * 28, -5 * f), (sd * 23, 1),
                       (sd * 18, -1 - 2 * f), (sd * 13, 3), (sd * 7, 0), (sd * 2, 3)])
            ctx.fill()
        ctx.restore()


def draw_clouds(ctx, P, t):
    col = mix3(P['sky_top'], P['far'], 0.55)
    for x0, y0, s, seed in CLOUDS:
        r = np.random.RandomState(seed)
        x = x0 - 15 * t
        ctx.set_source_rgba(*col, 0.82)
        for _ in range(7):
            ox, oy = r.uniform(-150, 150) * s, r.uniform(-14, 14) * s
            rx, ry = r.uniform(70, 140) * s, r.uniform(14, 26) * s
            ctx.save()
            ctx.translate(x + ox, y0 + oy)
            ctx.scale(rx, ry)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
        ctx.fill()


def draw_ridge(ctx, xs, ys, col):
    ctx.set_source_rgb(*col)
    ctx.move_to(xs[0], 2400)
    for x, y in zip(xs, ys):
        ctx.line_to(x, y)
    ctx.line_to(xs[-1], 2400)
    ctx.close_path()
    ctx.fill()


def draw_palm(ctx, x, h, lean, seed, t, col):
    yb = mid_y(x) + 8
    r = np.random.RandomState(seed)
    tx, ty = x + lean * h, yb - h
    cxp, cyp = x + lean * h * 0.15, yb - h * 0.55
    left, right = [], []
    for k in range(17):
        u = k / 16
        px = (1 - u) ** 2 * x + 2 * (1 - u) * u * cxp + u * u * tx
        py = (1 - u) ** 2 * yb + 2 * (1 - u) * u * cyp + u * u * ty
        w = lerp(h * 0.06, h * 0.032, u)
        left.append((px - w / 2, py))
        right.append((px + w / 2, py))
    ctx.set_source_rgb(*col)
    poly(ctx, left + right[::-1])
    ctx.fill()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    sway = 0.05 * math.sin(t * 0.8 + seed * 1.7)
    for j in range(12):
        a = -math.pi / 2 + (j - 5.5) * 0.30 + r.uniform(-0.1, 0.1) + sway
        Lf = h * r.uniform(0.36, 0.5)
        droop = Lf * r.uniform(0.25, 0.5) * (0.35 + abs(math.cos(a)))
        ex, ey = tx + math.cos(a) * Lf, ty + math.sin(a) * Lf + droop
        c1x, c1y = tx + math.cos(a) * Lf * 0.55, ty + math.sin(a) * Lf * 0.55 - Lf * 0.12
        pts = [((1 - u) ** 2 * tx + 2 * (1 - u) * u * c1x + u * u * ex, (1 - u) ** 2 * ty + 2 * (1 - u) * u * c1y + u * u * ey)
               for u in np.linspace(0, 1, 13)]
        ctx.set_line_width(h * 0.014)
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()
        ctx.set_line_width(max(1.2, h * 0.007))
        for k in range(2, 12):
            (x0, y0), (x1, y1) = pts[k], pts[k + 1]
            ang0 = math.atan2(y1 - y0, x1 - x0)
            ll = Lf * 0.2 * (1 - k / 14)
            for sgn in (-1, 1):
                ang = ang0 + sgn * 1.05
                ctx.move_to(x0, y0)
                ctx.line_to(x0 + math.cos(ang) * ll, y0 + math.sin(ang) * ll + ll * 0.45)
        ctx.stroke()


def draw_village(ctx, col, t):
    ctx.set_source_rgb(*col)
    for x, w, h in HOUSES:
        yb = mid_y(x + w / 2) + 6
        ctx.rectangle(x, yb - h, w, h + 30)
    x, w, h = MINARET
    yb = mid_y(x) + 6
    ctx.rectangle(x, yb - h, w, h + 30)
    ctx.rectangle(x - 3, yb - h - 4, w + 6, 6)
    ctx.rectangle(x + 4, yb - h - 18, w - 8, 14)
    ctx.fill()
    ctx.set_line_width(1.6)
    ctx.move_to(x + w / 2, yb - h - 18)
    ctx.line_to(x + w / 2, yb - h - 30)
    ctx.stroke()
    for k, (x, w, h) in enumerate(HOUSES[1::2]):
        yb = mid_y(x + w / 2) + 6
        ctx.set_source_rgba(*WARM, 0.75 + 0.2 * math.sin(t * 1.7 + k * 2.1))
        ctx.rectangle(x + w * 0.35, yb - h * 0.62, 5, 6)
        ctx.fill()


def draw_river(ctx, P):
    g = cairo.LinearGradient(0, 742, 0, 900)
    g.add_color_stop_rgb(0, *P['water_t'])
    g.add_color_stop_rgb(1, *P['water_b'])
    ctx.set_source(g)
    ctx.rectangle(-4000, 742, 12000, 3000)
    ctx.fill()
    ctx.set_source_rgb(*P['mid'])
    ctx.move_to(-4000, 735)
    for x in np.arange(-1800.0, 4400.0, 40.0):
        ctx.line_to(x, 745 + 3 * math.sin(x * 0.013))
    ctx.line_to(4400, 735)
    ctx.close_path()
    ctx.fill()
    ctx.set_line_width(1.6)
    r = np.random.RandomState(41)
    for _ in range(160):
        x = r.uniform(-1500, 4000)
        ctx.move_to(x, 745)
        ctx.line_to(x + r.uniform(-4, 4), 745 - r.uniform(5, 18))
    ctx.stroke()


def draw_reflection(ctx, P, cam, t):
    """The moon's glitter on the river: short dashes that drift and twinkle, wider further down."""
    mx = to_screen(cam, 0.03, MOON[0], MOON[1])[0]
    top, zr = to_screen(cam, 0.8, 0, 752)[1], layer_params(cam, 0.8)[2]
    bot = min(to_screen(cam, 0.8, 0, 890)[1], to_screen(cam, 1.0, 0, G0 - 6)[1])
    if bot - top < 6:
        return
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for (u, xo, wr, ar, ph, fr) in REFL:
        y = lerp(top, bot, u ** 1.15)
        spread = (10 + 95 * u) * zr
        xc = mx + (xo - 0.5) * 1.8 * spread + math.sin(t * (0.9 + 1.4 * fr) + ph * TAU) * 7 * zr
        w = (5 + 55 * u) * (0.3 + wr) * zr
        tw = 0.5 + 0.5 * math.sin(t * (2.0 + 4.0 * fr) + ph * 11.0)
        a = (0.06 + 0.4 * ar) * (1 - 0.5 * u) * tw * max(0.0, 1 - abs(xo - 0.5) * 1.3)
        ctx.set_source_rgba(*P['moon'], a)
        ctx.set_line_width(max(1.0, (1.1 + 1.2 * u) * zr))
        ctx.move_to(xc - w / 2, y)
        ctx.line_to(xc + w / 2, y)
        ctx.stroke()


def draw_ground(ctx, P, t):
    ctx.set_source_rgb(*P['near'])
    ctx.move_to(-2000, 2600)
    for x in np.arange(-2000.0, 4600.0, 30.0):
        ctx.line_to(x, gy(x))
    ctx.line_to(4600, 2600)
    ctx.close_path()
    ctx.fill()
    r = np.random.RandomState(55)
    for _ in range(26):
        x = r.uniform(-600, 3300)
        ctx.save()
        ctx.translate(x, gy(x) + 3)
        ctx.scale(r.uniform(14, 34), r.uniform(7, 14))
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, math.pi, TAU)
        ctx.restore()
        ctx.fill()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for (x, yb, h, lean, ph, w, tall) in REEDS:
        sway = lean + 0.08 * math.sin(t * 1.4 + ph)
        tx, ty = x + math.sin(sway) * h, yb - math.cos(sway) * h
        cx1, cy1 = x + math.sin(sway) * h * 0.3, yb - h * 0.55
        ctx.set_line_width(w)
        ctx.move_to(x, yb)
        ctx.curve_to(cx1, cy1, cx1, cy1, tx, ty)
        ctx.stroke()
        if tall:
            ctx.save()
            ctx.translate(tx, ty + 8)
            ctx.rotate(sway)
            ctx.scale(3.2, 9)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.fill()


def draw_tree(ctx, P):
    ctx.set_source_rgb(*P['near'])
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for (x0, y0, x1, y1, w) in TREE:
        ctx.set_line_width(max(1.2, w))
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()
    bx, by = TREE[0][0], TREE[0][1]
    for dx, s in ((-1, 1.0), (1, 0.8)):
        poly(ctx, [(bx - 12, by - 30), (bx + dx * 48 * s, by + 4), (bx + 12, by - 30)])
        ctx.fill()


def draw_framing(ctx, t, col=(0.006, 0.008, 0.011)):
    ctx.set_source_rgb(*col)
    for (x, h, lean, w) in FRAMING:
        a = lean + 0.05 * math.sin(t * 1.1 + x)
        tx, ty = x + math.sin(a) * h, 1180 - math.cos(a) * h
        mx, my = x + math.sin(a) * h * 0.4, 1180 - h * 0.6
        ctx.move_to(x - w / 2, 1180)
        ctx.curve_to(mx - w * 0.3, my, mx, my, tx, ty)
        ctx.curve_to(mx + w * 0.2, my, mx + w * 0.5, my, x + w / 2, 1180)
        ctx.close_path()
        ctx.fill()


# ------------------------------------------------------------------ characters
def part(col, name):
    """One colour for a whole silhouette, or (other styles) a dict of colours per body part."""
    if isinstance(col, dict):
        return col.get(name, col['body'])
    return col


def man_pose(s):
    run, amp, phi = s['run'], s['amp'], s['phi']
    bob = -abs(math.sin(phi)) * (3 * amp + 5 * run)
    lean = 0.04 * amp + 0.22 * run - 0.22 * s['flinch']
    if not s['dropped']:
        af = 0.55 + 0.95 * s['raise'] + 0.12 * amp * math.sin(phi) + 0.5 * s['flinch']
    else:
        af = (0.45 * amp + 0.7 * run) * math.sin(phi + math.pi)
    ab = -(0.45 * amp + 0.7 * run) * math.sin(phi) + 0.3 * s['flinch']
    return bob, lean, af, ab


def man_hand_world(s):
    bob, lean, af, _ = man_pose(s)
    px, py = 97 * math.sin(af), -222 + 97 * math.cos(af)
    c, sn = math.cos(lean), math.sin(lean)
    qy = py + 92
    ox, oy = c * px - sn * qy, -92 + bob + sn * px + c * qy
    return s['x'] + s['facing'] * ox, gy(s['x']) + oy


def draw_man(ctx, s, col):
    bob, lean, af, ab = man_pose(s)
    amp, run, phi = s['amp'], s['run'], s['phi']
    ctx.save()
    ctx.translate(s['x'], gy(s['x']))
    ctx.scale(s['facing'], 1)
    ctx.set_source_rgb(*part(col, 'legs'))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    la, lift = 0.42 * amp + 0.45 * run, 9 * amp + 16 * run
    for k in (1, 0):
        th = la * math.sin(phi + k * math.pi)
        hx = 3 if k == 0 else -5
        ax = hx + 86 * math.sin(th)
        ay = -92 + 86 * math.cos(th) - lift * max(0.0, math.cos(phi + k * math.pi))
        ctx.set_line_width(11)
        ctx.move_to(hx, -92)
        ctx.line_to(ax, ay)
        ctx.stroke()
        poly(ctx, [(ax - 8, ay - 1), (ax + 8, ay - 3), (ax + 26, ay + 2), (ax + 18, ay + 6), (ax - 7, ay + 6)])
        ctx.fill()
    ctx.save()
    ctx.translate(0, -92 + bob)
    ctx.rotate(lean)
    ctx.translate(0, 92)

    def sleeve(a, w0, w1):
        sx, sy = 0.0, -222.0
        ex, ey = sx + 88 * math.sin(a), sy + 88 * math.cos(a)
        nx, ny = math.cos(a), -math.sin(a)
        poly(ctx, [(sx + nx * w0, sy + ny * w0), (ex + nx * w1, ey + ny * w1), (ex - nx * w1, ey - ny * w1), (sx - nx * w0, sy - ny * w0)])
        ctx.fill()
        ctx.new_sub_path()
        ctx.arc(ex + 9 * math.sin(a), ey + 9 * math.cos(a), 7, 0, TAU)
        ctx.fill()
    ctx.set_source_rgb(*part(col, 'sleeve_back'))
    sleeve(ab, 10, 15)
    trail, sw = 10 * amp + 26 * run, 4 * amp * math.sin(phi)
    ctx.set_source_rgb(*part(col, 'body'))
    ctx.move_to(-26, -232)
    ctx.curve_to(-36, -180, -44 - trail * 0.5, -110, -52 - trail, -46)
    ctx.curve_to(-20, -36 + sw, 18, -40 - sw, 50 + sw, -50)
    ctx.curve_to(44, -110, 36, -175, 28, -232)
    ctx.curve_to(16, -240, -12, -240, -26, -232)
    ctx.close_path()
    ctx.fill()
    if isinstance(col, dict) and 'fold' in col:
        ctx.set_source_rgb(*col['fold'])
        ctx.set_line_width(3)
        ctx.move_to(4, -225)
        ctx.curve_to(2 - trail * 0.2, -160, -6 - trail * 0.4, -110, -10 - trail * 0.6, -52)
        ctx.move_to(24, -200)
        ctx.curve_to(26, -150, 30 + sw, -100, 34 + sw, -55)
        ctx.stroke()
    ctx.set_source_rgb(*part(col, 'hood'))
    ctx.move_to(18, -236)
    ctx.curve_to(33, -246, 33, -268, 22, -283)
    ctx.curve_to(10, -297, -14, -301, -30, -293)
    ctx.curve_to(-31, -270, -33, -250, -26, -234)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(*part(col, 'face'))
    ctx.new_sub_path()
    ctx.arc(10, -257, 21, 0, TAU)
    ctx.fill()
    poly(ctx, [(26, -250), (33, -243), (24, -238)])
    ctx.fill()
    if isinstance(col, dict):
        if 'eye' in col:
            ctx.set_source_rgb(*col['eye'])
            ctx.new_sub_path()
            ctx.arc(22, -260, 2.6, 0, TAU)
            ctx.fill()
        ctx.set_source_rgb(*part(col, 'hood'))
        ctx.set_line_width(10)
        ctx.new_sub_path()
        ctx.arc(10, -257, 25, math.radians(196), math.radians(322))
        ctx.stroke()
    ctx.set_source_rgb(*part(col, 'sleeve'))
    sleeve(af, 10, 15)
    if isinstance(col, dict) and 'brad' in col:
        ctx.set_source_rgb(*col['brad'])
        ctx.new_sub_path()
        ctx.arc(0, -222, 4.5, 0, TAU)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.6)
        ctx.new_sub_path()
        ctx.arc(-1.3, -223.3, 1.5, 0, TAU)
        ctx.fill()
    ctx.restore()
    ctx.restore()


def draw_lantern(ctx, x, y, rot, f, col):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.set_source_rgb(*col)
    poly(ctx, [(-7, -12), (7, -12), (0, -21)])
    ctx.fill()
    ctx.set_line_width(1.6)
    ctx.new_sub_path()
    ctx.arc(0, -23, 3, 0, TAU)
    ctx.stroke()
    ctx.rectangle(-10, -12, 20, 3)
    ctx.rectangle(-10, 11, 20, 3)
    ctx.fill()
    poly(ctx, [(-7, 14), (7, 14), (0, 21)])
    ctx.fill()
    ctx.set_source_rgb(*[min(1.0, c * (0.08 + 0.92 * f)) for c in (1.0, 0.72, 0.38)])
    ctx.rectangle(-8.5, -9, 17, 20)
    ctx.fill()
    ctx.set_source_rgb(*col)
    ctx.set_line_width(1.4)
    for xx in (-3, 3):
        ctx.move_to(xx, -9)
        ctx.line_to(xx, 11)
    ctx.move_to(-8.5, 1)
    ctx.line_to(8.5, 1)
    ctx.stroke()
    ctx.restore()


def draw_woman(ctx, t, s, col):
    """Local frame: feet at the origin, facing +x (the caller mirrors her to face the man)."""
    L, wv = s['lift'], t * 2.3
    ctx.set_source_rgb(*part(col, 'legs'))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if L > 0.01:
        for ox, ph in ((-16, 0.0), (8, 1.3)):
            sh = 2 * math.sin(t * 3 + ph)
            ctx.set_line_width(14)
            ctx.move_to(ox, -125)
            ctx.line_to(ox + 12, -80 + sh)
            ctx.stroke()
            ctx.set_line_width(10)
            ctx.move_to(ox + 12, -80 + sh)
            ctx.line_to(ox - 9, -47)
            ctx.stroke()
            ctx.set_line_width(6)
            ctx.move_to(ox - 9, -47)
            ctx.line_to(ox + 4, -14)
            ctx.stroke()
            poly(ctx, [(ox - 11, -52), (ox - 21, -46), (ox - 13, -43), (ox - 20, -37), (ox - 8, -38)])
            ctx.fill()
            ctx.set_source_rgb(*part(col, 'hoof'))
            ctx.new_sub_path()
            ctx.arc(ox + 4, -13, 4.5, 0, TAU)
            ctx.fill()
            poly(ctx, [(ox - 3, -12), (ox + 9, -14), (ox + 22, -1), (ox + 13, 0), (ox + 10.5, -5), (ox + 8, 0), (ox - 5, 0)])
            ctx.fill()
            ctx.set_source_rgb(*part(col, 'legs'))
    hf, hb = (44.0, -3 - 66 * L), (-82 - 9 * math.sin(wv), -2 - 30 * L)
    ctx.set_source_rgb(*part(col, 'haik'))
    ctx.move_to(17, -237)
    ctx.curve_to(19, -212, 12, -192, 12, -173)
    ctx.curve_to(16, -120, 30 + 4 * math.sin(wv * 1.1), -60, *hf)
    for k in range(1, 27):
        u = k / 26
        ctx.line_to(lerp(hf[0], hb[0], u), lerp(hf[1], hb[1], u) - 4.5 * abs(math.sin(wv * 1.6 + u * 9.0)) * (0.4 + 0.6 * u))
    ctx.curve_to(-64 - 10 * math.sin(wv), -72, -30 - 6 * math.sin(wv * 0.8), -142, -18, -172)
    ctx.curve_to(-22, -200, -25, -226, -22, -238)
    ctx.close_path()
    ctx.fill()
    if isinstance(col, dict) and 'fold' in col:
        ctx.set_source_rgb(*col['fold'])
        ctx.set_line_width(2.5)
        ctx.move_to(-4, -228)
        ctx.curve_to(-8, -170, -20 - 6 * math.sin(wv), -110, -30 - 8 * math.sin(wv), -40 - 20 * L)
        ctx.move_to(8, -200)
        ctx.curve_to(10, -150, 18 + 3 * math.sin(wv * 1.1), -100, 22, -40 - 40 * L)
        ctx.stroke()
    ctx.set_source_rgb(*part(col, 'skin'))
    ctx.rectangle(-5, -250, 11, 16)
    ctx.fill()
    ctx.new_sub_path()
    ctx.arc(2, -263, 19.5, 0, TAU)
    ctx.fill()
    poly(ctx, [(19, -268), (25, -261), (19, -257)])
    ctx.fill()
    if isinstance(col, dict):
        ctx.set_source_rgb(*part(col, 'hair'))
        ctx.move_to(2 + 20.5 * math.cos(math.radians(140)), -263 + 20.5 * math.sin(math.radians(140)))
        ctx.arc(2, -263, 20.5, math.radians(140), math.radians(338))
        ctx.close_path()
        ctx.fill()
        if 'eye' in col and s.get('eyes', 0) <= 0:
            ctx.set_source_rgb(*col['eye'])
            ctx.set_line_width(2.2)
            ctx.move_to(9, -262)
            ctx.curve_to(11, -259.5, 14, -259.5, 16, -262)
            ctx.stroke()
    ctx.set_source_rgb(*part(col, 'hair'))
    for j in range(7):
        Lh = 150 + 14 * j
        top, bot = [], []
        for k in range(17):
            u = k / 16
            x = -10 - u * Lh
            y = -274 + j * 4 + u * (26 + 9 * j) + math.sin(t * 2.0 + u * 6.0 + j * 0.8) * (4 + 15 * u)
            w = lerp(10, 1.0, u)
            top.append((x, y - w / 2))
            bot.append((x, y + w / 2))
        poly(ctx, top + bot[::-1])
        ctx.fill()
    bk = math.sin(t * TAU / 1.7)
    sx, sy = 10.0, -226.0
    ex, ey = sx + 50 * math.sin(0.85), sy + 50 * math.cos(0.85)
    b = 0.55 + 0.28 * bk
    hx, hy = ex + 44 * math.sin(b), ey - 44 * math.cos(b)
    ctx.set_source_rgb(*part(col, 'haik'))
    poly(ctx, [(sx - 4, sy - 2), (ex, ey), (14, -176)])
    ctx.fill()
    ctx.set_source_rgb(*part(col, 'skin'))
    ctx.set_line_width(7.5)
    ctx.move_to(sx, sy)
    ctx.line_to(ex, ey)
    ctx.line_to(hx, hy)
    ctx.stroke()
    ctx.new_sub_path()
    ctx.arc(hx, hy, 5.5, 0, TAU)
    ctx.fill()
    curl = 0.5 + 0.5 * math.sin(t * TAU / 1.7 + 1.2)
    ctx.set_line_width(2.6)
    for fj in range(3):
        fa = b + 0.25 + curl * 1.5 + fj * 0.18
        ctx.move_to(hx, hy)
        ctx.line_to(hx + 11 * math.sin(fa), hy - 11 * math.cos(fa))
    ctx.stroke()


def woman_state(t):
    s = dict(alpha=keyed(t, [(11.3, 0.0), (13.0, 1.0)]) * (1 - sm((t - 24.4) / 1.0)),
             lift=keyed(t, [(21.75, 0.0), (22.15, 1.0)]),
             stretch=keyed(t, [(23.4, 1.0), (23.75, 1.08)]),
             eyes=1.0 if 23.42 <= t < 25.2 else 0.0,
             jitter=23.4 <= t < 23.95)
    return s


def woman_to_world(t, lx, ly):
    st = woman_state(t)['stretch']
    return WOMAN_X - lx, gy(WOMAN_X) + ly * st


def gen_particles():
    r = np.random.RandomState(71)
    pts = []
    while len(pts) < 340:
        x, y = r.uniform(-90, 50), r.uniform(-300, 0)
        hw = lerp(24, 66, (y + 240) / 240) if y > -240 else 0
        if (y > -240 and abs(x + 12) < hw) or (x - 2) ** 2 + (y + 263) ** 2 < 20 ** 2:
            pts.append((x, y, r.uniform(10, 70), r.uniform(-120, -30), r.uniform(3, 7), r.rand() < 0.15))
    return pts


PARTS = gen_particles()


# ------------------------------------------------------------------ the man's path, phases and the lantern physics
def speed(t):
    if t < 11.0:
        return 100.0
    if t < 11.6:
        return 100.0 * (1 - sm((t - 11.0) / 0.6))
    if t < 16.5:
        return 0.0
    if t < 17.0:
        return 38.0 * sm((t - 16.5) / 0.5)
    if t < 20.6:
        return 38.0
    if t < 21.0:
        return 38.0 * (1 - sm((t - 20.6) / 0.4))
    if t < 23.4:
        return 0.0
    if t < 24.0:
        return -18.0 * math.sin(math.pi * (t - 23.4) / 0.6)
    if t < 24.25:
        return 0.0
    return -430.0 * sm((t - 24.25) / 0.35)


def simulate():
    states = []
    x, phi = 60.0, 0.0
    for i in range(NF):
        t = i / FPS
        v = speed(t)
        run = 1.0 if t >= 24.25 else 0.0
        if i:
            x += v / FPS
            phi += abs(v) * (0.022 if run else 0.046) / FPS
        states.append(dict(t=t, x=x, v=v, phi=phi, run=run, amp=1.0 if run else min(1.0, abs(v) / 100.0),
                           facing=1 if t < 24.1 else -1, raise_=0.0, dropped=t >= 24.0,
                           flinch=keyed(t, [(23.38, 0.0), (23.6, 1.0), (24.0, 1.0), (24.2, 0.0)])))
        states[-1]['raise'] = keyed(t, [(12.3, 0.0), (12.9, 1.0), (23.3, 1.0), (23.5, 0.3)])
    hands = np.array([man_hand_world(s) for s in states])
    acc = np.gradient(np.gradient(hands[:, 0])) * FPS * FPS
    acc = np.convolve(acc, np.ones(5) / 5, 'same')
    psi, dpsi, g, Lp, c = 0.0, 0.0, 1600.0, 28.0, 3.0
    lant = []
    drop = None
    for i, s in enumerate(states):
        if not s['dropped']:
            for _ in range(4):
                dd = -(g / Lp) * math.sin(psi) - (acc[i] / Lp) * math.cos(psi) - c * dpsi
                dpsi += dd / (FPS * 4)
                psi += dpsi / (FPS * 4)
            hx, hy = hands[i]
            lant.append(dict(held=True, hx=hx, hy=hy, psi=psi, x=hx + 30 * math.sin(psi), y=hy + 30 * math.cos(psi), rot=-psi))
        else:
            if drop is None:
                prev = lant[-1]
                drop = dict(x=prev['x'], y=prev['y'], vx=s['facing'] * 60.0, vy=-120.0, rot=prev['rot'], hit=None, bounced=False)
            d = drop
            d['vy'] += g / FPS
            d['x'] += d['vx'] / FPS
            d['y'] += d['vy'] / FPS
            d['rot'] = min(1.4, d['rot'] + 7.0 / FPS)
            floor = gy(d['x']) - 9
            if d['y'] >= floor:
                d['y'] = floor
                if d['hit'] is None:
                    d['hit'] = s['t']
                if not d['bounced']:
                    d['vy'] = -d['vy'] * 0.25
                    d['vx'] *= 0.4
                    d['bounced'] = True
                else:
                    d['vy'], d['vx'] = 0.0, 0.0
            lant.append(dict(held=False, x=d['x'], y=d['y'], rot=d['rot']))
    return states, lant, (drop or {}).get('hit')


STATES, LANT, LANT_HIT = simulate()


def lantern_f(t, i):
    f = 1 + 0.07 * math.sin(t * 9.1) + 0.05 * math.sin(t * 23.0) + (np.random.RandomState(i + 77).rand() - 0.5) * 0.08
    if t >= 24.0:
        f *= 0.55 + 0.45 * float(np.random.RandomState(i + 99).rand() > 0.35)
    if t >= 25.75:
        f *= max(0.0, 1 - (t - 25.75) / 0.12)
    return max(0.0, f)


# ------------------------------------------------------------------ text, mist, grain (built once)
CREAM = (0.93, 0.89, 0.80)


def caption(txt):
    a, sz = K.fit_alpha(txt, K.FM, 0.84 * W, 54)
    return K.make_layer(a, CREAM, (0, 0, 0), 0.0, sz, None, 0.85)


CAPS = [(0.8, 4.8, caption('في ليلة مقمرة، كان سعيد عائدًا وحده إلى الدوار')),
        (12.0, 16.0, caption('فسمع امرأة تناديه باسمه من جهة الوادي')),
        (16.6, 20.6, caption('كانت جميلة، فاقترب منها، ولم ينظر إلى قدميها')),
        (25.9, 29.5, caption('يقولون إنها ما زالت تنادي كل من يمشي وحده'))]
_ta, _ts = K.fit_alpha('عيشة قنديشة', K.FB, 0.7 * W, 170)
TITLE = K.make_layer(_ta, (0.86, 0.13, 0.10), K.GLOW_RED, 0.95, _ts, wear_seed=81)
_sa, _ss = K.fit_alpha('الدرب المظلم', K.FM, 0.5 * W, 48)
SUB = K.make_layer(_sa, CREAM, (0.5, 0.3, 0.1), 0.2, _ss, None, 0.7)
MIST = K.pnoise(H // 4, W // 2, 10, 91, big=160, sx=2.5)
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_u, _v = (_xx + 0.5) / W * 2 - 1, (_yy + 0.5) / H * 2 - 1
VIG = np.ascontiguousarray(((1 - 0.6 * K.smv((np.sqrt(_u * _u + _v * _v) - 0.45) / 0.95)) * 255).astype(np.uint8))
del _yy, _xx, _u, _v
GRAIN = np.ascontiguousarray(np.clip(cv2.resize(np.random.RandomState(77).randn(512, 512).astype(np.float32), (1024, 1024)) * 4.0, -30, 30).astype(np.int8))


def reveal(t):
    """0..1 while the camera holds on her feet: backlight up, mist down, so the hooves read."""
    return keyed(t, [(21.3, 0.0), (21.8, 1.0), (23.35, 1.0), (23.8, 0.0)])


def mist_layer(P, cam, t):
    q = np.take(MIST, np.arange(W // 4) + int(t * 7), axis=1, mode='wrap')
    top = to_screen(cam, 0.8, 0, 745)[1] / 4
    bot = to_screen(cam, 1.0, 0, G0)[1] / 4
    yq = np.arange(H // 4, dtype=np.float32)[:, None]
    c, s = (top + bot) / 2 + 6, max(10.0, (bot - top) * 0.75 + 8)
    prof = np.exp(-((yq - c) / s) ** 2) * 0.24
    wx, wy, ez = to_screen(cam, 1.0, WOMAN_X, G0 - 120)
    xq = np.arange(W // 4, dtype=np.float32)[None, :]
    blob = np.exp(-(((xq - wx / 4) / (40 * ez)) ** 2 + ((yq - wy / 4) / (45 * ez)) ** 2)) * 0.35 * keyed(t, [(10.8, 0.0), (11.8, 1.0), (13.5, 0.0)])
    m = np.clip(0.45 + 0.4 * q, 0, 1) * (prof + blob) * (1 - 0.7 * reveal(t))
    m3 = (m[..., None] * np.array(P['mist'], np.float32) * 255).astype(np.uint8)
    return cv2.resize(m3, (W, H), interpolation=cv2.INTER_LINEAR)


def smoke_layer(cam, t):
    u = t - 24.4
    if u < 0 or u > 2.2:
        return None
    lay = np.zeros((H // 4, W // 4), np.float32)
    for (lx, ly, vx, vy, r0, ember) in PARTS:
        if ember:
            continue
        wx, wy = woman_to_world(25.0, lx, ly)
        x, y, ez = to_screen(cam, 1.0, wx + vx * u, wy + vy * u - 15 * u * u)
        val = max(0.0, 1 - u / 2.2) * 0.9
        cv2.circle(lay, (int(x / 4), int(y / 4)), max(1, int(r0 * (1 + 1.5 * u) * ez / 4)), val, -1)
    return cv2.resize(cv2.GaussianBlur(lay, (0, 0), 2.5), (W, H), interpolation=cv2.INTER_LINEAR)


SURF = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
CTX = cairo.Context(SURF)


def render(i, text=True, glitch=True, post=True):
    """Frame i of the silhouette film; other styles reuse it with text, glitch or grain switched off."""
    t = i / FPS
    cam = camera(t, i)
    P = palette(keyed(t, [(21.85, 0.0), (22.3, 1.0)]))
    ctx = CTX
    ctx.set_operator(cairo.OPERATOR_OVER)
    apply_layer(ctx, cam, 0.03)
    draw_sky(ctx, P, t)
    apply_layer(ctx, cam, 0.06)
    draw_bats(ctx, P, t)
    apply_layer(ctx, cam, 0.08)
    draw_clouds(ctx, P, t)
    apply_layer(ctx, cam, 0.18)
    draw_ridge(ctx, FAR_X, FAR_Y, P['far'])
    apply_layer(ctx, cam, 0.45)
    draw_ridge(ctx, MID_X, MID_Y, P['mid'])
    for (x, h, lean, seed) in PALMS:
        draw_palm(ctx, x, h, lean, seed, t, P['mid'])
    draw_village(ctx, P['mid'], t)
    apply_layer(ctx, cam, 0.8)
    draw_river(ctx, P)
    ctx.identity_matrix()
    draw_reflection(ctx, P, cam, t)
    rv = reveal(t)
    if rv > 0:
        bx, by, ez = to_screen(cam, 1.0, WOMAN_X - 6, G0 - 55)
        ctx.save()
        ctx.translate(bx, by)
        ctx.scale(1.0, 0.75)
        glow(ctx, 0, 0, 230 * ez, mix3(P['moon'], P['mist'], 0.35), 0.75 * rv)
        ctx.restore()
    apply_layer(ctx, cam, 1.0)
    draw_ground(ctx, P, t)
    draw_tree(ctx, P)
    ws = woman_state(t)
    if ws['alpha'] > 0.003:
        ctx.save()
        ctx.translate(WOMAN_X, gy(WOMAN_X))
        if ws['jitter']:
            r = np.random.RandomState(i + 5)
            ctx.translate(r.uniform(-5, 5), r.uniform(-3, 3))
        ctx.scale(-1, ws['stretch'])
        ctx.push_group()
        draw_woman(ctx, t, ws, P['near'])
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(ws['alpha'])
        ctx.restore()
    s, ln = STATES[i], LANT[i]
    f = lantern_f(t, i)
    sx_man = to_screen(cam, 1.0, s['x'], G0)[0]
    if -400 < sx_man < W + 400:
        draw_man(ctx, s, P['near'])
    if ln['held']:
        ctx.set_source_rgb(*P['near'])
        ctx.set_line_width(1.8)
        ctx.move_to(ln['hx'], ln['hy'])
        ctx.line_to(ln['hx'] + 12 * math.sin(ln['psi']), ln['hy'] + 12 * math.cos(ln['psi']))
        ctx.stroke()
    draw_lantern(ctx, ln['x'], ln['y'], ln['rot'], f, P['near'])
    apply_layer(ctx, cam, 1.4)
    draw_framing(ctx, t)
    ctx.identity_matrix()
    lx, ly, ez = to_screen(cam, 1.0, ln['x'], ln['y'])
    glow(ctx, lx, ly, 300 * ez, WARM, 0.5 * f)
    gx, gyy, _ = to_screen(cam, 1.0, ln['x'], gy(ln['x']))
    ctx.save()
    ctx.translate(gx, gyy)
    ctx.scale(1, 0.25)
    glow(ctx, 0, 0, 240 * ez, WARM, 0.22 * f)
    ctx.restore()
    if ws['eyes'] > 0:
        for ex in (-3.0, 7.0):
            wx, wy = woman_to_world(t, ex, -265)
            sx, sy, ez = to_screen(cam, 1.0, wx, wy)
            glow(ctx, sx, sy, 26 * ez, EYE, 0.9)
            ctx.set_source_rgb(1.0, 0.45, 0.3)
            ctx.new_sub_path()
            ctx.arc(sx, sy, 2.2 * ez, 0, TAU)
            ctx.fill()
    u = t - 24.4
    if 0 <= u <= 2.0:
        ctx.set_operator(cairo.OPERATOR_ADD)
        for (px, py, vx, vy, r0, ember) in PARTS:
            if not ember:
                continue
            wx, wy = woman_to_world(25.0, px, py)
            sx, sy, ez = to_screen(cam, 1.0, wx + vx * u * 1.4, wy + vy * u * 1.6 - 20 * u * u)
            ctx.set_source_rgba(1.0, 0.25, 0.1, max(0.0, 1 - u / 1.6))
            ctx.new_sub_path()
            ctx.arc(sx, sy, 1.8 * ez, 0, TAU)
            ctx.fill()
        ctx.set_operator(cairo.OPERATOR_OVER)
    SURF.flush()
    img = np.ascontiguousarray(np.frombuffer(SURF.get_data(), np.uint8).reshape(H, W, 4)[..., 2::-1])
    img = cv2.add(img, mist_layer(P, cam, t))
    sml = smoke_layer(cam, t)
    if sml is not None:
        inv = np.clip(1 - 0.85 * sml, 0, 1)
        img = (img.astype(np.float32) * inv[..., None]).astype(np.uint8)
    g = sm(t / 0.8) * keyed(t, [(25.8, 1.0), (26.6, 0.55)]) * (1 - sm((t - 29.3) / 0.7))
    if g < 0.999:
        img = cv2.convertScaleAbs(img, alpha=g)
    if glitch and 23.38 <= t < 23.62:
        img = K.do_glitch(img, 1 - (t - 23.38) / 0.24, i)
    if t >= 21.88:
        fl = 0.35 * math.exp(-(t - 21.88) / 0.06) * 255
        if fl > 0.5:
            img = cv2.add(img, (fl, fl, fl, 0))
    img = np.ascontiguousarray(img)
    if not post:
        return img
    rr = np.random.RandomState((i // 2) * 31 + 7)
    K._lib.post_pass(W, H, img, VIG, GRAIN, 1024, 1024, int(rr.randint(1024)), int(rr.randint(1024)), float(max(0.35, g)))
    for t0, t1, L in (CAPS if text else []):
        if t0 <= t <= t1:
            v = sm((t - t0) / 0.5) * (1 - sm((t - (t1 - 0.5)) / 0.5))
            K.comp_layer(img, L, W / 2, 0.105 * H, v, blur=5 * (1 - sm((t - t0) / 0.5)))
    u = t - 27.6
    if text and u >= 0:
        fade = 1 - sm((t - 29.3) / 0.7)
        K.comp_layer(img, TITLE, W / 2, 0.44 * H, K.flick(u) * fade, int(round(10 * (1 - sm(u / 0.5)) + 1)), 1.06 - 0.06 * sm(u / 0.5))
        K.comp_layer(img, SUB, W / 2, 0.44 * H + 150, sm((u - 0.5) / 0.5) * fade)
    return img


# ------------------------------------------------------------------ soundtrack
def crickets(d, seed):
    r = A.R(seed)
    out = np.zeros((A.N(d), 2))
    for _ in range(3):
        f, pan, t = r.uniform(4200, 5200), r.uniform(-0.8, 0.8), r.uniform(0, 0.5)
        while t < d - 0.3:
            for k in range(int(r.integers(2, 5))):
                dur = 0.018
                tone = np.sin(2 * np.pi * f * A.tt(dur)) * np.sin(np.pi * np.linspace(0, 1, A.N(dur))) ** 2
                A.place(out, tone, t + k * 0.034, 0.12, pan)
            t += r.uniform(0.45, 0.8)
    return out


def river_sound(d, seed):
    out = A.st(A.bp(A.pink(d, seed), 220, 1400) * (0.55 + 0.45 * A.srand(d, seed + 1, 0.6)) * 0.35)
    r = A.R(seed + 2)
    t = 0.0
    while t < d - 0.2:
        f, dur = r.uniform(500, 1300), 0.05
        tone = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.6 * A.tt(dur) / dur)) / A.SR) * A.expdec(dur, 0.015)
        A.place(out, tone, t, 0.08, r.uniform(-0.6, 0.6))
        t += r.uniform(0.08, 0.35)
    return out


def step_sound(seed, heavy):
    d = 0.16
    x = A.lp(A.white(d, seed), 900 if heavy else 700) * A.expdec(d, 0.035, 0.004)
    x = x + A.thump(80, 45, d, 0.04, seed + 1) * (0.5 if heavy else 0.3)
    return x / (np.max(np.abs(x)) + 1e-9)


def ghost_call(d=2.2, seed=50):
    t = A.tt(d)
    f0 = (360 + 60 * np.clip(t / 0.9, 0, 1) - 40 * np.clip((t - 1.1) / 0.8, 0, 1)) * (1 + 0.018 * np.sin(2 * np.pi * 5.2 * t))
    src = signal.sawtooth(2 * np.pi * np.cumsum(f0) / A.SR) + 0.35 * A.white(d, seed)
    va = sum(A.reson(src, f, 10) * g for f, g in zip((850, 1220, 2810), (1.0, 0.6, 0.3)))
    vi = sum(A.reson(src, f, 10) * g for f, g in zip((310, 2790, 3310), (1.0, 0.5, 0.35)))
    w = np.clip((t - 0.7) / 0.4, 0, 1)
    y = (va * (1 - w) + vi * w) * np.clip(t / 0.35, 0, 1) * np.clip((d - t) / 0.7, 0, 1)
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.5
    hiss = A.hp(A.white(0.18, seed + 1), 3500) * np.linspace(0, 1, A.N(0.18)) ** 0.5 * 0.25
    out = np.zeros(A.N(d + 0.2))
    out[:len(hiss)] += hiss
    out[A.N(0.15):A.N(0.15) + len(y)] += y
    return A.reverb(out, wet=0.8, rt=3.2, damp=6000)


def clank(seed):
    d = 0.6
    imp = np.zeros(A.N(d))
    imp[0], imp[A.N(0.012)] = 1.0, 0.6
    y = sum(A.reson(imp, f, 60) * g for f, g in zip((930, 1720, 2950, 4100), (1.0, 0.7, 0.5, 0.3))) * A.expdec(d, 0.12)
    y = y + A.bp(A.white(d, seed), 2000, 8000) * A.expdec(d, 0.01) * 0.3
    return y / (np.max(np.abs(y)) + 1e-9)


def soundtrack():
    D = DUR
    tl = A.tt(D)
    b = np.zeros((A.N(D) + A.N(8), 2))
    nature = np.clip(1 - (tl - 21.55) / 0.15, 0, 1)[:, None]
    A.place(b, crickets(D, 61) * nature, 0, 1.0)
    A.place(b, river_sound(D, 62) * nature, 0, 0.8)
    A.place(b, A.wind(D, 63, 0.5) * np.interp(tl, [0, 21.5, 22.5, 30], [0.25, 0.25, 0.5, 0.45])[:, None], 0, 0.6)
    A.place(b, A.drone(D, 64, 46.25) * np.interp(tl, [0, 11.5, 16.5, 21.5, 22.0, 27, 30], [0.15, 0.25, 0.35, 0.55, 0.7, 0.6, 0.0])[:, None], 0, 0.7)
    for i in range(1, NF):
        s0, s1 = STATES[i - 1], STATES[i]
        if abs(s1['v']) > 3 and math.floor((s1['phi'] - math.pi / 2) / math.pi) > math.floor((s0['phi'] - math.pi / 2) / math.pi):
            sx = to_screen(camera(s1['t'], i), 1.0, s1['x'], G0)[0]
            A.place(b, step_sound(500 + i, s1['run'] > 0), s1['t'], 0.42 if s1['run'] else 0.22, float(np.clip((sx - 960) / 960, -0.9, 0.9)))
    A.place(b, A.creak(1.4, 65), 12.5, 0.18)
    A.place(b, ghost_call(2.2, 66), 11.6, 0.95, 0.5)
    A.place(b, ghost_call(1.8, 67) * 0.5, 13.9, 0.5, 0.6)
    A.place(b, A.heartbeat(5.2, 70, 124, 68), 16.5, 0.6)
    A.place(b, A.reverse_swell(1.2, 69), 20.7, 0.6)
    A.place(b, A.stinger(3.0, 70), 21.9, 1.0)
    A.place(b, A.glitch(0.25, 71), 23.4, 0.35)
    A.place(b, A.whoosh(0.8, 72, 150, 1500), 23.35, 0.5)
    if LANT_HIT:
        A.place(b, clank(73), LANT_HIT, 0.5)
        A.place(b, clank(74) * 0.5, LANT_HIT + 0.13, 0.3)
    A.place(b, A.whoosh(1.4, 75, 300, 3000), 24.4, 0.4)
    A.place(b, A.whisper(1.6, 76), 24.5, 0.35)
    A.place(b, A.lantern_off(1.0, 77), 25.78, 0.5)
    A.place(b, A.stinger(2.4, 78, screech=0.0, boom=1.0), 27.6, 0.6)
    x = b[:A.N(D)] * (np.clip(tl / 0.6, 0, 1) * (1 - np.clip((tl - 29.2) / 0.8, 0, 1)))[:, None]
    return A.master(x, 0.89, 1.15)


def main():
    action = sys.argv[1]
    if action == 'test':
        out, ts = sys.argv[2], [float(v) for v in sys.argv[3:]]
        tiles = [cv2.resize(render(min(int(round(t * FPS)), NF - 1)), (480, 270), interpolation=cv2.INTER_AREA) for t in ts]
        cols = 3
        rows = (len(tiles) + cols - 1) // cols
        sheet = np.zeros((rows * 270, cols * 480, 3), np.uint8)
        for j, im in enumerate(tiles):
            sheet[(j // cols) * 270:(j // cols + 1) * 270, (j % cols) * 480:(j % cols + 1) * 480] = im
        cv2.imwrite(out, cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif action == 'still':
        cv2.imwrite(sys.argv[2], cv2.cvtColor(render(int(round(float(sys.argv[3]) * FPS))), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    elif action == 'render':
        out = sys.argv[2]
        tmp_v, tmp_a = out + '.video.mp4', out + '.audio.wav'
        A.save_wav(tmp_a, soundtrack())
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                              '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', tmp_v], stdin=subprocess.PIPE)
        for i in range(NF):
            p.stdin.write(render(i).tobytes())
        p.stdin.close()
        p.wait()
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp_v, '-i', tmp_a, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac',
                        '-b:a', '256k', '-shortest', '-movflags', '+faststart', out], check=True)
        os.remove(tmp_v)
        os.remove(tmp_a)


if __name__ == '__main__':
    main()
