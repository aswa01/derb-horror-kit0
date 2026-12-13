#!/usr/bin/env python3
"""Procedural cinematic Moroccan-derb night scene for the channel intro/outro of 'الدرب المظلم'.
Static layers (textures, lighting, fog weights) are built once with numpy;
every frame is composited by the C kernel in libderb.so, then OpenCV on uint8."""
import os
import sys
import math
import ctypes
import subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

KIT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(KIT, 'Cairo-900.ttf')
FM = os.path.join(KIT, 'Cairo-700.ttf')
FPS = 30
DUR = {'intro': 6.0, 'outro': 5.0}
WARM = np.array([1.0, 0.60, 0.26], np.float32)
RED = np.array([1.0, 0.15, 0.06], np.float32)
MOON = np.array([0.20, 0.27, 0.42], np.float32)
FOGC = np.array([0.040, 0.050, 0.070], np.float32)
LIME = np.array([0.72, 0.65, 0.54], np.float32)

_lib = ctypes.CDLL(os.path.join(KIT, 'libderb.so'))
_F = np.ctypeslib.ndpointer(dtype=np.float32, flags='C_CONTIGUOUS')
_U8 = np.ctypeslib.ndpointer(dtype=np.uint8, flags='C_CONTIGUOUS')
_I8 = np.ctypeslib.ndpointer(dtype=np.int8, flags='C_CONTIGUOUS')
_lib.scene_pass.argtypes = [ctypes.c_int, ctypes.c_int] + [_F] * 16 + [ctypes.c_void_p, _F, _U8]
_lib.scene_pass.restype = None
_lib.post_pass.argtypes = [ctypes.c_int, ctypes.c_int, _U8, _U8, _I8, ctypes.c_int, ctypes.c_int,
                           ctypes.c_int, ctypes.c_int, ctypes.c_float]
_lib.post_pass.restype = None


def sm(x):
    x = min(1.0, max(0.0, float(x)))
    return x * x * (3 - 2 * x)


