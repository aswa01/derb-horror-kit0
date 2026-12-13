"""Frame renderers for narrated episodes, for 16:9 and 9:16 canvases.

* ShadowRenderer: shadow-puppet shots built from studio/library.py (places, characters, lights, mist).
* ImageRenderer: the user's own images (AI or photos) with slow camera moves, mist, grain and mood grading.
* MotionRenderer: kinetic typography — the story's words appear with the voice over dark moving smoke.
Shots are dicts made by studio/episode.py (or written by hand in plan.json).
"""
import math
import os
import sys

import cairocffi as cairo
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import library as L  # noqa: E402
from library import S  # noqa: E402

K = S.K
TAU = 2 * math.pi
CREAM = (0.95, 0.92, 0.85)
ROOT = os.path.dirname(HERE)
FONT_B = os.path.join(ROOT, 'fonts', 'CairoFull-900.ttf')
FONT_M = os.path.join(ROOT, 'fonts', 'CairoFull-700.ttf')
if not os.path.exists(FONT_M):
    FONT_B, FONT_M = K.FB, K.FM


def plain(text):
    """Text the fonts can draw: without the full Cairo (punctuation) only Arabic letters and ، ؟ are kept."""
    if FONT_M != K.FM:
        return text
    return ' '.join(''.join(c for c in text if c not in '.…«»"“”!:()-').split())


def ease(u, mode='both'):
    u = min(1.0, max(0.0, u))
    if mode == 'lin':
        return u
    if mode == 'out':
        return 1 - (1 - u) * (1 - u)
    if mode == 'in':
        return u * u
    return u * u * (3 - 2 * u)


def keyed(u, keys, mode='both'):
    """keys: [(u, value)], values floats or tuples; eased between keys (mode: both, lin, in, out)."""
    if u <= keys[0][0]:
        return keys[0][1]
    for (u0, v0), (u1, v1) in zip(keys, keys[1:]):
        if u <= u1:
            w = ease((u - u0) / max(u1 - u0, 1e-6), mode)
            return tuple(a + (b - a) * w for a, b in zip(v0, v1)) if isinstance(v0, (tuple, list)) else v0 + (v1 - v0) * w
    return keys[-1][1]


