"""Places and characters for the episode renderer — shadow-puppet look, the world of the channel.

World units: a stage of 1920x1080 at zoom 1, the ground near y=900, a man about 300 tall (like
silhouette/kandicha.py, whose drawing helpers are reused). Every place is a list of layers at a depth
(parallax) p: p <= 1 is drawn behind the characters, p > 1 in front of them. Colours come from a mood palette
(calm, tense, scare) so the same set turns cold, sick or blood red with the story.
"""
import math
import os
import random
import sys

import cairocffi as cairo
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, os.path.join(ROOT, 'silhouette')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import kandicha as S  # noqa: E402

TAU = 2 * math.pi
poly = S.poly
G0 = S.G0

PALETTES = {
    'calm': dict(sky_top=(0.047, 0.07, 0.133), sky_hor=(0.22, 0.37, 0.44), moon=(0.93, 0.91, 0.82), star=(0.85, 0.88, 0.95),
                 far=(0.115, 0.185, 0.245), mid=(0.065, 0.11, 0.15), near=(0.014, 0.018, 0.026), wall=(0.105, 0.135, 0.17),
                 wall_dark=(0.035, 0.045, 0.06), trim=(0.16, 0.21, 0.25), floor=(0.03, 0.036, 0.046), mist=(0.55, 0.62, 0.68),
                 shaft=(0.50, 0.62, 0.80), water_t=(0.07, 0.13, 0.17), water_b=(0.025, 0.045, 0.065), stone=(0.17, 0.19, 0.22),
                 white=(0.33, 0.36, 0.41)),
    'tense': dict(sky_top=(0.024, 0.045, 0.06), sky_hor=(0.13, 0.25, 0.25), moon=(0.84, 0.88, 0.78), star=(0.7, 0.78, 0.75),
                  far=(0.07, 0.13, 0.14), mid=(0.04, 0.08, 0.085), near=(0.01, 0.014, 0.016), wall=(0.07, 0.10, 0.105),
                  wall_dark=(0.022, 0.034, 0.038), trim=(0.11, 0.16, 0.15), floor=(0.02, 0.028, 0.03), mist=(0.44, 0.55, 0.50),
                  shaft=(0.42, 0.58, 0.55), water_t=(0.05, 0.10, 0.11), water_b=(0.02, 0.035, 0.04), stone=(0.12, 0.15, 0.15),
                  white=(0.25, 0.30, 0.30)),
    'scare': dict(sky_top=(0.09, 0.01, 0.02), sky_hor=(0.56, 0.11, 0.08), moon=(0.93, 0.32, 0.22), star=(0.9, 0.6, 0.55),
                  far=(0.20, 0.04, 0.05), mid=(0.11, 0.02, 0.03), near=(0.03, 0.004, 0.006), wall=(0.20, 0.04, 0.045),
                  wall_dark=(0.07, 0.012, 0.016), trim=(0.30, 0.06, 0.05), floor=(0.06, 0.008, 0.01), mist=(0.55, 0.25, 0.22),
                  shaft=(0.75, 0.22, 0.16), water_t=(0.24, 0.045, 0.04), water_b=(0.09, 0.012, 0.015), stone=(0.26, 0.06, 0.06),
                  white=(0.48, 0.12, 0.10)),
}
WARM, EYE = S.WARM, S.EYE


def palette(calm_tense, red):
    """calm_tense: 0 calm -> 1 tense; red: 0 -> 1 blood red."""
    a, b, c = PALETTES['calm'], PALETTES['tense'], PALETTES['scare']
    out = {}
    for k in a:
        v = S.mix3(a[k], b[k], calm_tense)
        out[k] = S.mix3(v, c[k], red)
    out['cloud'] = S.mix3(out['sky_top'], out['far'], 0.55)
    return out


def rect(ctx, x, y, w, h, col):
    ctx.set_source_rgb(*col)
    ctx.rectangle(x, y, w, h)
    ctx.fill()


def arch(ctx, x, y_bottom, w, h, horseshoe=0.12):
    """A horseshoe arch opening: posts from y_bottom up, round top a little wider than the posts."""
    r = w / 2 * (1 + horseshoe)
    cy = y_bottom - h + r
    ctx.move_to(x - w / 2, y_bottom)
    ctx.line_to(x - w / 2, cy + r * 0.25)
    ctx.arc(x, cy, r, math.pi - 0.5, TAU + 0.5)
    ctx.line_to(x + w / 2, y_bottom)
    ctx.close_path()


def sky(ctx, t, P, moon=(1350, 210, 95), stars=120, seed=9, vertical=False):
    if vertical:
        moon = (960 + (moon[0] - 960) * 0.3, moon[1] + 40, moon[2] * 0.8)
    g = cairo.LinearGradient(0, -150, 0, 760)
    g.add_color_stop_rgb(0.0, *P['sky_top'])
    g.add_color_stop_rgb(0.7, *S.mix3(P['sky_top'], P['sky_hor'], 0.55))
    g.add_color_stop_rgb(1.0, *P['sky_hor'])
    ctx.set_source(g)
    ctx.rectangle(-4000, -3000, 12000, 8000)
    ctx.fill()
    r = np.random.RandomState(seed)
    mx, my, mr = moon
    for k in range(stars):
        x, y, b = -500 + r.rand() * 3000, -80 + r.rand() * 600, r.rand()
        if (x - mx) ** 2 + (y - my) ** 2 < (mr * 2.4) ** 2:
            continue
        tw = 0.55 + 0.45 * math.sin(t * (1.3 + b * 2) + k)
        ctx.set_source_rgba(*P['star'], 0.25 + 0.6 * b * tw)
        ctx.new_sub_path()
        ctx.arc(x, y, 0.8 + 1.1 * b, 0, TAU)
        ctx.fill()
    S.glow(ctx, mx, my, mr * 4.4, P['moon'], 0.38)
    ctx.set_source_rgb(*P['moon'])
    ctx.new_sub_path()
    ctx.arc(mx, my, mr, 0, TAU)
    ctx.fill()
    rr = np.random.RandomState(4)
    for _ in range(8):
        a, d, s = rr.uniform(0, TAU), rr.uniform(0, 0.75) * mr, rr.uniform(0.07, 0.2) * mr
        ctx.set_source_rgba(*[c * 0.86 for c in P['moon']], 0.55)
        ctx.new_sub_path()
        ctx.arc(mx + math.cos(a) * d, my + math.sin(a) * d, s, 0, TAU)
        ctx.fill()


