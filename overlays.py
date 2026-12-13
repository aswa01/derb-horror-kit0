#!/usr/bin/env python3
"""Loopable overlays and transitions for the 'Derb Al Modlim' horror kit.
Each file is made for one CapCut blend mode, written at the end of its name:
SCREEN = on black, MULTIPLY = on white, OVERLAY = on mid-grey."""
import os
import sys
import math
import ctypes
import subprocess
import numpy as np
import cv2

KIT = os.path.dirname(os.path.abspath(__file__))
FPS = 30
_lib = ctypes.CDLL(os.path.join(KIT, 'libderb.so'))
_F = np.ctypeslib.ndpointer(dtype=np.float32, flags='C_CONTIGUOUS')
_U8 = np.ctypeslib.ndpointer(dtype=np.uint8, flags='C_CONTIGUOUS')
_lib.fog_pass.argtypes = [ctypes.c_int, ctypes.c_int, _F, _F, _F, _F, _F] + [ctypes.c_float] * 4 + [ctypes.c_int] * 2 + [ctypes.c_float] * 4 + [_U8]
_lib.fog_pass.restype = None


def sm(x):
    x = min(1.0, max(0.0, float(x)))
    return x * x * (3 - 2 * x)


def smv(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def pnoise(h, w, feat, seed, big=None, sx=1.0, beta=2.0):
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
    return np.ascontiguousarray(x)


def writer(path, W, H, crf):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                             '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), '-pix_fmt', 'yuv420p',
                             '-movflags', '+faststart', path], stdin=subprocess.PIPE)


def put(p, img):
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    p.stdin.write(np.ascontiguousarray(img).tobytes())


def done(p):
    p.stdin.close()
    p.wait()