class Canvas:
    def __init__(self, W, H):
        self.W, self.H, self.k = W, H, H / 1080.0
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        self.ctx = cairo.Context(self.surf)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        u, v = (xx + 0.5) / W * 2 - 1, (yy + 0.5) / H * 2 - 1
        self.vig = np.ascontiguousarray(((1 - 0.6 * K.smv((np.sqrt(u * u + v * v) - 0.45) / 0.95)) * 255).astype(np.uint8))
        self.mist = K.pnoise(H // 4, max(512, W // 2), 10, 91, big=160, sx=2.5)

    def layer(self, cam, p):
        cx, cy, z = cam
        ecx, ecy, ez = cx * p + 960 * (1 - p), cy * p + 540 * (1 - p), (1 + (z - 1) * p) * self.k
        c = self.ctx
        c.identity_matrix()
        c.translate(self.W / 2, self.H / 2)
        c.scale(ez, ez)
        c.translate(-ecx, -ecy)

    def to_screen(self, cam, p, x, y):
        cx, cy, z = cam
        ecx, ecy, ez = cx * p + 960 * (1 - p), cy * p + 540 * (1 - p), (1 + (z - 1) * p) * self.k
        return (x - ecx) * ez + self.W / 2, (y - ecy) * ez + self.H / 2, ez

    def pixels(self):
        self.surf.flush()
        return np.ascontiguousarray(np.frombuffer(self.surf.get_data(), np.uint8).reshape(self.H, self.W, 4)[..., 2::-1])

    def post(self, img, seed, gamt=0.8):
        img = np.ascontiguousarray(img)
        r = np.random.RandomState(seed)
        K._lib.post_pass(self.W, self.H, img, self.vig, GRAIN, 1024, 1024, int(r.randint(1024)), int(r.randint(1024)), float(gamt))
        return img

    def mist_band(self, img, y_center, height, amount, col, t):
        if amount <= 0.003:
            return img
        q = np.take(self.mist, (np.arange(self.W // 4) + int(t * 7)) % self.mist.shape[1], axis=1)
        yq = np.arange(self.H // 4, dtype=np.float32)[:, None]
        prof = np.exp(-((yq - y_center / 4) / max(4.0, height / 4)) ** 2) * amount
        m = np.clip(0.45 + 0.4 * q, 0, 1) * prof
        m3 = (m[..., None] * np.array(col, np.float32) * 255).astype(np.uint8)
        return cv2.add(img, cv2.resize(m3, (self.W, self.H), interpolation=cv2.INTER_LINEAR))


GRAIN = np.ascontiguousarray(np.clip(cv2.resize(np.random.RandomState(77).randn(512, 512).astype(np.float32), (1024, 1024)) * 2.4,
                                      -18, 18).astype(np.int8))


def fx_at(fx, t, name, attack=0.04, decay=0.5):
    """Strength of a timed visual effect (flash, shake, lights out...) at time t."""
    v = 0.0
    for (t0, kind) in fx:
        if kind != name or t < t0 - attack:
            continue
        if t < t0:
            v = max(v, (t - (t0 - attack)) / attack)
        else:
            v = max(v, math.exp(-(t - t0) / decay))
    return v


def mood_at(shot, t):
    """(calm->tense, red) at time t of a shot: red rises fast on scares and fades after."""
    ct = {'calm': 0.0, 'tense': 1.0, 'scare': 1.0}[shot.get('mood', 'calm')]
    red = 0.0
    if shot.get('mood') == 'scare':
        red = ease((t - shot['start']) / 0.35) * (1 - 0.6 * ease((t - shot['end']) / 1.5))
    return ct, red


class ShadowRenderer:
    def __init__(self, W=1920, H=1080):
        self.cv = Canvas(W, H)
        self.places = {}

    def place(self, name):
        if name not in self.places:
            self.places[name] = L.make_place(name)
        return self.places[name]

    def char_x(self, ch, u):
        if 'path' in ch:
            return keyed(u, [(a, float(b)) for a, b in ch['path']], ch.get('ease', 'lin'))
        return float(ch.get('x', 960))

    def frame(self, shot, t, fx=(), seed=0):
        cv, ctx = self.cv, self.cv.ctx
        pl = self.place(shot['place'])
        dur = max(1e-3, shot['end'] - shot['start'])
        u = (t - shot['start']) / dur
        ct, red = mood_at(shot, t)
        red = max(red, shot.get('red', 0.0))
        P = L.palette(ct, red)
        lamp = 1.0 - 0.9 * fx_at(fx, t, 'lights', 0.02, 1.4)
        lamp *= 0.75 + 0.25 * (math.sin(t * 23) > -0.6 if shot.get('flicker') else 1)
        st = dict(lamp=lamp, door=keyed(u, shot.get('door', [(0, 0.0)])), door_glow=red * (1.0 if shot.get('door') else 0.0),
                  face=keyed(u, shot.get('face', [(0, 0.0)])), face_rise=keyed(u, shot.get('face_rise', [(0, 1.0)])),
                  vertical=cv.H > cv.W)
        cam = keyed(u, shot['cam'], shot.get('cam_ease', 'both'))
        sh = 14 * fx_at(fx, t, 'shake', 0.02, 0.25)
        if sh > 0.3:
            r = np.random.RandomState(int(t * 30) + seed)
            cam = (cam[0] + r.uniform(-sh, sh) / cam[2], cam[1] + r.uniform(-sh, sh) / cam[2], cam[2])
        ctx.identity_matrix()
        ctx.set_operator(cairo.OPERATOR_OVER)
        ctx.set_source_rgb(*P['near'])
        ctx.paint()
        layers = pl.layers()
        for p, fn in layers:
            if p <= 1.0:
                cv.layer(cam, p)
                fn(ctx, t, P, st)
        cv.layer(cam, 1.0)
        lights = [(x, y, p, r, c, a) for (x, y, p, r, c, a) in pl.lights(t, P, st)]
        eyes = []
        for ch in shot.get('chars', []):
            a = keyed(u, ch.get('alpha', [(0, 1.0)]))
            if a <= 0.01:
                continue
            x = self.char_x(ch, u)
            x2 = self.char_x(ch, min(1.0, u + 0.02))
            speed = abs(x2 - x) / (0.02 * dur)
            moving = min(1.0, speed / 60.0)
            facing = ch.get('facing') or (1 if self.char_x(ch, 1.0) >= self.char_x(ch, 0.0) else -1)
            who = ch['who']
            col = P['near']
            if who == 'man':
                run = 1.0 if ch.get('act') == 'run' else 0.0
                x0 = self.char_x(ch, 0.0)
                phi = ch.get('phi0', 0.0) + abs(x - x0) * (0.022 if run else 0.046)
                stt = L.man_state(x, phi, moving, run, facing, keyed(u, ch.get('raise', [(0, 0.0)])), keyed(u, ch.get('flinch', [(0, 0.0)])))
                ctx.push_group()
                light = L.draw_man(ctx, pl, stt, t, col, ch.get('lantern', True))
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(a)
                if light:
                    lights.append((light[0], light[1], 1.0, 280, L.WARM, 0.5 * lamp * a))
            elif who == 'woman':
                ws = dict(alpha=a, lift=keyed(u, ch.get('lift', [(0, 0.0)])), stretch=1.0 + 0.08 * ch.get('stretch', 0),
                          eyes=1.0 if ch.get('eyes') else 0.0, jitter=False)
                e = L.draw_woman(ctx, pl, x, t, ws, col, facing)
                if ch.get('eyes'):
                    eyes += [(ex, ey, 26) for ex, ey in e]
            elif who == 'oldwoman':
                x0 = self.char_x(ch, 0.0)
                ctx.push_group()
                L.draw_oldwoman(ctx, x, pl.ground(x), t, abs(x - x0) * 0.04, moving, facing, col)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(a)
            elif who == 'child':
                x0 = self.char_x(ch, 0.0)
                run = 1.0 if ch.get('act') == 'run' else 0.0
                ctx.push_group()
                L.draw_child(ctx, x, pl.ground(x), t, abs(x - x0) * (0.05 if run else 0.07), moving, run, facing, col)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(a)
            elif who == 'djinn':
                L.draw_djinn(ctx, x, pl.ground(x), t, a, col, keyed(u, ch.get('reach', [(0, 0.0)])))
                eyes += [(ex, ey, 30) for ex, ey in L.djinn_eyes(x, pl.ground(x), t)]
                lights.append((x, pl.ground(x) - 420, 1.0, 360, (0.9, 0.1, 0.06), 0.2 * a))
        for p, fn in layers:
            if p > 1.0:
                cv.layer(cam, p)
                fn(ctx, t, P, st)
        ctx.identity_matrix()
        for (x, y, p, r, c, a) in lights:
            sx, sy, ez = cv.to_screen(cam, p, x, y)
            S.glow(ctx, sx, sy, r * ez, c, a)
        for (x, y, r) in eyes:
            sx, sy, ez = cv.to_screen(cam, 1.0, x, y)
            S.glow(ctx, sx, sy, r * ez, L.EYE, 0.95)
            ctx.set_source_rgb(1.0, 0.45, 0.3)
            ctx.new_sub_path()
            ctx.arc(sx, sy, 2.4 * ez, 0, TAU)
            ctx.fill()
        img = cv.pixels()
        gy = cv.to_screen(cam, 1.0, 0, pl.ground(960))[1]
        ez = cv.to_screen(cam, 1.0, 0, 0)[2]
        amt = (0.12 if pl.outdoor else 0.05) * (1 + 0.3 * ct) * (1 - 0.6 * shot.get('clear', 0))
        img = cv.mist_band(img, gy - 50 * ez, 130 * ez, amt, P['mist'], t)
        fl = fx_at(fx, t, 'flash', 0.02, 0.08) * 90 + fx_at(fx, t, 'lightning', 0.02, 0.12) * 120
        if fl > 0.5:
            img = cv2.add(img, (fl, fl, fl, 0))
        if fx_at(fx, t, 'glitch', 0.01, 0.12) > 0.3:
            img = K.do_glitch(img, fx_at(fx, t, 'glitch', 0.01, 0.12), int(t * 30))
        return cv.post(img, int(t * 15) * 31 + 7)


class ImageRenderer:
    """Shots made from still images: slow push or pan, mist, grain and the mood's colour."""

    def __init__(self, W=1920, H=1080, folder='.'):
        self.cv = Canvas(W, H)
        self.folder = folder
        self.cache = {}

    def load(self, name):
        if name not in self.cache:
            im = cv2.imread(os.path.join(self.folder, name))
            if im is None:
                raise SystemExit('image not found: %s' % name)
            im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
            W, H = self.cv.W, self.cv.H
            s = max(W / im.shape[1], H / im.shape[0]) * 1.18
            self.cache[name] = cv2.resize(im, (int(im.shape[1] * s + 0.5), int(im.shape[0] * s + 0.5)), interpolation=cv2.INTER_AREA)
        return self.cache[name]

    def frame(self, shot, t, fx=(), seed=0):
        im = self.load(shot['image'])
        W, H = self.cv.W, self.cv.H
        dur = max(1e-3, shot['end'] - shot['start'])
        u = ease((t - shot['start']) / dur) * 0.6 + (t - shot['start']) / dur * 0.4
        move = shot.get('move', 'push')
        z = 1.0 + (0.13 * u if move == 'push' else 0.13 * (1 - u) if move == 'pull' else 0.06)
        dx = {'left': 1, 'right': -1}.get(move, 0) * (u - 0.5) * 0.12
        sh = 12 * fx_at(fx, t, 'shake', 0.02, 0.25)
        r = np.random.RandomState(int(t * 30))
        ih, iw = im.shape[:2]
        sc = z * max(W / iw, H / ih)
        M = np.float32([[sc, 0, W / 2 - iw / 2 * sc + dx * W + r.uniform(-sh, sh)], [0, sc, H / 2 - ih / 2 * sc + r.uniform(-sh, sh)]])
        img = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        ct, red = mood_at(shot, t)
        f = img.astype(np.float32)
        lum = f.mean(axis=2, keepdims=True)
        cold = lum * np.array([0.78, 0.92, 1.12], np.float32)
        hot = lum * np.array([1.35, 0.45, 0.38], np.float32)
        f = f * 0.55 + cold * 0.45
        f = f * (1 - 0.75 * red) + hot * 0.75 * red
        f *= 0.82 - 0.12 * ct
        lamp = 1.0 - 0.7 * fx_at(fx, t, 'lights', 0.02, 1.4)
        img = np.clip(f * lamp, 0, 255).astype(np.uint8)
        img = self.cv.mist_band(img, H * 0.82, H * 0.16, 0.16 + 0.06 * ct, (0.55, 0.62, 0.68), t)
        fl = fx_at(fx, t, 'flash', 0.02, 0.08) * 90 + fx_at(fx, t, 'lightning', 0.02, 0.12) * 120
        if fl > 0.5:
            img = cv2.add(img, (fl, fl, fl, 0))
        if fx_at(fx, t, 'glitch', 0.01, 0.12) > 0.3:
            img = K.do_glitch(img, fx_at(fx, t, 'glitch', 0.01, 0.12), int(t * 30))
        return self.cv.post(img, int(t * 15) * 31 + 7)


class MotionRenderer:
    """Kinetic typography: each caption unit's words appear one by one with the voice over moving smoke."""

    def __init__(self, W=1920, H=1080, font=None):
        self.cv = Canvas(W, H)
        self.font = font or FONT_B
        self.cache = {}
        r = np.random.RandomState(5)
        self.embers = r.rand(70, 4)
        self.smoke = K.pnoise(H // 4, W // 4 * 2, 14, 33, big=200, sx=1.6)

    def words(self, unit, scare_words):
        key = unit['text']
        if key in self.cache:
            return self.cache[key]
        W, H = self.cv.W, self.cv.H
        size = int(96 * min(W, H) / 1080)
        toks = plain(unit['text']).split()
        masks = [K.text_alpha(w, self.font, size) for w in toks]
        maxw, gap = 0.84 * W, size * 0.28
        lines, cur, cw = [], [], 0
        for k, m in enumerate(masks):
            if cur and cw + gap + m.shape[1] > maxw:
                lines.append(cur)
                cur, cw = [], 0
            cur.append(k)
            cw += (gap if len(cur) > 1 else 0) + m.shape[1]
        if cur:
            lines.append(cur)
        lh = size * 1.55
        y0 = H / 2 - lh * len(lines) / 2 + lh / 2
        place = {}
        for li, line in enumerate(lines):
            tw = sum(masks[k].shape[1] for k in line) + gap * (len(line) - 1)
            x = W / 2 + tw / 2
            for k in line:
                w = masks[k].shape[1]
                place[k] = (x - w / 2, y0 + li * lh)
                x -= w + gap
        import sound as SD
        layers = []
        for k, m in enumerate(masks):
            core = ''.join(SD.WORD.findall(toks[k]))
            hot = bool(core) and SD.match(core, list(scare_words))
            col = (0.92, 0.12, 0.08) if hot else CREAM
            layers.append((K.make_layer(m, col, K.GLOW_RED if hot else (0.5, 0.35, 0.2), 0.9 if hot else 0.25, size, None, 0.8),
                           place[k], hot))
        self.cache[key] = layers
        return layers

    def frame(self, shot, t, fx=(), seed=0, units=(), scare_words=()):
        W, H = self.cv.W, self.cv.H
        ct, red = mood_at(shot, t)
        q = np.take(self.smoke, (np.arange(W // 4) + int(t * 9)) % self.smoke.shape[1], axis=1)
        base = np.array(L.palette(ct, red)['sky_hor'], np.float32) * 0.55
        sm = np.clip(0.5 + 0.45 * q, 0, 1)[..., None] * base * 255
        img = cv2.resize(sm.astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
        ctx = self.cv.ctx
        for k, (x, y, s, ph) in enumerate(self.embers):
            yy = (y - t * (0.03 + 0.04 * s)) % 1.0
            xx = x + 0.02 * math.sin(t * (1 + s) + ph * 6)
            a = 0.5 + 0.5 * math.sin(t * 3 + ph * 9)
            cv2.circle(img, (int(xx * W), int(yy * H)), int(1 + 2 * s), (int(255 * a), int(150 * a), int(60 * a)), -1, cv2.LINE_AA)
        for un in units:
            if un['start'] - 0.15 <= t <= un['stop'] + 0.45:
                lay = self.words(un, scare_words)
                n = len(lay)
                d = max(0.3, un['stop'] - un['start'])
                out = 1 - ease((t - un['stop'] - 0.15) / 0.3)
                for k, (Lr, (x, y), hot) in enumerate(lay):
                    ta = un['start'] + d * 0.85 * k / max(1, n)
                    v = ease((t - ta) / 0.18) * out
                    if v <= 0.01:
                        continue
                    sc = 1.0 + 0.25 * (1 - ease((t - ta) / 0.25))
                    jx = (math.sin(t * 40 + k) * 3 if hot else 0)
                    K.comp_layer(img, Lr, x + jx, y, v, 2 if hot and v > 0.5 else 0, sc, 4 * (1 - ease((t - ta) / 0.2)))
        fl = fx_at(fx, t, 'flash', 0.02, 0.08) * 90
        if fl > 0.5:
            img = cv2.add(img, (fl, fl, fl, 0))
        if fx_at(fx, t, 'glitch', 0.01, 0.12) > 0.3:
            img = K.do_glitch(img, fx_at(fx, t, 'glitch', 0.01, 0.12), int(t * 30))
        return self.cv.post(img, int(t * 15) * 31 + 7, 0.6)


# ------------------------------------------------------------------ captions
class Captions:
    def __init__(self, W, H, vertical=False):
        self.W, self.H, self.vertical = W, H, vertical
        self.cache = {}

    def layer(self, text):
        if text not in self.cache:
            size = 64 if self.vertical else 50
            maxw = 0.86 * self.W
            sys.path.insert(0, HERE)
            import align as AL
            lines = AL.two_lines(plain(text), 30 if self.vertical else 46).split('\n')
            masks = []
            for ln in lines:
                a, s = K.fit_alpha(ln, FONT_M, maxw, size)
                masks.append(a)
            w = max(m.shape[1] for m in masks)
            gap = int(size * 0.25)
            a = np.zeros((sum(m.shape[0] for m in masks) + gap * (len(masks) - 1), w), np.float32)
            y = 0
            for m in masks:
                x = (w - m.shape[1]) // 2
                a[y:y + m.shape[0], x:x + m.shape[1]] = m
                y += m.shape[0] + gap
            self.cache[text] = K.make_layer(a, CREAM, (0, 0, 0), 0.6, size, None, 0.95)
        return self.cache[text]

    def draw(self, img, units, t):
        for un in units:
            if un['start'] - 0.1 <= t <= un['stop'] + 0.3:
                Lr = self.layer(un['text'])
                v = ease((t - un['start'] + 0.1) / 0.2) * (1 - ease((t - un['stop'] - 0.1) / 0.2))
                y = self.H * (0.70 if self.vertical else 0.885)
                K.comp_layer(img, Lr, self.W / 2, y, v)
        return img