def olive(ctx, x, yb, h, seed, col, sway=0.0):
    """A gnarled olive tree: twisted trunk splitting in limbs, clumps of small leaves."""
    r = random.Random(seed)
    ctx.set_source_rgb(*col)
    w0 = h * 0.12
    pts_l, pts_r = [], []
    for k in range(9):
        u = k / 8
        cx = x + math.sin(u * 3.2 + seed) * h * 0.06
        w = w0 * (1 - 0.45 * u) * (1 + 0.25 * math.sin(u * 9 + seed))
        pts_l.append((cx - w / 2, yb - u * h * 0.45))
        pts_r.append((cx + w / 2, yb - u * h * 0.45))
    poly(ctx, pts_l + pts_r[::-1])
    ctx.fill()
    top = (x + math.sin(3.2 + seed) * h * 0.06, yb - h * 0.45)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    tips = []
    for j in range(4):
        a = -math.pi / 2 + (j - 1.5) * 0.55 + r.uniform(-0.15, 0.15)
        L = h * r.uniform(0.3, 0.42)
        ex, ey = top[0] + math.cos(a) * L, top[1] + math.sin(a) * L * 0.8
        ctx.set_line_width(w0 * 0.35)
        ctx.move_to(*top)
        ctx.curve_to(top[0] + math.cos(a) * L * 0.3, top[1] - L * 0.1, ex - math.cos(a) * L * 0.2, ey + L * 0.1, ex, ey)
        ctx.stroke()
        tips.append((ex, ey))
    for (ex, ey) in tips:
        for _ in range(9):
            dx, dy = r.uniform(-1, 1) * h * 0.16, r.uniform(-1, 0.6) * h * 0.1
            rx, ry = h * r.uniform(0.05, 0.1), h * r.uniform(0.035, 0.06)
            ctx.save()
            ctx.translate(ex + dx + sway * (ey - yb) * -0.01, ey + dy)
            ctx.scale(rx, ry)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.fill()


def dead_tree(ctx, x, yb, scale, seed, col):
    segs = S.gen_tree(x, yb, seed)
    ctx.set_source_rgb(*col)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for (x0, y0, x1, y1, w) in segs:
        ctx.set_line_width(max(1.0, w * scale))
        ctx.move_to(x + (x0 - x) * scale, yb + (y0 - yb) * scale)
        ctx.line_to(x + (x1 - x) * scale, yb + (y1 - yb) * scale)
        ctx.stroke()


def crow(ctx, x, y, s, col):
    ctx.set_source_rgb(*col)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.new_sub_path()
    ctx.arc(0, 0, 9, 0, TAU)
    ctx.fill()
    ctx.new_sub_path()
    ctx.arc(9, -8, 5.5, 0, TAU)
    ctx.fill()
    poly(ctx, [(13, -9), (22, -7), (13, -5)])
    ctx.fill()
    poly(ctx, [(-7, -3), (-24, 4), (-8, 6)])
    ctx.fill()
    ctx.restore()


def ghost_face(ctx, t, P, x, y, a, s=1.0):
    """A pale woman's face behind long black hair, eyes dark (their red glow comes with the lights), mouth open."""
    if a <= 0.01:
        return
    dark = P['near']
    skin = S.mix3(P['white'], (0.80, 0.80, 0.76), 0.55)
    ctx.push_group()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgb(*dark)
    pts = []
    for k in range(25):
        u = k / 24
        ang = math.pi + u * math.pi
        pts.append((math.cos(ang) * 52, -6 + math.sin(ang) * 58))
    for k in range(9):
        u = k / 8
        pts.append((52 + 6 * math.sin(t * 1.6 + u * 5), -6 + u * 120))
    for k in range(9):
        u = 1 - k / 8
        pts.append((-52 + 6 * math.sin(t * 1.4 + u * 5 + 1), -6 + u * 124))
    poly(ctx, pts)
    ctx.fill()
    ctx.set_source_rgb(*skin)
    ctx.save()
    ctx.scale(29, 43)
    ctx.new_sub_path()
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.restore()
    ctx.fill()
    ctx.set_source_rgb(*dark)
    for ex in (-12, 12):
        ctx.save()
        ctx.translate(ex, -6)
        ctx.scale(8.5, 6.5)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()
    ctx.save()
    ctx.translate(0, 23)
    ctx.scale(6.5, 11 + 1.5 * math.sin(t * 3))
    ctx.new_sub_path()
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.restore()
    ctx.fill()
    for side in (-1, 1):
        sw = 2.5 * math.sin(t * 1.3 + side)
        poly(ctx, [(side * 4, -50), (side * 34, -44), (side * (31 + sw), 10), (side * (27 + sw), 60), (side * (17 + sw), 64),
                   (side * (20 + sw * 0.5), 20), (side * 17, -18)])
        ctx.fill()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(a)


def face_eyes(x, y, s=1.0):
    return [(x - 12 * s, y - 6 * s), (x + 12 * s, y - 6 * s)]


def ghost_hands(ctx, P, x, y, a):
    """Two pale hands gripping the rim of the well."""
    if a <= 0.01:
        return
    skin = S.mix3(P['white'], (0.80, 0.80, 0.76), 0.5)
    ctx.push_group()
    ctx.set_source_rgb(*skin)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for side in (-1, 1):
        hx = x + side * 64
        ctx.save()
        ctx.translate(hx, y - 4)
        ctx.scale(15, 7)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()
        ctx.set_line_width(4.2)
        for f in range(4):
            fx = hx + (f - 1.5) * 7
            ctx.move_to(fx, y - 6)
            ctx.curve_to(fx + side * 2, y + 4, fx + side * 3, y + 12, fx + side * 1, y + 19 + (f % 2) * 3)
        ctx.stroke()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(a)


# ------------------------------------------------------------------ places
class Place:
    name, outdoor = 'place', True
    x_range = (-300, 2300)
    spots = dict(start=0, mid=960, end=1900)
    moon = (1350, 210, 95)

    def ground(self, x):
        return S.gy(x)

    def layers(self):
        return []

    def lights(self, t, P, st):
        return []