def u8(x):
    return np.clip(x * 255 + 0.5, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ overlays (seamless loops)
def grain(path, W=1080, H=1920, D=6.0, seed=1):
    """Old-film grain, dust, hairs and scratches on mid-grey (OVERLAY blend)."""
    nf = int(round(D * FPS))
    r = np.random.RandomState(seed)
    scr = []
    for _ in range(int(D * 1.5)):
        prof = cv2.resize((0.6 + 0.4 * r.rand(H // 40 + 2))[None, :].astype(np.float32), (H, 1), interpolation=cv2.INTER_LINEAR)[0]
        scr.append((r.randint(0, nf - 24), r.randint(6, 24), r.uniform(0.04, 0.96) * W, r.uniform(-1.2, 1.2),
                    1 if r.rand() < 0.7 else -1, int(r.choice([1, 2])), prof))
    hairs = []
    for _ in range(int(D * 0.7)):
        x0, y0, a = r.uniform(0, W), r.uniform(0, H), r.uniform(0, 2 * np.pi)
        pts = []
        for _ in range(14):
            a += r.normal(0, 0.35)
            x0 += math.cos(a) * 9
            y0 += math.sin(a) * 9
            pts.append((x0, y0))
        hairs.append((r.randint(0, nf - 6), r.randint(2, 5), np.round(np.array(pts) * 16).astype(np.int32), 205 if r.rand() < 0.5 else 55))
    p = writer(path, W, H, 26)
    for i in range(nf):
        rr = np.random.default_rng(seed * 7777 + i)
        g = rr.standard_normal((H // 2, W // 2), dtype=np.float32)
        img = cv2.resize(np.clip(128 + (rr.random() - 0.5) * 8 + 15.5 * g, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
        for _ in range(int(rr.integers(5, 16))):
            cv2.circle(img, (int(rr.integers(W)), int(rr.integers(H))), int(rr.choice([1, 1, 2, 2, 3, 4])),
                       240 if rr.random() < 0.6 else 18, -1, cv2.LINE_AA)
        for (s, du, x, drf, sg, wd, prof) in scr:
            if s <= i < s + du:
                xx = int(x + drf * (i - s) + rr.normal() * 1.2)
                if 0 <= xx < W - wd:
                    img[:, xx:xx + wd] = np.clip(128 + sg * 75 * prof, 0, 255).astype(np.uint8)[:, None]
        for (s, du, pts, val) in hairs:
            if s <= i < s + du:
                cv2.polylines(img, [pts.reshape(-1, 1, 2)], False, int(val), 1, cv2.LINE_AA, shift=4)
        put(p, img)
    done(p)


def fog(path, W, H, D, seed=2):
    """Drifting ground fog on black (SCREEN blend). Loops seamlessly."""
    nf = int(round(D * FPS))
    s = min(W, H) / 1080
    A, B = pnoise(H, W, 110 * s, seed, big=1200 * s, sx=2.4), pnoise(H, W, 110 * s, seed + 1, big=1200 * s, sx=2.4)
    A2, B2 = pnoise(H, W, 40 * s, seed + 2, big=400 * s, sx=1.8), pnoise(H, W, 40 * s, seed + 3, big=400 * s, sx=1.8)
    yn = (np.arange(H, dtype=np.float32) + 0.5) / H
    prof = np.ascontiguousarray((0.10 + 0.90 * smv((yn - 0.38) / 0.55) + 0.22 * np.exp(-((yn - 0.30) / 0.10) ** 2)).astype(np.float32))
    out = np.zeros((H, W, 3), np.uint8)
    p = writer(path, W, H, 21)
    for i in range(nf):
        th = 2 * np.pi * i / nf
        _lib.fog_pass(W, H, A, B, A2, B2, prof, math.cos(th), math.sin(th), math.cos(2 * th), math.sin(2 * th),
                      int(round(W * i / nf)) % W, (-int(round(2 * W * i / nf))) % W, 0.80, 0.83, 0.90, 0.50, out)
        put(p, out)
    done(p)


def vignette(path, W, H, D=8.0, seed=3):
    """Dark edges with a candle-like light flicker on white (MULTIPLY blend). Loops seamlessly."""
    nf = int(round(D * FPS))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = (xx + 0.5) / W * 2 - 1, (yy + 0.5) / H * 2 - 1
    base3 = u8((1 - 0.80 * smv((np.sqrt(u * u + v * v) - 0.50) / 0.90))[..., None] * np.array([1.0, 0.97, 0.92], np.float32))
    rr = np.random.RandomState(seed)
    Z = np.fft.rfft(rr.randn(nf))
    Z *= np.exp(-(np.fft.rfftfreq(nf, 1 / FPS) / 2.5) ** 2)
    Z[0] = 0
    fl = np.fft.irfft(Z, nf)
    k = 0.95 + 0.05 * fl / (np.abs(fl).max() + 1e-9)
    for s in rr.choice(nf, 4, replace=False):
        k[s] -= 0.20
        k[(s + 1) % nf] -= 0.09
    p = writer(path, W, H, 20)
    for i in range(nf):
        put(p, cv2.convertScaleAbs(base3, alpha=float(k[i])))
    done(p)


# ------------------------------------------------------------------ transitions
def lightning(path, W, H, seed=4):
    """Double lightning flash with a bolt (SCREEN blend). 1 s."""
    nf = 30
    r = np.random.RandomState(seed)
    inten = np.zeros(nf)
    for s, a in [(1, 1.0), (3, 0.35), (6, 0.85), (8, 0.3), (12, 0.5), (15, 0.15)]:
        for i in range(s, nf):
            inten[i] += a * math.exp(-(i - s) / 1.3)
    inten = np.minimum(inten, 1.0)
    segs = []

    def bolt(x0, y0, x1, y1, disp, depth):
        if depth == 0:
            segs.append((x0, y0, x1, y1))
            return
        mx, my = (x0 + x1) / 2 + r.normal(0, disp), (y0 + y1) / 2 + r.normal(0, disp * 0.3)
        bolt(x0, y0, mx, my, disp / 2, depth - 1)
        bolt(mx, my, x1, y1, disp / 2, depth - 1)
        if depth > 3 and r.rand() < 0.35:
            bolt(mx, my, mx + r.normal(0, disp * 1.5), my + abs(r.normal(disp * 1.2, disp * 0.5)), disp / 2, depth - 2)
    bolt(W * 0.62, -20, W * 0.40, H * 0.55, min(W, H) * 0.17, 8)
    m = np.zeros((H, W), np.uint8)
    th = max(2, int(3 * min(W, H) / 1080))
    for (a, b, c_, d) in segs:
        cv2.line(m, (int(a * 16), int(b * 16)), (int(c_ * 16), int(d * 16)), 255, th, cv2.LINE_AA, shift=4)
    q = cv2.resize(m, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    glow = cv2.resize(cv2.GaussianBlur(q, (0, 0), 3.0) * 3.0 + cv2.GaussianBlur(q, (0, 0), 1.0), (W, H), interpolation=cv2.INTER_LINEAR)
    bm = np.clip(m.astype(np.float32) / 255 + 0.6 * glow, 0, 1)
    yn = (np.arange(H, dtype=np.float32)[:, None] + 0.5) / H
    col = np.array([0.82, 0.88, 1.0], np.float32)
    sky3 = u8(((0.45 + 0.55 * (1 - yn)) * np.ones((1, W), np.float32))[..., None] * col * 0.85)
    bolt3 = u8(bm[..., None] * col)
    p = writer(path, W, H, 20)
    for i in range(nf):
        bv = 1.0 if i in (1, 2, 6, 7) else (0.4 if i in (3, 8) else 0.0)
        put(p, cv2.addWeighted(sky3, float(inten[i]), bolt3, bv, 0))
    done(p)


def glitch_tr(path, W, H, seed=5):
    """Digital glitch burst (SCREEN blend). 0.6 s."""
    nf = 18
    p = writer(path, W, H, 22)
    for i in range(nf):
        rr = np.random.RandomState(seed * 100 + i)
        e = math.sin(math.pi * (i + 0.5) / nf) ** 0.7
        img = np.zeros((H, W, 3), np.uint8)
        blocks = cv2.resize((rr.rand(H // 24 + 1, W // 24 + 1, 3) * 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)
        for _ in range(rr.randint(4, 12)):
            y, h, ch = rr.randint(0, H - 10), rr.randint(6, int(H * 0.08)), rr.randint(3)
            img[y:y + h, :, ch] = (blocks[y:y + h, :, ch] * rr.uniform(0.4, 1.0)).astype(np.uint8)
            if rr.rand() < 0.4:
                v = int(rr.uniform(25, 100))
                img[y:y + h] = cv2.add(img[y:y + h], (v, v, v, 0))
        stat = cv2.resize((rr.rand(H // 2, W // 2) * 64 * e).astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)
        img = cv2.add(img, cv2.cvtColor(stat, cv2.COLOR_GRAY2RGB))
        img[::4] = (img[::4] * 0.6).astype(np.uint8)
        put(p, cv2.convertScaleAbs(img, alpha=e))
    done(p)


def smoke(path, W, H, seed=6):
    """Black smoke rises, covers the frame at 0.75 s, then dissolves (MULTIPLY blend). 1.5 s."""
    nf = 45
    w2, h2, s = W // 2, H // 2, min(W, H) / 1080
    A, B = pnoise(h2, w2, 45 * s, seed, big=420 * s), pnoise(h2, w2, 45 * s, seed + 1, big=420 * s)
    C = pnoise(h2, w2, 12 * s, seed + 2, big=120 * s)
    yn = (np.arange(h2, dtype=np.float32)[:, None] + 0.5) / h2
    p = writer(path, W, H, 22)
    for i in range(nf):
        t = i / FPS
        n = np.roll(A * math.cos(t * 1.2) + B * math.sin(t * 1.2) + 0.12 * C, -int(t * 60 * s), 0)
        if t <= 0.75:
            a = smv(((-0.9 + 4.4 * sm(t / 0.7)) - ((1 - yn) * 1.6 + 0.55 * n)) / 0.9)
        else:
            a = smv((0.55 * n + 1.9 - 4.2 * sm((t - 0.75) / 0.72)) / 0.9)
        a = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 3.0 * s)
        put(p, cv2.resize(u8(1 - a ** 1.15 * (0.95 + 0.04 * np.clip(n, -1, 1))), (W, H), interpolation=cv2.INTER_LINEAR))
    done(p)


def blink(path, W, H):
    """Eyelids close and reopen (MULTIPLY blend). 0.9 s."""
    nf = 27
    xn = ((np.arange(W, dtype=np.float32) + 0.5) / W * 2 - 1)[None, :]
    yy = np.arange(H, dtype=np.float32)[:, None]
    r = np.sqrt(xn ** 2 + ((yy + 0.5) / H * 2 - 1) ** 2)
    p = writer(path, W, H, 20)
    for i in range(nf):
        t = i / FPS
        c_ = sm(t / 0.30) ** 1.3 if t < 0.30 else (1.0 if t < 0.42 else 1 - sm((t - 0.42) / 0.45))
        bend = 0.10 * H * math.sin(math.pi * c_) * (1 - xn ** 2)
        eu = -0.12 * H * (1 - c_) + 0.53 * H * c_ + bend
        el = 1.12 * H * (1 - c_) + 0.47 * H * c_ - bend
        fe = 0.03 * H * (1 - 0.6 * c_) + 2
        lid = np.clip(smv((eu - yy) / fe) + smv((yy - el) / fe), 0, 1)
        put(p, u8((1 - lid) * (1 - 0.45 * c_ * smv((r - 0.3) / 1.0))))
    done(p)


def power_flicker(path, W, H):
    """Lights fail, go black, come back (MULTIPLY blend). 1 s."""
    seq = [1, 1, 0.25, 1, 0.85, 0.1, 0, 0, 0.35, 0, 0, 0, 0, 0.12, 0, 0, 0.55, 0.15, 1, 0.8, 1, 0.65, 1, 1, 1, 1, 1, 1, 1, 1]
    white = np.full((H, W, 3), 255, np.uint8)
    p = writer(path, W, H, 20)
    for v in seq:
        put(p, cv2.convertScaleAbs(white, alpha=float(v)))
    done(p)


if __name__ == '__main__':
    out = sys.argv[1]
    ov, tr = os.path.join(out, '02_overlays'), os.path.join(out, '03_transitions')
    os.makedirs(ov, exist_ok=True)
    os.makedirs(tr, exist_ok=True)
    grain(os.path.join(ov, 'film_grain_dust_OVERLAY.mp4'), 720, 1280, 5.0)
    fog(os.path.join(ov, 'fog_loop_vertical_SCREEN.mp4'), 1080, 1920, 20.0)
    fog(os.path.join(ov, 'fog_loop_horizontal_SCREEN.mp4'), 1920, 1080, 24.0, seed=12)
    vignette(os.path.join(ov, 'vignette_flicker_vertical_MULTIPLY.mp4'), 1080, 1920)
    vignette(os.path.join(ov, 'vignette_flicker_horizontal_MULTIPLY.mp4'), 1920, 1080)
    for W, H, tag in ((1080, 1920, 'vertical'), (1920, 1080, 'horizontal')):
        lightning(os.path.join(tr, f'lightning_{tag}_SCREEN.mp4'), W, H)
        glitch_tr(os.path.join(tr, f'glitch_{tag}_SCREEN.mp4'), W, H)
        smoke(os.path.join(tr, f'smoke_wipe_{tag}_MULTIPLY.mp4'), W, H)
        blink(os.path.join(tr, f'eye_blink_{tag}_MULTIPLY.mp4'), W, H)
        power_flicker(os.path.join(tr, f'power_flicker_{tag}_MULTIPLY.mp4'), W, H)
    print('done')