def smv(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def frand(i, salt=0):
    return np.random.RandomState((i * 7919 + salt * 104729 + 17) % (2 ** 31)).rand()


def pnoise(h, w, feat, seed, big=None, sx=1.0, beta=2.0):
    """Periodic fbm noise (unit std). feat = smallest feature in px; sx>1 stretches horizontally."""
    r = np.random.RandomState(seed % (2 ** 31))
    F = np.fft.rfft2(r.randn(h, w).astype(np.float32))
    fy = np.fft.fftfreq(h).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(w).astype(np.float32)[None, :] * sx
    fr = np.sqrt(fx * fx + fy * fy)
    fr[0, 0] = 1.0
    amp = fr ** (-beta / 2) * np.exp(-(fr * feat) ** 2)
    if big:
        amp = amp * (1 - np.exp(-(fr * big) ** 2))
    amp[0, 0] = 0
    x = np.fft.irfft2(F * amp, s=(h, w)).astype(np.float32)
    x -= x.mean()
    x /= (x.std() + 1e-8)
    return x


class Cfg:
    pass


def config(W, H):
    c = Cfg()
    c.W, c.H = W, H
    c.vert = H > W
    c.aw, c.ch, c.Zf, c.Hm = 1.3, 1.6, 11.0, 9.0
    c.s0 = min(W, H) / 1080.0
    if c.vert:
        c.f = 950.0 * W / 1080
        c.cx, c.cy = W * 0.5, H * 0.47
        c.hL = [(0.0, 7.6), (4.2, 8.4), (7.4, 7.0)]
        c.hR = [(0.0, 8.2), (3.8, 7.3), (6.6, 8.6), (9.2, 7.4)]
        c.Hfar = 7.0
        c.beams = [(6.4, 5.7, 0.24), (9.0, 6.2, 0.20)]
        c.wires = [((-1.3, 6.9, 4.6), (1.3, 6.6, 6.8), 0.55), ((-1.3, 6.2, 7.6), (1.3, 6.5, 8.6), 0.35)]
    else:
        c.f = 1050.0 * H / 1080
        c.cx, c.cy = W * 0.5, H * 0.53
        c.hL = [(0.0, 6.4), (4.4, 6.9), (7.6, 6.0)]
        c.hR = [(0.0, 6.8), (3.6, 6.1), (6.8, 7.0), (9.2, 6.2)]
        c.Hfar = 6.0
        c.beams = [(7.2, 4.9, 0.24)]
        c.wires = [((-1.3, 5.9, 5.4), (1.3, 5.6, 7.4), 0.5)]
    c.Znw = max(0.6, 0.9 * c.f * c.aw / (W / 2))
    c.Znf = max(0.6, 0.9 * c.f * c.ch / (H - c.cy))
    c.ppm_w, c.ppm_f = 200.0, 230.0
    c.lant = np.array([1.02, 2.55, 3.4], np.float32)
    c.featL = [dict(t='door', z0=4.1, z1=5.05, y0=0.0, y1=2.25, col=[0.20, 0.13, 0.08]),
               dict(t='window', z0=6.2, z1=6.75, y0=2.5, y1=3.25),
               dict(t='door', z0=8.6, z1=9.3, y0=0.0, y1=2.0, col=[0.17, 0.20, 0.22]),
               dict(t='window', z0=5.3, z1=5.8, y0=4.4, y1=5.1)]
    c.featR = [dict(t='window', z0=2.6, z1=3.1, y0=3.9, y1=4.6),
               dict(t='door', z0=5.6, z1=6.55, y0=0.0, y1=2.3, col=[0.26, 0.16, 0.09]),
               dict(t='litwindow', z0=9.0, z1=9.45, y0=2.9, y1=3.5),
               dict(t='window', z0=7.5, z1=8.0, y0=4.6, y1=5.2)]
    c.expo, c.amb_gain, c.lant_gain = 2.25, 1.85, 2.6
    return c


def proj(c, X, Y, Z):
    return (c.cx + c.f * X / Z, c.cy - c.f * (Y - c.ch) / Z)


def hsteps(steps, Z):
    zs = np.array([s[0] for s in steps], np.float32)
    hs = np.array([s[1] for s in steps], np.float32)
    return hs[np.clip(np.searchsorted(zs, Z, side='right') - 1, 0, len(zs) - 1)]


# ------------------------------------------------------------------ textures (built once)
def bricks(TH, TW, ppm, seed):
    bw, bh = 0.25 * ppm, 0.07 * ppm
    yy, xx = np.mgrid[0:TH, 0:TW].astype(np.float32)
    row = np.floor(yy / bh)
    off = (row % 2) * 0.5 * bw
    col = np.floor((xx + off) / bw)
    u = ((xx + off) % bw) / bw
    v = (yy % bh) / bh
    mort = cv2.GaussianBlur(((u < 0.05) | (v < 0.14)).astype(np.float32), (0, 0), 0.8)
    h = np.sin(row.astype(np.float64) * 127.1 + col * 311.7 + seed) * 43758.5453
    rnd = (h - np.floor(h)).astype(np.float32)
    cc = np.stack([0.46 + 0.12 * rnd, 0.27 + 0.07 * rnd, 0.19 + 0.05 * rnd], -1)
    return cc * (1 - mort[..., None]) + np.array([0.50, 0.46, 0.40], np.float32) * mort[..., None]


def feature(alb, em, ft, Zn, Hm, ppm, r):
    TH, TW = alb.shape[:2]
    x0, x1 = int((ft['z0'] - Zn) * ppm), int((ft['z1'] - Zn) * ppm)
    ya, yb = int((Hm - ft['y1']) * ppm), int((Hm - ft['y0']) * ppm)
    fb = int(0.10 * ppm)
    X0, X1 = max(x0 - fb - 3, 0), min(x1 + fb + 3, TW)
    Y0, Y1 = max(ya - fb - 3, 0), min(yb + 3, TH)
    if X1 <= X0 or Y1 <= Y0:
        return
    sub, se = alb[Y0:Y1, X0:X1], em[Y0:Y1, X0:X1]
    h, w = sub.shape[:2]
    ox, oy, ww, hh = x0 - X0, ya - Y0, x1 - x0, yb - ya
    if ft['t'] == 'door':
        rad = ww / 2.0

        def shape(gr):
            m = np.zeros((h, w), np.uint8)
            pts = [(ox - gr, oy + hh), (ox - gr, oy + rad)]
            for a in np.linspace(math.pi, 2 * math.pi, 40):
                pts.append((ox + rad + (rad + gr) * math.cos(a), oy + rad + (rad + gr) * math.sin(a)))
            pts += [(ox + ww + gr, oy + rad), (ox + ww + gr, oy + hh)]
            cv2.fillPoly(m, [np.round(np.array(pts) * 16).astype(np.int32).reshape(-1, 1, 2)], 255, cv2.LINE_AA, shift=4)
            return m.astype(np.float32) / 255
        fm, dm = shape(fb), shape(0)
        sub[:] = sub * (1 - 0.65 * fm[..., None]) + LIME * (0.65 * fm[..., None])
        xs = np.arange(w, dtype=np.float32)[None, :]
        plank = (np.cos(2 * np.pi * (xs - ox) / (0.14 * ppm)) > 0.93).astype(np.float32)
        g = pnoise(h, w, 1.0, r.randint(1 << 30), big=40, sx=0.15)
        wood = np.array(ft.get('col', [0.24, 0.15, 0.09]), np.float32) * (0.86 + 0.10 * g[..., None]) * (1 - 0.35 * plank[..., None])
        yy = np.arange(h, dtype=np.float32)[:, None]
        wood = wood * (1 - 0.35 * np.exp(-np.clip(yy - oy, 0, None) / (0.25 * ppm)))[..., None]
        sub[:] = sub * (1 - dm[..., None]) + wood * dm[..., None]
    else:
        wm = np.zeros((h, w), np.float32)
        wm[oy:oy + hh, ox:ox + ww] = 1
        sill = np.zeros((h, w), np.float32)
        e = int(0.05 * ppm)
        sill[min(oy + hh, h - 1):min(oy + hh + max(2, e), h), max(ox - e, 0):min(ox + ww + e, w)] = 1
        sub[:] = sub * (1 - 0.7 * sill[..., None]) + LIME * (0.7 * sill[..., None])
        sub[:] = sub * (1 - wm[..., None]) + np.array([0.03, 0.025, 0.02], np.float32) * wm[..., None]
        bars = np.zeros((h, w), np.float32)
        step, bt = max(3, int(0.09 * ppm)), max(1, int(0.018 * ppm))
        for bx in range(ox + step // 2, ox + ww - 1, step):
            bars[oy:oy + hh, bx:bx + bt] = 1
        for fy_ in (0.33, 0.66):
            by = oy + int(hh * fy_)
            bars[by:by + bt, ox:ox + ww] = 1
        bars *= wm
        sub[:] = sub * (1 - bars[..., None]) + np.array([0.10, 0.09, 0.085], np.float32) * bars[..., None]
        if ft['t'] == 'litwindow':
            yy = np.arange(h, dtype=np.float32)[:, None]
            grad = 0.55 + 0.45 * np.clip((yy - oy) / max(hh, 1), 0, 1)
            se[:] = se + (WARM * 0.9) * (wm * (1 - bars) * grad)[..., None]


def wall_tex(Zn, Zf, Hm, ppm, seed, feats):
    TW, TH = int(round((Zf - Zn) * ppm)), int(round(Hm * ppm))
    r = np.random.RandomState(seed)
    nb = pnoise(TH, TW, ppm * 0.25, seed + 1, big=ppm * 3)
    nm = pnoise(TH, TW, ppm * 0.05, seed + 2, big=ppm * 0.6)
    nf = pnoise(TH, TW, 1.5, seed + 3, big=14)
    s = cv2.resize(pnoise(max(8, TH // 12), TW, 2.0, seed + 4, big=50), (TW, TH), interpolation=cv2.INTER_CUBIC)
    lum = 1 + 0.11 * nb + 0.05 * nm + 0.04 * nf - 0.07 * np.clip(s, 0, None)
    alb = np.array([0.58, 0.48, 0.37], np.float32) * lum[..., None]
    alb[..., 0] *= 1 + 0.025 * nm
    alb[..., 2] *= 1 - 0.03 * nb
    Y = np.linspace(Hm, 0, TH, dtype=np.float32)[:, None]
    alb *= (1 - (0.32 * np.exp(-Y / 0.7) + 0.25 * np.exp(-Y / 0.12)))[..., None]
    pn = pnoise(TH, TW, ppm * 0.15, seed + 5, big=ppm * 2.5)
    patch = smv((pn - 1.35) * 3.0) * (Y > 0.35)
    rim = np.clip(smv((pn - 1.15) * 3.0) - patch, 0, 1) * (Y > 0.35)
    alb *= (1 - 0.28 * rim)[..., None]
    if patch.max() > 0.01:
        br = bricks(TH, TW, ppm, seed + 6) * (1 + 0.06 * nf)[..., None]
        alb = alb * (1 - patch[..., None]) + br * patch[..., None]
    cr = np.zeros((TH, TW), np.float32)
    for _ in range(int((Zf - Zn) * Hm * 0.7)):
        x, y, a = r.rand() * TW, r.rand() * TH, r.rand() * 2 * np.pi
        pts = [(x, y)]
        for _ in range(r.randint(8, 30)):
            a += r.randn() * 0.5
            x += math.cos(a) * ppm * 0.03
            y += abs(math.sin(a)) * ppm * 0.03 + ppm * 0.01
            pts.append((x, y))
        cv2.polylines(cr, [np.array(pts, np.int32).reshape(-1, 1, 2)], False, 1.0, 1)
    alb *= (1 - 0.5 * np.clip(cv2.GaussianBlur(cr, (0, 0), 0.7), 0, 1))[..., None]
    em = np.zeros_like(alb)
    for ft in feats:
        feature(alb, em, ft, Zn, Hm, ppm, r)
    return np.clip(alb, 0, 1).astype(np.float32), em.astype(np.float32)


def floor_tex(Zn, Zf, aw, ppm, seed):
    TW, TH = int(round(2 * aw * ppm)), int(round((Zf - Zn) * ppm))
    r = np.random.RandomState(seed)
    cell = 0.17 * ppm
    G = np.stack(np.meshgrid(np.arange(cell / 2, TW, cell), np.arange(cell / 2, TH, cell)), -1).reshape(-1, 2)
    pts = G + (r.rand(*G.shape) - 0.5) * cell * 0.85
    yy, xx = np.mgrid[0:TH, 0:TW]
    d, idx = cKDTree(pts).query(np.stack([xx.ravel() + 0.5, yy.ravel() + 0.5], 1), k=2)
    d0 = d[:, 0].reshape(TH, TW).astype(np.float32)
    d1 = d[:, 1].reshape(TH, TW).astype(np.float32)
    i0 = idx[:, 0].reshape(TH, TW)
    gap = 1 - smv(((d1 - d0) / cell) / 0.10)
    rnd, tint = r.rand(len(pts)).astype(np.float32), r.rand(len(pts)).astype(np.float32)
    L, T = 0.27 + 0.13 * rnd[i0], tint[i0]
    col = np.stack([L * (1.0 + 0.06 * T), L * 0.95, L * (0.86 - 0.05 * T)], -1)
    n = pnoise(TH, TW, 1.5, seed + 1, big=20)
    col *= ((1 - 0.28 * np.clip(d0 / (cell * 0.6), 0, 1) ** 2) * (1 + 0.06 * n))[..., None]
    dirt = np.array([0.20, 0.16, 0.12], np.float32)
    col = col * (1 - 0.85 * gap[..., None]) + dirt * 0.55 * gap[..., None]
    dp = smv((pnoise(TH, TW, ppm * 0.1, seed + 2, big=ppm * 2) - 0.3) * 1.5) * 0.6
    col = col * (1 - dp[..., None]) + dirt * dp[..., None] * (0.9 + 0.1 * n[..., None])
    return np.clip(col, 0, 1).astype(np.float32)


def far_tex(c, seed):
    ppm = c.ppm_w
    alb, _ = wall_tex(-c.aw, c.aw, c.Hm, ppm, seed, [])
    TH, TW = alb.shape[:2]
    X = (-c.aw + (np.arange(TW, dtype=np.float32) + 0.5) / ppm)[None, :]
    Y = (c.Hm - (np.arange(TH, dtype=np.float32) + 0.5) / ppm)[:, None]
    Rr, yc, jw = 0.72, 1.95, 0.62
    d = np.sqrt(X ** 2 + (Y - yc) ** 2)

    def opening(gr):
        return (((d <= Rr + gr) & (Y >= yc - (Rr + gr) * 0.5)) | ((np.abs(X) <= jw + gr) & (Y <= yc))).astype(np.float32)
    o = cv2.GaussianBlur(opening(0.0), (0, 0), 0.8)
    ring = np.clip(cv2.GaussianBlur(opening(0.13), (0, 0), 0.8) - o, 0, 1)
    alb = alb * (1 - 0.7 * ring[..., None]) + LIME * (0.7 * ring[..., None])
    vl = (np.cos(np.arctan2(Y - yc, X) * 22) > 0.95).astype(np.float32) * ring * (Y > yc - 0.45)
    alb = alb * (1 - 0.35 * vl[..., None])
    ax, at, band = Rr + 0.30, yc + Rr + 0.24, 0.06
    outer = (np.abs(X) <= ax + band) & (Y <= at + band)
    inner = (np.abs(X) <= ax) & (Y <= at)
    al = cv2.GaussianBlur((outer & ~inner).astype(np.float32), (0, 0), 0.8)
    alb = alb * (1 - 0.6 * al[..., None]) + LIME * (0.6 * al[..., None])
    alb = alb * (1 - o[..., None]) + np.array([0.02, 0.015, 0.012], np.float32) * o[..., None]
    glow = np.exp(-(X ** 2) / (2 * 0.35 ** 2)) * np.exp(-((Y - 0.2) ** 2) / (2 * 0.9 ** 2))
    em = (RED * 0.85) * ((0.12 + 0.88 * glow) * o)[..., None]
    return alb.astype(np.float32), em.astype(np.float32)


def prefilter(tex, axis, zvals, sig_fn, nb=7):
    """Distance-dependent anisotropic blur so far texture is not aliased by the perspective."""
    zs = np.linspace(zvals.min(), zvals.max(), nb)
    vers = []
    for z in zs:
        sx, sy = sig_fn(z)
        vers.append(tex if max(sx, sy) < 0.35 else cv2.GaussianBlur(tex, (0, 0), sigmaX=max(sx, 0.05), sigmaY=max(sy, 0.05)))
    pos = np.interp(zvals, zs, np.arange(nb)).astype(np.float32)
    i0 = np.clip(np.floor(pos).astype(int), 0, nb - 2)
    fr = pos - i0
    out = np.empty_like(tex)
    for k in range(nb - 1):
        sel = np.where(i0 == k)[0]
        if len(sel) == 0:
            continue
        f_ = fr[sel]
        if axis == 1:
            shp = (1, -1) + (1,) * (tex.ndim - 2)
            out[:, sel] = vers[k][:, sel] * (1 - f_.reshape(shp)) + vers[k + 1][:, sel] * f_.reshape(shp)
        else:
            shp = (-1,) + (1,) * (tex.ndim - 1)
            out[sel] = vers[k][sel] * (1 - f_.reshape(shp)) + vers[k + 1][sel] * f_.reshape(shp)
    return out


def sky_layer(c):
    H, W = c.H, c.W
    yn = (np.arange(H, dtype=np.float32)[:, None] + 0.5) / H
    g = smv(yn / 0.5)
    sk = np.array([0.010, 0.013, 0.030], np.float32) * (1 - g[..., None]) + np.array([0.040, 0.048, 0.085], np.float32) * g[..., None]
    sk = np.broadcast_to(sk, (H, W, 3)).copy()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ms = 0.22 * max(W, H) * (1.0 if c.vert else 0.6)
    sk += MOON * 0.55 * np.exp(-((xx - 0.36 * W) ** 2 + (yy + 0.05 * H) ** 2) / (2 * ms * ms))[..., None]
    cl = smv(pnoise(H, W, 30, 51, big=500, sx=2.8) * 0.45 + 0.5)
    sk *= (0.7 + 0.6 * cl)[..., None]
    r = np.random.RandomState(52)
    for _ in range(int(160 * c.s0)):
        x, y = r.randint(W), r.randint(H)
        if cl[y, x] < 0.45:
            sk[y, x] += 0.25 + 0.5 * r.rand()
    return sk


# ------------------------------------------------------------------ antialiased shapes
def poly_mask(H, W, pts):
    pts = np.clip(np.asarray(pts, np.float64), -1e5, 1e5)
    x0, x1 = int(max(np.floor(pts[:, 0].min()) - 2, 0)), int(min(np.ceil(pts[:, 0].max()) + 3, W))
    y0, y1 = int(max(np.floor(pts[:, 1].min()) - 2, 0)), int(min(np.ceil(pts[:, 1].max()) + 3, H))
    if x1 - x0 < 1 or y1 - y0 < 1:
        return None
    m = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.fillPoly(m, [np.round((pts - [x0, y0]) * 16).astype(np.int32).reshape(-1, 1, 2)], 255, cv2.LINE_AA, shift=4)
    return (y0, y1, x0, x1), m.astype(np.float32) / 255


def line_mask(H, W, pts, thick):
    pts = np.clip(np.asarray(pts, np.float64), -1e5, 1e5)
    pad = int(thick) + 3
    x0, x1 = int(max(np.floor(pts[:, 0].min()) - pad, 0)), int(min(np.ceil(pts[:, 0].max()) + pad, W))
    y0, y1 = int(max(np.floor(pts[:, 1].min()) - pad, 0)), int(min(np.ceil(pts[:, 1].max()) + pad, H))
    if x1 - x0 < 1 or y1 - y0 < 1:
        return None
    m = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.polylines(m, [np.round((pts - [x0, y0]) * 16).astype(np.int32).reshape(-1, 1, 2)], False, 255,
                  max(1, int(round(thick))), cv2.LINE_AA, shift=4)
    return (y0, y1, x0, x1), m.astype(np.float32) / 255


def lantern_sprite(wpx, hpx):
    S = 3
    w, h = max(6, int(round(wpx * S))), max(6, int(round(hpx * S)))
    body, glass = np.zeros((h, w), np.uint8), np.zeros((h, w), np.uint8)
    cx, bw = w / 2.0, w * 0.42
    fin, dome_b, gt, gb, cb = 0.07 * h, 0.22 * h, 0.24 * h, 0.70 * h, 0.90 * h

    def P(lst):
        return np.round(np.array(lst) * 16).astype(np.int32).reshape(-1, 1, 2)

    def poly(img, lst, v=255):
        cv2.fillPoly(img, [P(lst)], v, cv2.LINE_AA, shift=4)
    lw = max(1, int(0.022 * w))
    cv2.ellipse(body, (int(cx), int(fin / 2)), (int(0.06 * w), max(1, int(fin / 2))), 0, 0, 360, 255, lw, cv2.LINE_AA)
    poly(body, [(cx - 0.07 * w, fin), (cx + 0.07 * w, fin), (cx + bw * 0.98, dome_b), (cx - bw * 0.98, dome_b)])
    poly(body, [(cx - bw * 1.04, dome_b), (cx + bw * 1.04, dome_b), (cx + bw * 1.04, gt), (cx - bw * 1.04, gt)])
    poly(body, [(cx - bw, gt), (cx + bw, gt), (cx + bw, gb), (cx - bw, gb)])
    poly(body, [(cx - bw * 1.04, gb), (cx + bw * 1.04, gb), (cx + bw * 1.04, gb + 0.02 * h), (cx - bw * 1.04, gb + 0.02 * h)])
    poly(body, [(cx - bw, gb + 0.02 * h), (cx + bw, gb + 0.02 * h), (cx + 0.05 * w, cb), (cx - 0.05 * w, cb)])
    cv2.line(body, (int(cx), int(cb)), (int(cx), h - 1), 255, lw * 2, cv2.LINE_AA)
    x0, x1, y0, y1 = cx - bw * 0.9, cx + bw * 0.9, gt + 0.015 * h, gb - 0.015 * h
    poly(glass, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    for k in range(5):
        cv2.ellipse(glass, (int(cx + (k - 2) * bw * 0.36), int((fin + dome_b) * 0.62)),
                    (max(1, int(0.03 * w)), max(1, int(0.02 * h))), 0, 0, 360, 255, -1, cv2.LINE_AA)
    for k in range(4):
        xk, yk = cx + (k - 1.5) * bw * 0.42, gb + 0.07 * h
        poly(glass, [(xk - 0.04 * w, yk), (xk + 0.04 * w, yk), (xk, yk + 0.08 * h)])
    lt = max(1, int(0.03 * w))
    cols, rows = 3, 4
    cw, chh = (x1 - x0) / cols, (y1 - y0) / rows
    for i in range(cols + 1):
        cv2.line(glass, (int(x0 + i * cw), int(y0)), (int(x0 + i * cw), int(y1)), 0, lt, cv2.LINE_AA)
    for j in range(rows + 1):
        cv2.line(glass, (int(x0), int(y0 + j * chh)), (int(x1), int(y0 + j * chh)), 0, lt, cv2.LINE_AA)
    for i in range(cols):
        for j in range(rows):
            mx, my = x0 + (i + 0.5) * cw, y0 + (j + 0.5) * chh
            rr = min(cw, chh) * 0.34
            sq = [(mx - rr, my - rr), (mx + rr, my - rr), (mx + rr, my + rr), (mx - rr, my + rr)]
            dm = [(mx, my - rr * 1.41), (mx + rr * 1.41, my), (mx, my + rr * 1.41), (mx - rr * 1.41, my)]
            cv2.polylines(glass, [P(sq)], True, 0, max(1, lt // 2 + 1), cv2.LINE_AA, shift=4)
            cv2.polylines(glass, [P(dm)], True, 0, max(1, lt // 2 + 1), cv2.LINE_AA, shift=4)
    size = (int(round(wpx)), int(round(hpx)))
    a = cv2.resize(body.astype(np.float32) / 255, size, interpolation=cv2.INTER_AREA)
    g = cv2.resize(glass.astype(np.float32) / 255, size, interpolation=cv2.INTER_AREA)
    return a, np.minimum(g, a)


FIG = [(0.00, 1.86), (0.07, 1.78), (0.12, 1.66), (0.14, 1.54), (0.18, 1.47), (0.25, 1.41), (0.285, 1.30),
       (0.30, 1.05), (0.315, 0.78), (0.33, 0.45), (0.345, 0.14), (0.35, 0.02), (0.31, 0.0),
       (-0.31, 0.0), (-0.35, 0.02), (-0.345, 0.14), (-0.33, 0.45), (-0.315, 0.78), (-0.30, 1.05),
       (-0.285, 1.30), (-0.25, 1.41), (-0.18, 1.47), (-0.14, 1.54), (-0.12, 1.66), (-0.08, 1.77), (-0.03, 1.84)]


def figure(c, Xw, Zw, rimside, eyes):
    """Hooded djellaba silhouette. Returns full-frame alpha, rim, emissive eyes, fogged colour."""
    (y0, y1, x0, x1), a = poly_mask(c.H, c.W, [proj(c, Xw + px, py, Zw) for px, py in FIG])
    A = np.zeros((c.H, c.W), np.float32)
    A[y0:y1, x0:x1] = cv2.GaussianBlur(a, (0, 0), 0.6)
    if rimside == 0:
        rim = cv2.GaussianBlur(np.clip(A - cv2.erode(A, np.ones((3, 3), np.uint8)), 0, 1), (0, 0), 0.8) * 1.6
    else:
        rim = np.clip(A - np.roll(A, -2, 1), 0, 1) * 0.9
    E = np.zeros((c.H, c.W, 3), np.float32)
    if eyes:
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        rr = max(1.1, c.f * 0.010 / Zw)
        for ex in (-0.036, 0.036):
            px, py = proj(c, Xw + ex, 1.585, Zw)
            d2 = (xx - px) ** 2 + (yy - py) ** 2
            E[y0:y1, x0:x1] += (2.4 * np.exp(-d2 / (2 * rr * rr)) + 0.45 * np.exp(-d2 / (2 * (4 * rr) ** 2)))[..., None] * RED
    col = FOGC * (1 - math.exp(-max(Zw - 2.0, 0) / 17.0))
    return A, rim.astype(np.float32), E, col.astype(np.float32)


# ------------------------------------------------------------------ static build
def build(c):
    H, W, f = c.H, c.W, c.f
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx + 0.5 - np.float32(c.cx), yy + 0.5 - np.float32(c.cy)
    del yy, xx
    BIG = np.float32(1e6)
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        Zl = np.where(dx < -1e-3, -c.aw * f / dx, BIG).astype(np.float32)
        Zr = np.where(dx > 1e-3, c.aw * f / dx, BIG).astype(np.float32)
        Zg = np.where(dy > 1e-3, c.ch * f / dy, BIG).astype(np.float32)
        Yl = (c.ch - dy * Zl / f).astype(np.float32)
        Yr = (c.ch - dy * Zr / f).astype(np.float32)
        Xg = (dx * Zg / f).astype(np.float32)
    Xf = (dx * c.Zf / f).astype(np.float32)
    Yf = (c.ch - dy * c.Zf / f).astype(np.float32)
    vl = (Zl <= c.Zf) & (Yl >= 0) & (Yl <= hsteps(c.hL, Zl))
    vr = (Zr <= c.Zf) & (Yr >= 0) & (Yr <= hsteps(c.hR, Zr))
    vg = (Zg <= c.Zf) & (np.abs(Xg) <= c.aw)
    vf = (np.abs(Xf) <= c.aw) & (Yf >= 0) & (Yf <= c.Hfar)
    Zs = np.stack([np.where(vl, Zl, BIG), np.where(vr, Zr, BIG), np.where(vg, Zg, BIG), np.where(vf, np.float32(c.Zf), BIG)])
    sid = np.argmin(Zs, 0).astype(np.int8)
    Z = Zs.min(0)
    del Zs
    sky = Z >= BIG
    sid[sky] = 4
    Z[sky] = 60.0
    X = np.select([sid == 0, sid == 1, sid == 2, sid == 3],
                  [np.full_like(dx, -c.aw), np.full_like(dx, c.aw), Xg, Xf], 0).astype(np.float32)
    Y = np.select([sid == 0, sid == 1, sid == 2, sid == 3], [Yl, Yr, np.zeros_like(dx), Yf], 50.0).astype(np.float32)

    def rs(m):
        return 0.5 * math.sqrt(max(m * m - 1.0, 0.0))
    texL, emL = wall_tex(c.Znw, c.Zf, c.Hm, c.ppm_w, 11, c.featL)
    texR, emR = wall_tex(c.Znw, c.Zf, c.Hm, c.ppm_w, 23, c.featR)
    zc = c.Znw + (np.arange(texL.shape[1], dtype=np.float32) + 0.5) / c.ppm_w

    def swf(z):
        return rs(c.ppm_w / (f * c.aw / z ** 2)), rs(c.ppm_w / (f / z))
    texL, texR = prefilter(texL, 1, zc, swf), prefilter(texR, 1, zc, swf)
    if emL.max() > 0:
        emL = prefilter(emL, 1, zc, swf)
    if emR.max() > 0:
        emR = prefilter(emR, 1, zc, swf)
    texG = floor_tex(c.Znf, c.Zf, c.aw, c.ppm_f, 31)
    zr = c.Zf - (np.arange(texG.shape[0], dtype=np.float32) + 0.5) / c.ppm_f

    def sff(z):
        return rs(c.ppm_f / (f / z)), rs(c.ppm_f / (f * c.ch / z ** 2))
    texG = prefilter(texG, 0, zr, sff)
    texF, emF = far_tex(c, 41)
    sF = rs(c.ppm_w * c.Zf / f)
    if sF > 0.3:
        texF, emF = cv2.GaussianBlur(texF, (0, 0), sF), cv2.GaussianBlur(emF, (0, 0), sF)

    def samp(tex, u, v):
        h, w = tex.shape[:2]
        return cv2.remap(tex, np.clip(u, 0, w - 1).astype(np.float32), np.clip(v, 0, h - 1).astype(np.float32), cv2.INTER_LINEAR)
    alb = np.zeros((H, W, 3), np.float32)
    em = np.zeros((H, W, 3), np.float32)
    emA = np.zeros((H, W, 3), np.float32)
    for s_id, tex, emt, u, v in ((0, texL, emL, (Zl - c.Znw) * c.ppm_w, (c.Hm - Yl) * c.ppm_w),
                               (1, texR, emR, (Zr - c.Znw) * c.ppm_w, (c.Hm - Yr) * c.ppm_w),
                               (2, texG, None, (Xg + c.aw) * c.ppm_f, (c.Zf - Zg) * c.ppm_f),
                               (3, texF, emF, (Xf + c.aw) * c.ppm_w, (c.Hm - Yf) * c.ppm_w)):
        m = sid == s_id
        if not m.any():
            continue
        alb[m] = samp(tex, u, v)[m]
        if emt is not None and emt.max() > 0:
            (emA if s_id == 3 else em)[m] = samp(emt, u, v)[m]
    del Zl, Zr, Zg, Yl, Yr, Xg, Xf, Yf, texL, texR, texG, texF

    # lighting: hanging lantern (with pierced-metal pattern), red glow behind the arch, moonlight
    Nx = np.where(sid == 0, 1.0, np.where(sid == 1, -1.0, 0.0)).astype(np.float32)
    Ny = (sid == 2).astype(np.float32)
    Nz = -(sid == 3).astype(np.float32)
    L = c.lant
    Vx, Vy, Vz = L[0] - X, L[1] - Y, L[2] - Z
    d2 = Vx * Vx + Vy * Vy + Vz * Vz
    d = np.sqrt(d2) + 1e-6
    ndl = np.clip((Nx * Vx + Ny * Vy + Nz * Vz) / d, 0, 1)
    pat = (0.5 + 0.5 * np.cos(np.arctan2(-Vz, -Vx) * 16)) * (0.5 + 0.5 * np.cos(np.arcsin(np.clip(-Vy / d, -1, 1)) * 12))
    gw = np.clip(1 - np.abs(Vy / d) * 1.25, 0, 1)   # pattern fades when the light points straight down
    Il = ndl / (1.0 + d2 / 0.85 ** 2) * (1 + (0.5 + 0.7 * smv((pat - 0.15) / 0.5) - 1) * gw)
    Il[sky] = 0
    Rx, Ry, Rz = 0.0 - X, 0.85 - Y, c.Zf + 0.25 - Z
    rd2 = Rx * Rx + Ry * Ry + Rz * Rz
    Ir = np.clip((Nx * Rx + Ny * Ry + Nz * Rz) / (np.sqrt(rd2) + 1e-6), 0, 1) / (1.0 + rd2 / 1.1 ** 2)
    Ir[sky] = 0
    amb = np.zeros((H, W), np.float32)
    amb = np.where(sid <= 1, 0.10 + 0.32 * np.clip(Y / 7.5, 0, 1) ** 1.4, amb)
    amb = np.where(sid == 2, 0.16 + 0.10 * (1 - np.abs(X) / c.aw), amb)
    amb = np.where(sid == 3, 0.09 + 0.18 * np.clip(Y / 7.0, 0, 1) ** 1.4, amb)
    ao = np.ones((H, W), np.float32)
    ao = np.where(sid <= 1, 1 - 0.55 * np.exp(-np.clip(Y, 0, None) / 0.35), ao)
    ao = np.where(sid == 2, 1 - 0.55 * np.exp(-(c.aw - np.abs(X)) / 0.3), ao)
    amb = (amb * ao).astype(np.float32)
    A1 = alb * (amb[..., None] * MOON * c.amb_gain + Ir[..., None] * RED * 0.8)
    A2 = alb * (Il[..., None] * WARM * c.lant_gain)
    sk = sky_layer(c)
    A1[sky] = sk[sky]
    A2[sky] = 0
    del alb, sk, Vx, Vy, Vz, d2, d, ndl, pat, Il, Rx, Ry, Rz, rd2, Ir, amb, ao, Nx, Ny, Nz

    def paint(box, a, v1, v2, zval, yval):
        y0, y1, x0, x1 = box
        aa = a[..., None]
        A1[y0:y1, x0:x1] = A1[y0:y1, x0:x1] * (1 - aa) + np.asarray(v1, np.float32) * aa
        A2[y0:y1, x0:x1] = A2[y0:y1, x0:x1] * (1 - aa) + np.asarray(v2, np.float32) * aa
        em[y0:y1, x0:x1] *= (1 - aa)
        emA[y0:y1, x0:x1] *= (1 - aa)
        sel = a > 0.5
        Z[y0:y1, x0:x1][sel] = zval
        Y[y0:y1, x0:x1][sel] = yval
        sky[y0:y1, x0:x1][sel] = False
        sid[y0:y1, x0:x1][sel] = 5

    def face_light(Pc, n):
        V = c.lant - np.asarray(Pc, np.float32)
        dd = float(np.sqrt((V ** 2).sum()))
        return max(0.0, float(np.dot(n, V)) / dd) / (1 + dd * dd / 0.85 ** 2)
    wood = np.array([0.16, 0.10, 0.06], np.float32)
    for (Zb, Yb, th) in c.beams:
        faces = [([(-c.aw, Yb, Zb + 0.22), (c.aw, Yb, Zb + 0.22), (c.aw, Yb, Zb), (-c.aw, Yb, Zb)], (0, -1, 0), (0, Yb, Zb + 0.11), 0.7),
                 ([(-c.aw, Yb, Zb), (c.aw, Yb, Zb), (c.aw, Yb + th, Zb), (-c.aw, Yb + th, Zb)], (0, 0, -1), (0, Yb + th / 2, Zb), 1.0)]
        for pts3, n, Pc, shade in faces:
            pm = poly_mask(H, W, [proj(c, *p) for p in pts3])
            if pm is None:
                continue
            li = face_light(Pc, np.array(n, np.float32))
            paint(pm[0], pm[1], wood * MOON * c.amb_gain * 0.12 * shade, wood * WARM * c.lant_gain * li, Zb, Yb)
    for (p0, p1, sag) in c.wires:
        P0, P1 = np.array(p0, np.float32), np.array(p1, np.float32)
        pts = []
        for s in np.linspace(0, 1, 80):
            P = (1 - s) * P0 + s * P1
            P[1] -= sag * 4 * s * (1 - s)
            pts.append(proj(c, *P))
        zmid = float(P0[2] + P1[2]) / 2
        lm = line_mask(H, W, pts, max(1.2, f * 0.012 / zmid))
        if lm is not None:
            paint(lm[0], lm[1], np.array([0.004, 0.004, 0.006]), np.zeros(3), zmid, float(P0[1]))
    Lx, Ly, Lz = [float(v) for v in c.lant]
    arm, top = Ly + 0.55, Ly + 0.29
    iron = np.array([0.012, 0.011, 0.010])
    lm = line_mask(H, W, [proj(c, c.aw, arm, Lz), proj(c, Lx + 0.03, arm, Lz), proj(c, Lx, arm - 0.05, Lz), proj(c, Lx, top, Lz)],
                   max(1.5, f * 0.022 / Lz))
    if lm is not None:
        paint(lm[0], lm[1], iron, WARM * 0.05, Lz, arm)

    # static fog + edge antialiasing between surfaces
    aS = np.where(sky, 0.0, 1 - np.exp(-np.clip(Z - 2.0, 0, None) / 17.0)).astype(np.float32)[..., None]
    B1 = A1 * (1 - aS) + FOGC * aS
    B2 = A2 * (1 - aS)
    BEw = em * (1 - 0.6 * aS)
    BEa = emA * (1 - 0.6 * aS)
    del A1, A2, aS
    sidp = sid.astype(np.int16)
    e = np.zeros((H, W), np.uint8)
    e[:, 1:] |= (sidp[:, 1:] != sidp[:, :-1]).astype(np.uint8)
    e[1:, :] |= (sidp[1:, :] != sidp[:-1, :]).astype(np.uint8)
    m = cv2.GaussianBlur(cv2.dilate(e, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1.0)[..., None]
    for arr in (B1, B2, BEw, BEa):
        bl = cv2.GaussianBlur(arr, (0, 0), 0.8)
        arr *= (1 - m)
        arr += bl * m

    S = {}
    S['B1'], S['B2'], S['BEw'], S['BEa'] = [np.ascontiguousarray(a, np.float32) for a in (B1, B2, BEw, BEa)]
    # lantern sprite
    wpx, hpx = f * 0.30 / Lz, f * 0.56 / Lz
    la, lg = lantern_sprite(wpx, hpx)
    lx, ly = proj(c, Lx, Ly, Lz)
    LA, LG = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    X0, Y0 = int(round(lx - la.shape[1] / 2)), int(round(ly - 0.47 * la.shape[0]))
    xa, ya = max(X0, 0), max(Y0, 0)
    xb, yb = min(X0 + la.shape[1], W), min(Y0 + la.shape[0], H)
    LA[ya:yb, xa:xb] = la[ya - Y0:yb - Y0, xa - X0:xb - X0]
    LG[ya:yb, xa:xb] = lg[ya - Y0:yb - Y0, xa - X0:xb - X0]
    S['LA'], S['LG'] = LA, LG
    # figures: one far inside the arch (seen only through the opening), one close with glowing eyes
    AF, RF, _, colF = figure(c, 0.05, 11.4, 0, False)
    openm = cv2.GaussianBlur(((sid == 3) & (BEa[..., 0] > 0.05)).astype(np.float32), (0, 0), 0.7)
    S['AF'], S['RF'] = np.ascontiguousarray(AF * openm), np.ascontiguousarray(RF * openm)
    AN, RN, EN, colN = figure(c, -0.25, 5.2, 1, True)
    S['AN'], S['RN'], S['EN'] = AN, RN, np.ascontiguousarray(EN)
    # dynamic fog weights, drifting noise, lantern scatter and bloom
    wg = np.exp(-np.clip(Y, 0, None) / 0.45) * (1 - np.exp(-Z / 2.5))
    wg[sky] = 0
    wm = 0.22 * (1 - np.exp(-Z / 7.0))
    wm[sky] = 0.04
    S['WF'] = np.ascontiguousarray((wg * (0.80 if c.vert else 0.62) + wm).astype(np.float32))
    S['N1'] = pnoise(H, W, 70 * c.s0, 61, big=700 * c.s0, sx=2.4)
    S['N2'] = pnoise(H, W, 28 * c.s0, 62, big=260 * c.s0, sx=1.8)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = (xx - lx) ** 2 + (yy - ly) ** 2
    S['GS'] = np.exp(-r2 / (2 * (3.2 * wpx) ** 2)).astype(np.float32)
    S['GB'] = (0.9 * np.exp(-r2 / (2 * (0.38 * wpx) ** 2)) + 0.30 * np.exp(-r2 / (2 * (1.6 * wpx) ** 2))).astype(np.float32)
    u, v = (xx + 0.5) / W * 2 - 1, (yy + 0.5) / H * 2 - 1
    S['vig'] = np.ascontiguousarray(((1 - 0.55 * smv((np.sqrt(u * u + v * v) - 0.45) / 0.95)) * 255).astype(np.uint8))
    del yy, xx, r2, u, v
    g = cv2.resize(np.random.RandomState(77).randn(512, 512).astype(np.float32), (1024, 1024), interpolation=cv2.INTER_LINEAR)
    S['grain'] = np.ascontiguousarray(np.clip(g * 6.0, -40, 40).astype(np.int8))
    S['gw'] = S['gh'] = 1024
    r = np.random.RandomState(5)
    n = 70
    S['dust'] = (np.stack([r.uniform(-1.2, 1.2, n), r.uniform(0.6, 4.3, n), r.uniform(2.2, 6.5, n)], 1).astype(np.float32),
                 np.stack([r.uniform(-0.06, 0.06, n), r.uniform(-0.02, 0.05, n), r.uniform(-0.05, 0.05, n)], 1).astype(np.float32),
                 r.uniform(0, 6.28, n).astype(np.float32))
    P = np.zeros(40, np.float32)
    P[9:12], P[12:15], P[15:18] = colF, RED * 0.9, colN
    P[21:24], P[24:27], P[27:30], P[30:33] = WARM, [0.095, 0.11, 0.135], [0.012, 0.010, 0.009], [-0.004, 0.003, 0.012]
    P[33], P[34], P[35], P[36] = 2.6, 0.70, 0.85, 1.4
    S['P'] = P
    S['buf'] = np.zeros((H, W, 3), np.uint8)
    S['zc'] = (float(c.cx), float(proj(c, 0.0, 1.3, c.Zf)[1]))
    return S


# ------------------------------------------------------------------ text
def text_alpha(txt, font, size):
    f = ImageFont.truetype(font, size, layout_engine=ImageFont.Layout.RAQM)
    b = f.getbbox(txt, direction='rtl', language='ar')
    im = Image.new('L', (b[2] - b[0] + 4, b[3] - b[1] + 4), 0)
    ImageDraw.Draw(im).text((2 - b[0], 2 - b[1]), txt, font=f, fill=255, direction='rtl', language='ar')
    return np.array(im, np.float32) / 255


def fit_alpha(txt, font, maxw, s0):
    s = int(s0)
    while True:
        a = text_alpha(txt, font, s)
        if a.shape[1] <= maxw or s <= 20:
            return a, s
        s -= 4


def tagline_alpha(p1, p2, font, size):
    """Two phrases joined by three drawn dots (the Arabic subset of the font has no '.')."""
    f = ImageFont.truetype(font, size, layout_engine=ImageFont.Layout.RAQM)
    asc, desc = f.getmetrics()
    l1 = f.getlength(p1, direction='rtl', language='ar')
    l2 = f.getlength(p2, direction='rtl', language='ar')
    dr, gap, step = size * 0.075, size * 0.28, size * 0.30
    dots_w = 2 * step + 2 * dr
    Wt, Ht = int(l1 + l2 + dots_w + 2 * gap + 8), int(asc + desc + 8)
    im = Image.new('L', (Wt, Ht), 0)
    dd = ImageDraw.Draw(im)
    base = 4 + asc
    dd.text((Wt - 4, base), p1, font=f, fill=255, anchor='rs', direction='rtl', language='ar')
    xr = Wt - 4 - l1 - gap
    for k in range(3):
        cxk = xr - dr - k * step
        dd.ellipse([cxk - dr, base - dr * 2.2, cxk + dr, base - dr * 0.2], fill=255)
    dd.text((xr - dots_w - gap, base), p2, font=f, fill=255, anchor='rs', direction='rtl', language='ar')
    a = np.array(im, np.float32) / 255
    ys, xs = np.nonzero(a > 0.02)
    return a[max(ys.min() - 2, 0):ys.max() + 3, max(xs.min() - 2, 0):xs.max() + 3]


def make_layer(a, col, gcol, gamt, size, wear_seed=None, shk=0.75):
    if wear_seed is not None:
        h, w = a.shape
        wear = np.clip(0.70 + 0.18 * pnoise(h, w, 2.5, wear_seed, big=20) + 0.22 * pnoise(h, w, 9, wear_seed + 1, big=90), 0, 1)
        wear = 0.80 + 0.20 * smv((wear - 0.15) / 0.55)
        r = np.random.RandomState(wear_seed)
        sc = np.zeros((h, w), np.float32)
        for _ in range(6):
            y, x0 = r.randint(h), r.randint(w)
            cv2.line(sc, (x0, y), (x0 + r.randint(w // 6, w // 2), y + r.randint(-h // 6, h // 6 + 1)), 1.0, 1)
        a = a * wear * (1 - 0.55 * sc)
    M = int(size * 0.45) + 4
    th, tw = a.shape
    a = np.pad(a, M)
    q = cv2.resize(a, (max(2, a.shape[1] // 4), max(2, a.shape[0] // 4)), interpolation=cv2.INTER_AREA)
    g = cv2.resize(cv2.GaussianBlur(q, (0, 0), size * 0.16 / 4), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
    g = g + cv2.GaussianBlur(a, (0, 0), size * 0.05) * 0.6
    s = np.roll(cv2.GaussianBlur(a, (0, 0), size * 0.06), int(size * 0.035), 0)
    return dict(a=a.astype(np.float32), g=g.astype(np.float32), s=np.clip(s * 1.4, 0, 1).astype(np.float32),
                col=np.array(col, np.float32), gcol=np.array(gcol, np.float32), gamt=gamt, shk=shk, th=th, tw=tw)


def ornament(length, s, col):
    h, w = int(26 * s) + 4, int(length) + 8
    m = np.zeros((h, w), np.uint8)
    cy, cxm = h / 2.0, w / 2.0
    t = max(1, int(round(1.6 * s)))

    def p(x, y):
        return (int(round(x * 16)), int(round(y * 16)))
    cv2.line(m, p(4, cy), p(cxm - 14 * s, cy), 255, t, cv2.LINE_AA, shift=4)
    cv2.line(m, p(cxm + 14 * s, cy), p(w - 4, cy), 255, t, cv2.LINE_AA, shift=4)
    dd = 8 * s
    cv2.fillPoly(m, [np.array([p(cxm, cy - dd), p(cxm + dd, cy), p(cxm, cy + dd), p(cxm - dd, cy)], np.int32).reshape(-1, 1, 2)],
                 255, cv2.LINE_AA, shift=4)
    for sx in (-1, 1):
        cv2.circle(m, p(cxm + sx * 20 * s, cy), int(round(2.6 * s * 16)), 255, -1, cv2.LINE_AA, shift=4)
    return make_layer(m.astype(np.float32) / 255, col, col, 0.25, 30 * s, None, 0.5)


TITLE_COL, GLOW_RED, GOLD = (0.94, 0.91, 0.86), (0.80, 0.07, 0.04), (0.88, 0.71, 0.40)


def build_text(c, mode):
    s = c.s0
    T = {}
    if mode == 'intro':
        a, sz = fit_alpha(os.environ.get('DERB_TITLE', 'الدرب المظلم'), FB, 0.86 * c.W if c.vert else 0.56 * c.W, 230 * s if c.vert else 215 * s)
        T['title'] = make_layer(a, TITLE_COL, GLOW_RED, 0.95, sz, wear_seed=71)
        tsz = int(56 * s if c.vert else 60 * s)
        T['tag'] = make_layer(tagline_alpha(os.environ.get('DERB_TAG_A', 'كل درب فيه حكاية'), os.environ.get('DERB_TAG_B', 'وبعضها لا تُنسى'), FM, tsz), GOLD, (0.55, 0.36, 0.10), 0.35, tsz, None, 0.65)
        T['orn'] = ornament(0.40 * c.W if c.vert else 0.24 * c.W, s, GOLD)
        order, top = [('title', 0), ('orn', int(20 * s)), ('tag', int(18 * s))], (0.115 * c.H if c.vert else 0.36 * c.H)
    else:
        a, sz = fit_alpha(os.environ.get('DERB_OUT1', 'اشترك'), FB, 0.62 * c.W if c.vert else 0.30 * c.W, 196 * s if c.vert else 180 * s)
        T['l1'] = make_layer(a, TITLE_COL, GLOW_RED, 0.95, sz, wear_seed=72)
        a2, sz2 = fit_alpha(os.environ.get('DERB_OUT2', 'قبل أن يُغلق الدرب'), FM, 0.84 * c.W if c.vert else 0.50 * c.W, 78 * s if c.vert else 84 * s)
        T['l2'] = make_layer(a2, (0.91, 0.89, 0.85), GLOW_RED, 0.30, sz2, None, 0.7)
        a3, sz3 = fit_alpha(os.environ.get('DERB_OUT3', 'حكايات جديدة كل أسبوع'), FM, 0.80 * c.W if c.vert else 0.45 * c.W, 54 * s if c.vert else 58 * s)
        T['l3'] = make_layer(a3, GOLD, (0.55, 0.36, 0.10), 0.35, sz3, None, 0.65)
        T['orn'] = ornament(0.36 * c.W if c.vert else 0.22 * c.W, s, GOLD)
        order, top = [('l1', 0), ('l2', int(4 * s)), ('orn', int(16 * s)), ('l3', int(14 * s))], (0.072 * c.H if c.vert else 0.37 * c.H)
    y = top
    for name, gap in order:
        y += gap
        T[name]['cx'], T[name]['cy'] = c.W / 2.0, y + T[name]['th'] / 2.0
        y += T[name]['th']
    return T


def comp_layer(img, Ly, cxp, cyp, vis, ca=0, scale=1.0, blur=0.0, reveal=None, gmul=1.0):
    if vis <= 0.002:
        return
    a, g, s = Ly['a'], Ly['g'], Ly['s']
    if abs(scale - 1.0) > 1e-3:
        nw, nh = max(2, int(a.shape[1] * scale)), max(2, int(a.shape[0] * scale))
        a, g, s = [cv2.resize(z, (nw, nh), interpolation=cv2.INTER_LINEAR) for z in (a, g, s)]
    if blur > 0.3:
        a = cv2.GaussianBlur(a, (0, 0), blur)
    if reveal is not None:
        hw = a.shape[1] / 2.0
        rm = smv((reveal * hw - np.abs(np.arange(a.shape[1], dtype=np.float32) - hw)) / 6.0 + 0.5)[None, :]
        a, g, s = a * rm, g * rm, s * rm
    h, w = a.shape
    H, W = img.shape[:2]
    X0, Y0 = int(round(cxp - w / 2)), int(round(cyp - h / 2))
    bx0, by0, bx1, by1 = max(0, X0), max(0, Y0), min(W, X0 + w), min(H, Y0 + h)
    if bx1 <= bx0 or by1 <= by0:
        return
    ax0, ay0 = bx0 - X0, by0 - Y0
    ac = a[ay0:ay0 + by1 - by0, ax0:ax0 + bx1 - bx0]
    gc = g[ay0:ay0 + by1 - by0, ax0:ax0 + bx1 - bx0]
    sc = s[ay0:ay0 + by1 - by0, ax0:ax0 + bx1 - bx0]
    reg = img[by0:by1, bx0:bx1].astype(np.float32) / 255
    reg *= (1 - Ly['shk'] * vis * sc)[..., None]
    reg += (vis * Ly['gamt'] * gmul) * gc[..., None] * Ly['gcol']
    A = (np.stack([np.roll(ac, ca, 1), ac, np.roll(ac, -ca, 1)], -1) if ca else ac[..., None]) * vis
    reg = reg * (1 - A) + Ly['col'] * A
    img[by0:by1, bx0:bx1] = np.clip(reg * 255 + 0.5, 0, 255).astype(np.uint8)


def flick(u):
    seq = (1, 0, 0.7, 1, 0, 0, 1, 0.3, 1, 1, 0, 1, 1, 1)
    if u < 0:
        return 0.0
    j = int(u * FPS)
    return float(seq[j]) if j < len(seq) else 1.0


def draw_texts(img, T, t, mode, c, k, Pp):
    s0, tf = c.s0, Pp['tfade']
    if tf <= 0.003:
        return
    gm = 0.8 + 0.2 * min(k, 1.3)
    big, small = ('title', None) if mode == 'intro' else ('l1', None)
    t_big = 3.32 if mode == 'intro' else 0.55
    u = t - t_big
    if u >= 0:
        L = T[big]
        comp_layer(img, L, L['cx'], L['cy'], flick(u) * tf, int(round((10 * (1 - sm(u / 0.5)) + 1) * s0)),
                   1.06 - 0.06 * sm(u / 0.5), gmul=gm)
    if mode == 'intro':
        steps = [('orn', 3.82, None), ('tag', 3.95, 6)]
    else:
        steps = [('l2', 1.05, 5), ('orn', 1.20, None), ('l3', 1.40, 5)]
    for name, t0, bl in steps:
        u = t - t0
        if u < 0:
            continue
        L = T[name]
        if bl is None:
            comp_layer(img, L, L['cx'], L['cy'], sm(u / 0.3) * tf, reveal=sm(u / 0.5))
        else:
            v = sm(u / 0.55)
            comp_layer(img, L, L['cx'], L['cy'], v * tf, blur=bl * s0 * (1 - v))


# ------------------------------------------------------------------ timeline
def lantern_k(i, t, mode):
    k = 1.0 + 0.07 * math.sin(2 * math.pi * 1.7 * t) + 0.05 * math.sin(2 * math.pi * 4.3 * t + 1.1) \
        + 0.05 * math.sin(2 * math.pi * 7.9 * t + 2.3) + (frand(i, 3) - 0.5) * 0.10
    if frand(i, 4) < 0.03:
        k *= 0.65
    if mode == 'intro':
        if 2.12 <= t < 2.22:
            k *= 0.35
        if 2.90 <= t < 3.12:
            k = 0.0
        if 3.12 <= t < 3.22:
            k *= 1.3
    else:
        if 3.70 <= t < 3.80:
            k *= 0.4
        if t >= 4.05:
            k = 0.0
    return max(k, 0.0)


def params(i, t, mode, c):
    p = {}
    shx = 2.0 * math.sin(2 * math.pi * 0.31 * t) + 1.2 * math.sin(2 * math.pi * 0.77 * t + 1.3)
    shy = 1.6 * math.sin(2 * math.pi * 0.43 * t + 0.5) + 1.0 * math.sin(2 * math.pi * 0.97 * t + 2.0)
    rot = 0.10 * math.sin(2 * math.pi * 0.23 * t)
    J = 0.0
    if mode == 'intro':
        g = sm(t / 0.5)
        if 2.90 <= t < 3.12:
            g *= 0.42
        if t >= 3.30:
            g *= 1 - 0.60 * sm((t - 3.30) / 0.30)
        fo = 1 - sm((t - 5.35) / 0.60)
        g *= fo
        if t < 2.9:
            z = 1 + 0.15 * sm(t / 2.9)
        elif t < 3.12:
            z = 1.15
        else:
            z = 1.15 + 0.06 * math.exp(-(t - 3.12) / 0.12) + 0.07 * sm((t - 3.12) / 2.8)
            J = 12 * c.s0 * math.exp(-(t - 3.12) / 0.10)
        p['blur'] = 0.85 * sm((t - 3.30) / 0.35) if t >= 3.30 else 0.0
        p['flash'] = 0.55 * math.exp(-(t - 3.12) / 0.05) if t >= 3.12 else 0.0
        p['glitch'] = (1 - (t - 3.12) / 0.20) if 3.12 <= t < 3.32 else 0.0
        p['far'] = sm((t - 1.30) / 0.55) if t < 2.90 else 0.0
        p['near'] = (1.0 if t < 3.55 else 1 - sm((t - 3.55) / 0.5)) if t >= 3.12 else 0.0
        p['arch'] = (0.85 + 0.15 * math.sin(2 * math.pi * 0.55 * t)) * (1.15 if t >= 3.12 else 1.0)
        p['win'] = 1.0
        p['tfade'] = fo
    else:
        g = sm(t / 0.4)
        if t >= 0.5:
            g *= 1 - 0.50 * sm((t - 0.5) / 0.4)
        if t >= 4.05:
            g *= 0.45
        g *= 1 - sm((t - 4.30) / 0.45)
        z = 1 + 0.06 * t / 5.0
        p['blur'] = 0.7 * sm((t - 0.5) / 0.5)
        p['flash'], p['glitch'] = 0.0, 0.0
        p['far'] = sm((t - 0.35) / 0.8) if t < 4.05 else 0.0
        p['near'] = 0.0
        p['arch'] = (0.9 + 0.1 * math.sin(2 * math.pi * 0.5 * t)) * (0.35 if t >= 4.05 else 1.0)
        p['win'] = 0.0 if t >= 4.22 else 1.0
        p['tfade'] = 1 - sm((t - 4.08) / 0.35)
    if J > 0:
        a = frand(i, 9) * 2 * math.pi
        shx += J * math.cos(a)
        shy += J * math.sin(a)
    p.update(g=g, z=z, jx=shx * c.s0, jy=shy * c.s0, rot=rot)
    return p


def dust_layer(c, D, t, k):
    P0, V, ph = D
    P = P0 + V * t + 0.05 * np.sin(t * 0.7 + P0 * 3.0)
    b = 0.9 * k / (1 + ((P - c.lant) ** 2).sum(1)) * (0.55 + 0.45 * np.sin(t * 2.3 + ph))
    lay = np.zeros((c.H, c.W), np.uint8)
    for j in range(len(P)):
        X, Y, Z = (float(v) for v in P[j])
        if Z < 0.5 or b[j] < 0.02:
            continue
        x, y = proj(c, X, Y, Z)
        if 0 <= x < c.W and 0 <= y < c.H:
            cv2.circle(lay, (int(x * 16), int(y * 16)), max(16, int(c.f * 0.006 / Z * 16)), int(min(255, b[j] * 255)), -1, cv2.LINE_AA, shift=4)
    return lay


def do_glitch(img, st, i):
    r = np.random.RandomState(1000 + i)
    H = img.shape[0]
    o = int(2 + 16 * st)
    y = img.copy()
    y[..., 0] = np.roll(img[..., 0], o, 1)
    y[..., 2] = np.roll(img[..., 2], -o, 1)
    for _ in range(int(3 + 8 * st)):
        yy, hh = r.randint(0, H - 40), r.randint(6, max(7, int(0.04 * H)))
        y[yy:yy + hh] = np.roll(y[yy:yy + hh], int(r.randint(-70, 70) * st), 1)
    for _ in range(int(2 + 5 * st)):
        yy, hh = r.randint(0, H - 8), r.randint(2, 7)
        v = int(r.uniform(25, 100) * st)
        y[yy:yy + hh] = cv2.add(y[yy:yy + hh], (v, v, v, 0))
    return np.ascontiguousarray(y)


G = None


def render_frame(i):
    c, S, T, mode = G
    t = i / FPS
    k = lantern_k(i, t, mode)
    Pp = params(i, t, mode, c)
    P = S['P']
    P[0], P[1], P[2], P[3], P[4], P[5], P[6] = k, Pp['arch'], Pp['win'], Pp['far'], Pp['near'], Pp['g'], c.expo
    P[7], P[8] = int(t * 26 * c.s0) % c.W, (-int(t * 14 * c.s0)) % c.W
    P[18:21] = WARM * (0.6 * k)
    du = dust_layer(c, S['dust'], t, k)
    out = S['buf']
    _lib.scene_pass(c.W, c.H, S['B1'], S['B2'], S['BEa'], S['BEw'], S['LA'], S['LG'], S['AF'], S['RF'], S['AN'], S['RN'],
                    S['EN'], S['WF'], S['N1'], S['N2'], S['GS'], S['GB'], du.ctypes.data_as(ctypes.c_void_p), P, out)
    M = cv2.getRotationMatrix2D(S['zc'], Pp['rot'], Pp['z'])
    M[0, 2] += Pp['jx']
    M[1, 2] += Pp['jy']
    img = cv2.warpAffine(out, M, (c.W, c.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    b = Pp['blur']
    if b > 0.01:
        q = cv2.GaussianBlur(cv2.resize(img, (c.W // 4, c.H // 4), interpolation=cv2.INTER_AREA), (0, 0), 1.3)
        img = cv2.addWeighted(img, 1 - b, cv2.resize(q, (c.W, c.H), interpolation=cv2.INTER_LINEAR), b, 0)
    if Pp['glitch'] > 0:
        img = do_glitch(img, Pp['glitch'], i)
    if Pp['flash'] > 0.002:
        v = Pp['flash'] * 255
        img = cv2.add(img, (v, v, v, 0))
    img = np.ascontiguousarray(img)
    rr = np.random.RandomState(i * 31 + 7)
    _lib.post_pass(c.W, c.H, img, S['vig'], S['grain'], S['gw'], S['gh'], int(rr.randint(S['gw'])), int(rr.randint(S['gh'])),
                   float(max(0.3, min(1.0, Pp['g'] * 1.5))))
    draw_texts(img, T, t, mode, c, k, Pp)
    return img


def main():
    global G
    mode, orient, action = sys.argv[1], sys.argv[2], sys.argv[3]
    W, H = (1080, 1920) if orient == 'v' else (1920, 1080)
    c = config(W, H)
    G = (c, build(c), build_text(c, mode), mode)
    nf = int(round(DUR[mode] * FPS))
    if action == 'test':
        ts = [float(v) for v in sys.argv[5:]]
        tw, th = (270, 480) if c.vert else (480, 270)
        ims = [cv2.resize(render_frame(min(int(round(t * FPS)), nf - 1)), (tw, th), interpolation=cv2.INTER_AREA) for t in ts]
        cols = 5 if c.vert else 3
        rows = (len(ims) + cols - 1) // cols
        sheet = np.zeros((rows * th, cols * tw, 3), np.uint8)
        for j, im in enumerate(ims):
            sheet[(j // cols) * th:(j // cols + 1) * th, (j % cols) * tw:(j % cols + 1) * tw] = im
        cv2.imwrite(sys.argv[4], cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif action == 'still':
        im = render_frame(min(int(round(float(sys.argv[5]) * FPS)), nf - 1))
        cv2.imwrite(sys.argv[4], cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    elif action == 'render':
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                              '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p',
                              '-movflags', '+faststart', sys.argv[4]], stdin=subprocess.PIPE)
        for i in range(nf):
            p.stdin.write(render_frame(i).tobytes())
        p.stdin.close()
        p.wait()


if __name__ == '__main__':
    main()