class Derb(Place):
    """An old medina street seen from the side: house fronts, a wooden door, a wall lantern, a passage."""
    name = 'derb'
    x_range = (-400, 2700)
    spots = dict(start=-150, lantern=1080, door=1320, window=620, passage=2150, mid=900, end=2500)
    moon = (1400, 190, 88)

    def __init__(self, seed=11):
        r = random.Random(seed)
        self.blocks, x = [], -1000
        while x < 3600:
            w = r.uniform(280, 520)
            self.blocks.append((x, w, r.uniform(360, 540), r.uniform(0, 0.35)))
            x += w
        self.windows = []
        for (bx, bw, top, _) in self.blocks:
            for k in range(r.randint(0, 2)):
                wx = bx + r.uniform(0.15, 0.75) * bw
                if abs(wx - self.spots['door']) < 160 or abs(wx - self.spots['lantern']) < 70:
                    continue
                self.windows.append((wx, r.uniform(top + 60, 640), r.uniform(26, 40), r.uniform(34, 52), r.random() < 0.35))
        self.doors = [(self.spots['door'], 150, 250, 'main')] + [(x, r.uniform(90, 120), r.uniform(170, 210), 'small')
                                                               for x in (180, 2650, -480) if x != self.spots['door']]
        self.sky_blocks = [(x, r.uniform(120, 300), r.uniform(60, 200)) for x in range(-900, 3200, 180)]

    def ground(self, x):
        return G0

    def layers(self):
        return [(0.03, self.sky), (0.25, self.skyline), (1.0, self.facade), (1.0, self.street), (1.45, self.front)]

    def sky(self, ctx, t, P, st):
        sky(ctx, t, P, self.moon, vertical=st.get('vertical', False))

    def skyline(self, ctx, t, P, st):
        ctx.set_source_rgb(*P['far'])
        for x, w, h in self.sky_blocks:
            ctx.rectangle(x, 560 - h, w, h + 300)
        ctx.rectangle(1560, 180, 46, 520)
        ctx.rectangle(1552, 168, 62, 18)
        ctx.rectangle(1568, 140, 30, 30)
        ctx.fill()
        ctx.new_sub_path()
        ctx.arc(520, 470, 95, math.pi, TAU)
        ctx.fill()

    def facade(self, ctx, t, P, st):
        for (x, w, top, shade) in self.blocks:
            rect(ctx, x, top, w + 1, G0 - top + 2, S.mix3(P['wall'], P['wall_dark'], shade))
            ctx.set_source_rgb(*P['wall_dark'])
            for k in range(int(w // 34)):
                ctx.rectangle(x + 6 + k * 34, top - 12, 20, 14)
            ctx.rectangle(x, top - 2, w, 6)
            ctx.fill()
            ctx.set_line_width(2)
            ctx.move_to(x + w * 0.3, top + 40)
            ctx.line_to(x + w * 0.34, top + 110)
            ctx.line_to(x + w * 0.31, top + 160)
            ctx.stroke()
        rect(ctx, -2000, G0 - 26, 7000, 26, P['wall_dark'])
        for (wx, wy, ww, wh, lit) in self.windows:
            rect(ctx, wx - ww / 2 - 6, wy - 6, ww + 12, wh + 12, P['wall_dark'])
            if lit:
                fl = 0.8 + 0.2 * math.sin(t * 1.7 + wx)
                rect(ctx, wx - ww / 2, wy, ww, wh, tuple(min(1, c * fl) for c in WARM))
            ctx.set_source_rgb(*P['near'])
            ctx.set_line_width(3)
            for k in range(1, 3):
                ctx.move_to(wx - ww / 2 + ww * k / 3, wy)
                ctx.line_to(wx - ww / 2 + ww * k / 3, wy + wh)
            ctx.stroke()
        for (dx, dw, dh, kind) in self.doors:
            ctx.set_source_rgb(*P['wall_dark'])
            arch(ctx, dx, G0, dw + 34, dh + 26)
            ctx.fill()
            ctx.set_source_rgb(*S.mix3(P['near'], (0.6, 0.05, 0.03), 0.35 * st.get('door_glow', 0)))
            arch(ctx, dx, G0, dw, dh)
            ctx.fill()
            if kind == 'main':
                op = st.get('door', 0.0)
                for side in (-1, 1):
                    lw = dw / 2 * (1 - 0.82 * op)
                    x0 = dx - dw / 2 if side < 0 else dx + dw / 2 - lw
                    rect(ctx, x0, G0 - dh * 0.86, lw, dh * 0.86, S.mix3(P['wall_dark'], (0.16, 0.09, 0.05), 0.45))
                    ctx.set_source_rgb(*P['near'])
                    for k in range(1, 4):
                        ctx.rectangle(x0 + lw * k / 4 - 1, G0 - dh * 0.86, 2, dh * 0.86)
                    ctx.fill()
                    for k in range(5):
                        ctx.new_sub_path()
                        ctx.arc(x0 + lw / 2, G0 - dh * 0.8 + k * dh * 0.17, 3, 0, TAU)
                    ctx.fill()
        lx, ly = self.spots['lantern'], 560
        ctx.set_source_rgb(*P['near'])
        ctx.set_line_width(5)
        ctx.move_to(lx - 40, ly - 60)
        ctx.line_to(lx, ly - 60)
        ctx.line_to(lx, ly - 30)
        ctx.stroke()
        S.draw_lantern(ctx, lx, ly, 0.05 * math.sin(t * 1.3), st.get('lamp', 1.0), P['near'])
        px = self.spots['passage']
        ctx.set_source_rgb(*P['wall_dark'])
        ctx.rectangle(px - 260, 250, 520, 200)
        ctx.fill()
        ctx.set_source_rgb(*P['near'])
        arch(ctx, px, G0, 360, 560, 0.05)
        ctx.fill()

    def street(self, ctx, t, P, st):
        rect(ctx, -3000, G0, 9000, 800, P['floor'])
        r = np.random.RandomState(5)
        ctx.set_source_rgba(*P['stone'], 0.55)
        for _ in range(170):
            x, y = r.uniform(-900, 3400), G0 + 8 + r.rand() ** 1.6 * 220
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(r.uniform(14, 30) * (1 + (y - G0) / 200), r.uniform(4, 8) * (1 + (y - G0) / 200))
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.fill()

    def front(self, ctx, t, P, st):
        ctx.set_source_rgb(*P['near'])
        for x0, x1, s in ((-1300, -700, 1), (3150, 3750, -1)):
            ctx.rectangle(x0, -600, x1 - x0, 2400)
            inner = x1 if s > 0 else x0
            ctx.move_to(inner, -600)
            ctx.line_to(inner, 40)
            ctx.curve_to(inner + s * 40, -70, inner + s * 180, -140, inner + s * 420, -150)
            ctx.line_to(inner + s * 420, -600)
            ctx.close_path()
            ctx.fill()
            ctx.rectangle(inner - (14 if s > 0 else -14) - 7, 120, 14, 1400)
            ctx.fill()
        ctx.set_line_width(3)
        ctx.move_to(-700, 170)
        ctx.curve_to(400, 260, 1400, 250, 3150, 160)
        ctx.stroke()

    def lights(self, t, P, st):
        lamp = st.get('lamp', 1.0)
        out = [(self.spots['lantern'], 568, 1.0, 300, WARM, 0.45 * lamp)]
        for (wx, wy, ww, wh, lit) in self.windows:
            if lit:
                out.append((wx, wy + wh / 2, 1.0, 90, WARM, 0.25))
        if st.get('door_glow', 0) > 0:
            out.append((self.spots['door'], G0 - 110, 1.0, 260, (1.0, 0.12, 0.06), 0.5 * st['door_glow']))
        return out


class House(Place):
    """An old house's courtyard (الحوش) open to the sky: arches, zellige, a fig tree and a well."""
    name = 'house'
    x_range = (-200, 2200)
    spots = dict(start=60, door=380, well=1180, tree=1720, mid=960, end=2000)
    moon = (1250, 140, 80)

    def ground(self, x):
        return G0

    def layers(self):
        return [(0.03, self.sky), (0.72, self.backwall), (1.0, self.floor), (1.0, self.tree), (1.0, self.well), (1.4, self.front)]

    def sky(self, ctx, t, P, st):
        sky(ctx, t, P, self.moon, 80, vertical=st.get('vertical', False))

    def backwall(self, ctx, t, P, st):
        rect(ctx, -1500, 330, 5500, 800, P['wall'])
        ctx.set_source_rgb(*P['wall_dark'])
        for k in range(60):
            ctx.rectangle(-1500 + k * 90, 318, 54, 16)
        ctx.fill()
        rect(ctx, -1500, 760, 5500, 150, P['trim'])
        ctx.set_source_rgb(*P['wall_dark'])
        for k in range(160):
            cx = -1500 + k * 36
            for row, cy in enumerate((790, 830, 870)):
                x = cx + (18 if row % 2 else 0)
                poly(ctx, [(x, cy - 12), (x + 12, cy), (x, cy + 12), (x - 12, cy)])
        ctx.fill()
        for ax, aw, ah in ((-260, 230, 330), (960, 300, 410), (2180, 230, 330)):
            ctx.set_source_rgb(*P['wall_dark'])
            arch(ctx, ax, 900, aw + 40, ah + 30)
            ctx.fill()
            g = cairo.LinearGradient(0, 900 - ah, 0, 900)
            g.add_color_stop_rgb(0, *S.mix3(P['near'], P['wall_dark'], 0.35))
            g.add_color_stop_rgb(1, *S.mix3(P['near'], P['wall'], 0.55))
            ctx.set_source(g)
            arch(ctx, ax, 900, aw, ah)
            ctx.fill()
        for wx in (430, 1500):
            rect(ctx, wx - 40, 470, 80, 100, P['wall_dark'])
            rect(ctx, wx - 30, 480, 60, 80, S.mix3(P['near'], WARM, 0.25 if wx == 1500 else 0.0))
            ctx.set_source_rgb(*P['wall_dark'])
            ctx.set_line_width(3)
            for k in range(1, 4):
                ctx.move_to(wx - 30 + 15 * k, 480)
                ctx.line_to(wx - 30 + 15 * k, 560)
                ctx.move_to(wx - 30, 480 + 20 * k)
                ctx.line_to(wx + 30, 480 + 20 * k)
            ctx.stroke()
        dx = self.spots['door']
        op = st.get('door', 0.0)
        rect(ctx, dx - 70, 690, 140, 210, P['wall_dark'])
        rect(ctx, dx - 60, 700, 120, 200, P['near'])
        rect(ctx, dx - 60, 700, 120 * (1 - 0.8 * op), 200, S.mix3(P['wall_dark'], (0.16, 0.09, 0.05), 0.4))

    def floor(self, ctx, t, P, st):
        rect(ctx, -3000, G0, 9000, 800, P['floor'])
        ctx.set_source_rgba(*P['stone'], 0.6)
        ctx.set_line_width(2)
        for k in range(-30, 60):
            x = k * 80
            ctx.move_to(x, G0)
            ctx.line_to(960 + (x - 960) * 2.6, G0 + 400)
        for y in (G0 + 18, G0 + 50, G0 + 100, G0 + 170):
            ctx.move_to(-3000, y)
            ctx.line_to(6000, y)
        ctx.stroke()

    def tree(self, ctx, t, P, st):
        x, yb = self.spots['tree'], G0
        ctx.set_source_rgb(*P['near'])
        pts_l, pts_r = [], []
        for k in range(10):
            u = k / 9
            cx = x + 40 * math.sin(u * 4)
            w = 46 * (1 - 0.5 * u)
            pts_l.append((cx - w / 2, yb - u * 330))
            pts_r.append((cx + w / 2, yb - u * 330))
        poly(ctx, pts_l + pts_r[::-1])
        ctx.fill()
        r = np.random.RandomState(8)
        sw = 0.02 * math.sin(t * 0.9)
        for _ in range(26):
            a, d = r.uniform(0, TAU), r.uniform(0, 1) ** 0.6
            lx, ly = x + 30 + math.cos(a) * d * 190, yb - 380 + math.sin(a) * d * 110
            s = r.uniform(26, 44)
            ctx.save()
            ctx.translate(lx, ly)
            ctx.rotate(r.uniform(0, TAU) + sw)
            for aa in (-0.9, 0.0, 0.9):
                ctx.new_sub_path()
                ctx.arc(math.sin(aa) * s * 0.45, -math.cos(aa) * s * 0.45, s * 0.42, 0, TAU)
            ctx.new_sub_path()
            ctx.arc(0, 0, s * 0.4, 0, TAU)
            ctx.restore()
            ctx.fill()

    def well(self, ctx, t, P, st):
        x = self.spots['well']
        rect(ctx, x - 112, 808, 224, 94, P['stone'])
        ctx.set_source_rgb(*P['wall_dark'])
        ctx.set_line_width(2.5)
        for y in (832, 858, 884):
            ctx.move_to(x - 112, y)
            ctx.line_to(x + 112, y)
        r = np.random.RandomState(3)
        for y0, y1 in ((808, 832), (832, 858), (858, 884), (884, 902)):
            for k in range(5):
                xx = x - 112 + (k + (0.5 if y0 % 2 else 0)) * 48 + r.uniform(-6, 6)
                if x - 112 < xx < x + 112:
                    ctx.move_to(xx, y0)
                    ctx.line_to(xx, y1)
        ctx.stroke()
        ctx.save()
        ctx.translate(x, 808)
        ctx.scale(118, 20)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.set_source_rgb(*P['stone'])
        ctx.fill()
        ctx.save()
        ctx.translate(x, 806)
        ctx.scale(96, 13)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.set_source_rgb(*P['near'])
        ctx.fill()
        fa = st.get('face', 0.0)
        if fa > 0.01:
            ctx.save()
            ctx.rectangle(x - 400, -2000, 800, 2806)
            ctx.save()
            ctx.translate(x, 806)
            ctx.scale(96, 13)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.clip()
            ghost_face(ctx, t, P, x, 806 - 78 * st.get('face_rise', 1.0), fa)
            ctx.restore()
            ctx.save()
            ctx.rectangle(x - 130, 806, 260, 40)
            ctx.clip()
            ctx.new_path()
            for rx, ry, cy in ((118, 20, 808), (96, 13, 806)):
                ctx.save()
                ctx.translate(x, cy)
                ctx.scale(rx, ry)
                ctx.new_sub_path()
                ctx.arc(0, 0, 1, 0, TAU)
                ctx.restore()
            ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            ctx.set_source_rgb(*P['stone'])
            ctx.fill()
            ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
            ctx.restore()
            ghost_hands(ctx, P, x, 812, fa * min(1.0, st.get('face_rise', 1.0) * 1.4))
        ctx.set_source_rgb(*P['near'])
        for px in (x - 104, x + 96):
            ctx.rectangle(px, 600, 14, 214)
        ctx.rectangle(x - 118, 592, 236, 16)
        ctx.fill()
        ctx.new_sub_path()
        ctx.arc(x, 626, 16, 0, TAU)
        ctx.fill()
        ctx.set_line_width(2)
        ctx.move_to(x, 626)
        ctx.line_to(x + 2 * math.sin(t), 790)
        ctx.stroke()
        poly(ctx, [(x - 72, 806), (x - 40, 806), (x - 45, 790), (x - 67, 790)])
        ctx.fill()

    def front(self, ctx, t, P, st):
        ctx.set_source_rgb(*P['near'])
        ctx.rectangle(-900, -500, 560, 2200)
        ctx.fill()
        ctx.move_to(-340, -500)
        ctx.line_to(-340, 260)
        ctx.curve_to(-200, 60, 200, -40, 600, -60)
        ctx.line_to(600, -500)
        ctx.close_path()
        ctx.fill()

    def lights(self, t, P, st):
        out = [(1500, 520, 0.72, 160, WARM, 0.22)]
        if st.get('face', 0) > 0.01:
            fx, fy = self.spots['well'], 806 - 78 * st.get('face_rise', 1.0)
            out += [(ex, ey, 1.0, 30, EYE, 0.95 * st['face']) for ex, ey in face_eyes(fx, fy)]
            out.append((fx, fy, 1.0, 240, (0.7, 0.75, 0.8), 0.16 * st['face']))
        return out


class Room(Place):
    """Inside an old room: moonlit barred window, sedari, a low table with a candle, a mirror, a door."""
    name, outdoor = 'room', False
    x_range = (100, 1900)
    spots = dict(start=220, window=640, table=1060, mirror=1480, door=1800, mid=960, end=1750)

    def ground(self, x):
        return G0

    def layers(self):
        return [(0.75, self.backwall), (0.88, self.sedari), (1.0, self.floor), (1.0, self.table), (1.35, self.front)]

    def backwall(self, ctx, t, P, st):
        rect(ctx, -2000, -800, 6000, 2000, P['wall'])
        rect(ctx, -2000, 700, 6000, 210, P['trim'])
        ctx.set_source_rgb(*P['wall_dark'])
        for k in range(120):
            x = -2000 + k * 50
            poly(ctx, [(x, 740), (x + 25, 765), (x, 790), (x - 25, 765)])
            poly(ctx, [(x + 25, 815), (x + 50, 840), (x + 25, 865), (x, 840)])
        ctx.fill()
        rect(ctx, -2000, 690, 6000, 12, P['wall_dark'])
        wx = self.spots['window']
        rect(ctx, wx - 120, 250, 240, 300, P['wall_dark'])
        g = cairo.LinearGradient(0, 260, 0, 540)
        g.add_color_stop_rgb(0, *P['sky_top'])
        g.add_color_stop_rgb(1, *P['sky_hor'])
        ctx.set_source(g)
        ctx.rectangle(wx - 100, 268, 200, 264)
        ctx.fill()
        ctx.set_source_rgb(*P['moon'])
        ctx.new_sub_path()
        ctx.arc(wx + 40, 330, 30, 0, TAU)
        ctx.fill()
        ctx.set_source_rgb(*P['near'])
        for k in range(1, 5):
            ctx.rectangle(wx - 100 + k * 40 - 3, 268, 6, 264)
        ctx.rectangle(wx - 100, 395, 200, 6)
        ctx.fill()
        mx = self.spots['mirror']
        ctx.set_source_rgb(*P['wall_dark'])
        ctx.save()
        ctx.translate(mx, 450)
        ctx.scale(78, 112)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()
        ctx.set_source_rgb(*S.mix3(P['near'], P['shaft'], 0.18))
        ctx.save()
        ctx.translate(mx, 450)
        ctx.scale(64, 98)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()
        fa = st.get('face', 0.0)
        if fa > 0.01:
            ctx.save()
            ctx.translate(mx, 450)
            ctx.scale(64, 98)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.save()
            ctx.clip()
            ghost_face(ctx, t, P, mx, 470, fa, 0.95)
            ctx.restore()
        dx = self.spots['door']
        op = st.get('door', 0.0)
        rect(ctx, dx - 100, 420, 200, 490, P['wall_dark'])
        rect(ctx, dx - 86, 434, 172, 476, S.mix3(P['near'], (0.6, 0.05, 0.03), 0.4 * st.get('door_glow', 0)))
        rect(ctx, dx - 86, 434, 172 * (1 - 0.85 * op), 476, S.mix3(P['wall_dark'], (0.16, 0.09, 0.05), 0.4))
        rect(ctx, -2000, -800, 6000, 920, P['wall_dark'])

    def sedari(self, ctx, t, P, st):
        ctx.set_source_rgb(*P['near'])
        ctx.rectangle(-600, 800, 1500, 110)
        ctx.fill()
        for k in range(8):
            ctx.save()
            ctx.translate(-480 + k * 170, 790)
            ctx.scale(70, 40)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, math.pi, TAU)
            ctx.restore()
            ctx.fill()

    def floor(self, ctx, t, P, st):
        rect(ctx, -3000, G0, 9000, 800, P['floor'])
        sx = self.spots['window']
        g = cairo.LinearGradient(sx, 532, sx + 260, 1100)
        g.add_color_stop_rgba(0, *P['shaft'], 0.16)
        g.add_color_stop_rgba(0.55, *P['shaft'], 0.07)
        g.add_color_stop_rgba(1, *P['shaft'], 0.0)
        ctx.set_source(g)
        poly(ctx, [(sx - 100, 532), (sx + 100, 532), (sx + 520, 1100), (sx + 160, 1100)])
        ctx.fill()
        ctx.set_source_rgba(*P['shaft'], 0.10)
        poly(ctx, [(sx + 105, G0 + 2), (sx + 250, G0 + 2), (sx + 330, G0 + 60), (sx + 150, G0 + 60)])
        ctx.fill()

    def table(self, ctx, t, P, st):
        x = self.spots['table']
        ctx.set_source_rgb(*P['near'])
        ctx.save()
        ctx.translate(x, 840)
        ctx.scale(120, 18)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, TAU)
        ctx.restore()
        ctx.fill()
        ctx.rectangle(x - 90, 840, 180, 60)
        ctx.fill()
        ctx.rectangle(x - 8, 790, 16, 50)
        ctx.fill()
        f = st.get('lamp', 1.0) * (1 + 0.08 * math.sin(t * 13) + 0.05 * math.sin(t * 29))
        if f > 0.05:
            ctx.set_source_rgb(*[min(1.0, c * (0.6 + 0.5 * f)) for c in WARM])
            ctx.save()
            ctx.translate(x + 2 * math.sin(t * 7), 776)
            ctx.scale(6, 14)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.fill()

    def front(self, ctx, t, P, st):
        ctx.set_source_rgb(*P['near'])
        pts = [(2050, -500)] + [(1990 + 25 * math.sin(y * 0.02 + t * 0.6), y) for y in range(-500, 1300, 40)] + [(2050, 1300), (2600, 1300), (2600, -500)]
        poly(ctx, pts)
        ctx.fill()

    def lights(self, t, P, st):
        f = st.get('lamp', 1.0) * (1 + 0.08 * math.sin(t * 13) + 0.05 * math.sin(t * 29))
        out = [(self.spots['table'], 776, 1.0, 330, WARM, 0.5 * f), (self.spots['window'], 400, 0.75, 260, P['shaft'], 0.18)]
        if st.get('face', 0) > 0.01:
            out += [(ex, ey, 0.75, 28, EYE, 0.9 * st['face']) for ex, ey in face_eyes(self.spots['mirror'], 470, 0.95)]
        if st.get('door_glow', 0) > 0:
            out.append((self.spots['door'], 680, 0.75, 300, (1.0, 0.12, 0.06), 0.5 * st['door_glow']))
        return out


class Cemetery(Place):
    """The douar's cemetery: low graves with headstones, a white koubba, a dead tree with crows."""
    name = 'cemetery'
    x_range = (-300, 2400)
    spots = dict(start=-100, tree=520, grave=1150, koubba=1560, mid=960, end=2200)
    moon = (1480, 200, 92)

    def __init__(self, seed=17):
        r = random.Random(seed)
        self.back = [(r.uniform(-700, 3000), r.uniform(0.55, 0.8)) for _ in range(26)]
        self.front_graves = [(x + r.uniform(-50, 50), r.uniform(0.9, 1.1)) for x in range(-500, 3000, 230)]

    def layers(self):
        return [(0.03, self.sky), (0.18, self.hills), (0.45, self.koubba), (0.8, self.graves_back), (1.0, self.ground_), (1.0, self.graves),
                (1.0, self.tree), (1.4, self.framing)]

    def sky(self, ctx, t, P, st):
        sky(ctx, t, P, self.moon, vertical=st.get('vertical', False))

    def hills(self, ctx, t, P, st):
        S.draw_ridge(ctx, S.FAR_X, S.FAR_Y, P['far'])

    def koubba(self, ctx, t, P, st):
        x, yb = self.spots['koubba'], 760
        S.draw_ridge(ctx, S.MID_X, S.MID_Y + 20, P['mid'])
        rect(ctx, x - 120, yb - 200, 240, 260, P['white'])
        ctx.set_source_rgb(*P['white'])
        ctx.new_sub_path()
        ctx.arc(x, yb - 200, 112, math.pi, TAU)
        ctx.fill()
        ctx.rectangle(x - 4, yb - 345, 8, 40)
        ctx.fill()
        ctx.new_sub_path()
        ctx.arc(x, yb - 352, 12, 0, TAU)
        ctx.fill()
        ctx.set_source_rgb(*P['mid'])
        arch(ctx, x, yb + 60, 70, 140)
        ctx.fill()
        rect(ctx, -1500, yb - 40, 1300 + 1300, 100, P['mid'])
        for k in range(30):
            rect(ctx, -1500 + k * 90, yb - 56, 50, 18, P['mid'])

    def graves_back(self, ctx, t, P, st):
        for (x, s) in self.back:
            self.grave(ctx, x, 880, s * 0.8, P, P['mid'])

    def grave(self, ctx, x, yb, s, P, col):
        ctx.set_source_rgb(*S.mix3(col, P['white'], 0.25))
        ctx.save()
        ctx.translate(x, yb)
        ctx.scale(95 * s, 26 * s)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, math.pi, TAU)
        ctx.restore()
        ctx.fill()
        ctx.set_source_rgb(*col)
        ctx.rectangle(x - 92 * s, yb - 72 * s, 18 * s, 72 * s)
        ctx.rectangle(x + 80 * s, yb - 36 * s, 14 * s, 36 * s)
        ctx.fill()
        ctx.new_sub_path()
        ctx.arc(x - 83 * s, yb - 72 * s, 9 * s, math.pi, TAU)
        ctx.fill()

    def ground_(self, ctx, t, P, st):
        S.draw_ground(ctx, {'near': P['near']}, t)

    def graves(self, ctx, t, P, st):
        for (x, s) in self.front_graves:
            self.grave(ctx, x, self.ground(x) + 6, s, P, P['near'])

    def tree(self, ctx, t, P, st):
        x = self.spots['tree']
        dead_tree(ctx, x, self.ground(x) + 4, 1.15, 23, P['near'])
        for (cx, cy, s) in ((x - 120, 560, 1.0), (x + 90, 520, 0.9), (x + 30, 470, 0.8)):
            crow(ctx, cx, cy + 2 * math.sin(t * 2 + cx), s * 1.3, P['near'])

    def framing(self, ctx, t, P, st):
        S.draw_framing(ctx, t, P['near'])


class Valley(Place):
    """The river valley of «عيشة قنديشة»: palms, douar, reeds and the dead tree."""
    name = 'valley'
    x_range = (-300, 2500)
    spots = dict(start=60, tree=1705, woman=1600, mid=1100, end=2300)
    moon = S.MOON

    def ground(self, x):
        return S.gy(x)

    def layers(self):
        return [(0.03, self.sky), (0.08, self.clouds), (0.18, self.far), (0.45, self.mid), (0.8, self.river), (1.0, self.ground_),
                (1.4, self.framing)]

    def sky(self, ctx, t, P, st):
        sky(ctx, t, P, self.moon, vertical=st.get('vertical', False))

    def clouds(self, ctx, t, P, st):
        S.draw_clouds(ctx, P, t)

    def far(self, ctx, t, P, st):
        S.draw_ridge(ctx, S.FAR_X, S.FAR_Y, P['far'])

    def mid(self, ctx, t, P, st):
        S.draw_ridge(ctx, S.MID_X, S.MID_Y, P['mid'])
        for (x, h, lean, seed) in S.PALMS:
            S.draw_palm(ctx, x, h, lean, seed, t, P['mid'])
        S.draw_village(ctx, P['mid'], t)

    def river(self, ctx, t, P, st):
        S.draw_river(ctx, P)

    def ground_(self, ctx, t, P, st):
        S.draw_ground(ctx, {'near': P['near']}, t)
        S.draw_tree(ctx, {'near': P['near']})

    def framing(self, ctx, t, P, st):
        S.draw_framing(ctx, t, P['near'])


class Forest(Place):
    """An olive grove at night: a path between gnarled trees, branches overhead."""
    name = 'forest'
    x_range = (-300, 2400)
    spots = dict(start=-100, tree=1300, mid=960, end=2200)
    moon = (1150, 170, 85)

    def __init__(self, seed=29):
        r = random.Random(seed)
        self.far_trees = [(x + r.uniform(-40, 40), r.uniform(120, 210)) for x in range(-900, 3200, 140)]
        self.mid_trees = [(x + r.uniform(-80, 80), r.uniform(330, 430), r.randint(0, 999)) for x in range(-700, 3100, 420)]
        self.rocks = [(r.uniform(-600, 3000), r.uniform(18, 46)) for _ in range(22)]

    def layers(self):
        return [(0.03, self.sky), (0.25, self.far), (0.6, self.mid), (1.0, self.ground_), (1.0, self.big_tree), (1.45, self.branches)]

    def sky(self, ctx, t, P, st):
        sky(ctx, t, P, self.moon, vertical=st.get('vertical', False))

    def far(self, ctx, t, P, st):
        ctx.set_source_rgb(*P['far'])
        ctx.rectangle(-2000, 660, 6000, 640)
        ctx.fill()
        for x, h in self.far_trees:
            ctx.save()
            ctx.translate(x, 690 - h * 0.4)
            ctx.scale(104, h * 0.6)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.fill()

    def mid(self, ctx, t, P, st):
        rect(ctx, -2000, 840, 6000, 600, P['mid'])
        for x, h, seed in self.mid_trees:
            olive(ctx, x, 850, h, seed, P['mid'], math.sin(t * 0.7))

    def ground_(self, ctx, t, P, st):
        rect(ctx, -3000, G0 - 6, 9000, 800, P['near'])
        ctx.set_source_rgba(*P['floor'], 1.0)
        poly(ctx, [(-3000, G0 + 30), (6000, G0 + 30), (6000, G0 + 120), (-3000, G0 + 120)])
        ctx.fill()
        ctx.set_source_rgb(*P['near'])
        for x, s in self.rocks:
            ctx.save()
            ctx.translate(x, G0 + 4)
            ctx.scale(s, s * 0.55)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, math.pi, TAU)
            ctx.restore()
            ctx.fill()
        S.draw_ground(ctx, {'near': P['near']}, t)

    def big_tree(self, ctx, t, P, st):
        olive(ctx, self.spots['tree'], G0 + 6, 560, 4, P['near'], math.sin(t * 0.6))

    def branches(self, ctx, t, P, st):
        ctx.set_source_rgb(*P['near'])
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for (x0, y0, x1, y1, w) in ((-700, -150, 300, 160, 60), (300, 160, 620, 120, 28), (2900, -100, 2100, 200, 55), (2100, 200, 1800, 150, 24)):
            ctx.set_line_width(w)
            ctx.move_to(x0, y0)
            ctx.curve_to((x0 + x1) / 2, y0 + 40, (x0 + x1) / 2, y1 - 30, x1, y1)
            ctx.stroke()
        r = np.random.RandomState(12)
        for (cx, cy) in ((420, 170), (200, 120), (1950, 190), (2200, 160)):
            for _ in range(14):
                ctx.save()
                ctx.translate(cx + r.uniform(-130, 130), cy + r.uniform(-60, 70) + 4 * math.sin(t * 0.8))
                ctx.scale(r.uniform(24, 46), r.uniform(14, 24))
                ctx.new_sub_path()
                ctx.arc(0, 0, 1, 0, TAU)
                ctx.restore()
                ctx.fill()


PLACES = dict(derb=Derb, house=House, room=Room, cemetery=Cemetery, valley=Valley, forest=Forest)


def make_place(name):
    return PLACES[name]()


# ------------------------------------------------------------------ characters
def draw_oldwoman(ctx, x, yb, t, phase, moving, facing, col):
    """A bent old woman in a dark haik, leaning on a cane."""
    ctx.save()
    ctx.translate(x, yb)
    ctx.scale(facing, 1)
    ctx.set_source_rgb(*col)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    sw = math.sin(phase) * 0.18 * moving
    bob = -abs(math.sin(phase)) * 3 * moving
    for k in (0, 1):
        a = sw * (1 if k else -1)
        ctx.set_line_width(9)
        ctx.move_to(-6 + 8 * k, -70)
        ctx.line_to(-6 + 8 * k + 70 * math.sin(a), -70 + 70 * math.cos(a))
        ctx.stroke()
    ctx.translate(0, bob)
    ctx.move_to(-60, -10)
    ctx.curve_to(-70, -90, -40, -170, 10, -205)
    ctx.curve_to(40, -220, 75, -205, 82, -185)
    ctx.curve_to(70, -150, 60, -110, 64, -10)
    ctx.curve_to(30, -2, -20, -2, -60, -10)
    ctx.close_path()
    ctx.fill()
    ctx.new_sub_path()
    ctx.arc(78, -192, 24, 0, TAU)
    ctx.fill()
    poly(ctx, [(96, -186), (108, -176), (94, -174)])
    ctx.fill()
    ca = 0.25 + 0.15 * math.sin(phase) * moving
    hx, hy = 70 + 70 * math.sin(0.9), -150 + 70 * math.cos(0.9)
    ctx.set_line_width(12)
    ctx.move_to(40, -150)
    ctx.line_to(hx, hy)
    ctx.stroke()
    ctx.set_line_width(6)
    ctx.move_to(hx, hy - 10)
    ctx.line_to(hx + 160 * math.sin(ca) * 0.25 + 10, 2)
    ctx.stroke()
    ctx.restore()


def draw_child(ctx, x, yb, t, phase, moving, run, facing, col):
    """A child in a little djellaba: big head, short legs, arms swinging."""
    ctx.save()
    ctx.translate(x, yb)
    ctx.scale(facing, 1)
    ctx.set_source_rgb(*col)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    amp = (0.5 + 0.3 * run) * moving
    bob = -abs(math.sin(phase)) * (3 + 5 * run) * moving
    for k in (1, 0):
        th = amp * math.sin(phase + k * math.pi)
        lift = (6 + 12 * run) * moving * max(0.0, math.cos(phase + k * math.pi))
        kx, ky = 36 * math.sin(th + 0.12 * run), -66 + 34 * math.cos(th)
        fx, fy = kx + 34 * math.sin(th - 0.35 * run), ky + 34 * math.cos(th) - lift
        ctx.set_line_width(10)
        ctx.move_to(0, -66)
        ctx.line_to(kx, ky)
        ctx.line_to(fx, min(fy, 0))
        ctx.stroke()
        poly(ctx, [(fx - 5, min(fy, 0) - 5), (fx + 15, min(fy, 0) - 3), (fx + 14, min(fy, 0) + 3), (fx - 5, min(fy, 0) + 3)])
        ctx.fill()
    ctx.translate(0, bob)
    ctx.translate(0, -66)
    ctx.rotate(0.05 * moving + 0.22 * run)
    ctx.translate(0, 66)
    ctx.move_to(-22, -146)
    ctx.curve_to(-30, -120, -36, -90, -38, -60)
    ctx.line_to(36, -60)
    ctx.curve_to(32, -92, 28, -122, 22, -146)
    ctx.close_path()
    ctx.fill()
    ctx.new_sub_path()
    ctx.arc(-18, -144, 13, 0, TAU)
    ctx.fill()
    ctx.new_sub_path()
    ctx.arc(4, -176, 25, 0, TAU)
    ctx.fill()
    poly(ctx, [(27, -180), (35, -173), (27, -168)])
    ctx.fill()
    for k in range(5):
        a = -2.4 + k * 0.42
        ctx.move_to(4 + 22 * math.cos(a), -176 + 22 * math.sin(a))
        ctx.line_to(4 + 33 * math.cos(a + 0.12), -176 + 33 * math.sin(a + 0.12))
        ctx.line_to(4 + 22 * math.cos(a + 0.3), -176 + 22 * math.sin(a + 0.3))
    ctx.fill()
    for k in (1, 0):
        a = -amp * 1.1 * math.sin(phase + k * math.pi) + 0.25 * run
        ex, ey = 2 + 30 * math.sin(a), -138 + 30 * math.cos(a)
        hx, hy = ex + 26 * math.sin(a + 0.5 + 0.6 * run), ey + 26 * math.cos(a + 0.5 + 0.6 * run)
        ctx.set_line_width(12 if k else 10)
        ctx.move_to(2, -138)
        ctx.line_to(ex, ey)
        ctx.stroke()
        ctx.set_line_width(7)
        ctx.move_to(ex, ey)
        ctx.line_to(hx, hy)
        ctx.stroke()
        ctx.new_sub_path()
        ctx.arc(hx, hy, 5.5, 0, TAU)
        ctx.fill()
    ctx.restore()


def draw_djinn(ctx, x, yb, t, alpha, col, reach=0.0):
    """A tall thin shape in rags, long arms reaching, horns; it floats and its hem turns to smoke."""
    if alpha <= 0.01:
        return
    ctx.push_group()
    ctx.translate(x, yb - 30 - 12 * math.sin(t * 1.3))
    ctx.set_source_rgb(*col)
    pts = [(-40, -380), (40, -380), (60, -250)]
    for k in range(13):
        u = k / 12
        pts.append((70 - u * 140, -40 + 26 * math.sin(t * 3 + u * 11) * (0.4 + 0.6 * abs(math.sin(u * 7)))))
    pts += [(-60, -250)]
    poly(ctx, pts)
    ctx.fill()
    ctx.new_sub_path()
    ctx.arc(0, -410, 36, 0, TAU)
    ctx.fill()
    for s in (-1, 1):
        poly(ctx, [(s * 16, -436), (s * 34, -490), (s * 30, -430)])
        ctx.fill()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for s in (-1, 1):
        a = 0.5 + reach * 0.9 + 0.08 * math.sin(t * 2 + s)
        ex, ey = s * (36 + 150 * math.sin(a)), -360 + 150 * math.cos(a)
        hx, hy = ex + s * 150 * math.sin(a + 0.3), ey + 150 * math.cos(a + 0.3)
        ctx.set_line_width(14)
        ctx.move_to(s * 36, -360)
        ctx.line_to(ex, ey)
        ctx.line_to(hx, hy)
        ctx.stroke()
        ctx.set_line_width(4)
        for f in range(4):
            fa = a + 0.3 + (f - 1.5) * 0.25
            ctx.move_to(hx, hy)
            ctx.line_to(hx + s * 40 * math.sin(fa), hy + 40 * math.cos(fa))
        ctx.stroke()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(alpha)


def djinn_eyes(x, yb, t):
    y = yb - 30 - 12 * math.sin(t * 1.3) - 412
    return [(x - 13, y), (x + 13, y)]


def man_state(x, phi, moving, run=0.0, facing=1, raise_=0.0, flinch=0.0):
    return {'x': x, 'phi': phi, 'amp': 1.0 if run else moving, 'run': run, 'facing': facing, 'raise': raise_,
            'flinch': flinch, 'dropped': False}


def draw_man(ctx, place, st, t, col, lantern=True, P=None):
    """The hooded man of the kandicha film, standing on this place's ground, with his lantern."""
    dy = place.ground(st['x']) - S.gy(st['x'])
    ctx.save()
    ctx.translate(0, dy)
    S.draw_man(ctx, st, col)
    light = None
    if lantern:
        hx, hy = S.man_hand_world(st)
        psi = 0.16 * math.sin(st['phi'] * 1.0) * st['amp'] + 0.04 * math.sin(t * 1.7)
        lx, ly = hx + 30 * math.sin(psi), hy + 30 * math.cos(psi)
        ctx.set_source_rgb(*col)
        ctx.set_line_width(1.8)
        ctx.move_to(hx, hy)
        ctx.line_to(hx + 12 * math.sin(psi), hy + 12 * math.cos(psi))
        ctx.stroke()
        S.draw_lantern(ctx, lx, ly, -psi, 1.0, col)
        light = (lx, ly + dy)
    ctx.restore()
    return light


def draw_woman(ctx, place, x, t, ws, col, facing=-1):
    ctx.save()
    ctx.translate(x, place.ground(x))
    ctx.scale(facing, ws.get('stretch', 1.0))
    ctx.push_group()
    S.draw_woman(ctx, t, ws, col)
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(ws.get('alpha', 1.0))
    ctx.restore()
    return [(x + facing * ex, place.ground(x) - 265 * ws.get('stretch', 1.0)) for ex in (-3.0, 7.0)]
