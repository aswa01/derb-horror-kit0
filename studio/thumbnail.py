"""YouTube thumbnail (1280x720 JPEG): the scariest moment of the episode with its title in the channel's style.

    python3 -I studio/thumbnail.py EPDIR [--title "..."] [--style shadows|images] [--at SECONDS]

Output: out/<EPDIR name>/<name>_thumbnail.jpg
"""
import argparse
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import episode as E  # noqa: E402
import plan as PL  # noqa: E402
import render as R  # noqa: E402
from library import S  # noqa: E402

K = S.K
W, H = 1280, 720
CREAM, RED, GOLD = (0.96, 0.93, 0.87), (0.86, 0.13, 0.10), (0.88, 0.71, 0.40)


def moment(ctx):
    """(shot index, story time) of the strongest picture: a face, red eyes, a door opening, else the first scare."""
    shots = ctx['plan']['shots']
    for ev, lag in (('face', 0.9), ('eyes', 0.6), ('door_open', 0.8)):
        for k, s in enumerate(shots):
            if ev in s.get('events', []):
                t = s.get('_t', {}).get(ev, (s['start'] + s['end']) / 2) + lag
                return k, min(t, s['end'] - 0.1)
    for k, s in enumerate(shots):
        if s.get('mood') == 'scare':
            return k, (s['start'] + s['end']) / 2
    k = len(shots) // 2
    return k, (shots[k]['start'] + shots[k]['end']) / 2


def lines_of(title):
    w = title.split()
    if len(title) <= 12 or len(w) < 2:
        return [title]
    best = min(range(1, len(w)), key=lambda c: abs(len(' '.join(w[:c])) - len(' '.join(w[c:]))))
    return [' '.join(w[:best]), ' '.join(w[best:])]


def make(ep, title=None, style='shadows', at=None, path=None, ctx=None):
    ctx = ctx or E.prepare(ep, title=title)
    title = E.episode_title(ep, title, ctx['plan'])
    st = E.Story(ctx, 'images' if style == 'images' else 'shadows', False, False, (W, H))
    k, t = moment(ctx)
    if at is not None:
        t = float(at)
        k = st.shot_index(t)
    shot = dict(st.shots[k])
    u = (t - shot['start']) / max(1e-3, shot['end'] - shot['start'])
    cx, cy, z = R.keyed(u, shot['cam'], shot.get('cam_ease', 'both'))
    z *= 1.12
    tgt = ctx['plan']['shots'][k].get('target')
    pl = PL.place_obj(shot['place'])
    if tgt in pl.spots:
        cx = pl.spots[tgt] + 0.18 * W / (z * H / 1080)
    shot['cam'] = [(0, (cx, cy, z))]
    shot['red'] = max(shot.get('red', 0.0), 0.65 if shot.get('mood') == 'scare' else 0.0)
    img = st.r.frame(shot, t, [], k)
    lut = np.clip((np.arange(256) / 255.0 - 0.5) * 1.25 + 0.5 + 0.03, 0, 1) ** 0.92 * 255
    img = cv2.LUT(img, lut.astype(np.uint8))
    right = True
    ramp = np.linspace(0, 1, W, dtype=np.float32)
    q = np.clip(((ramp if right else 1 - ramp) - 0.38) / 0.5, 0, 1)
    shade = 1 - 0.72 * q * q * (3 - 2 * q)
    img = (img.astype(np.float32) * shade[None, :, None]).astype(np.uint8)
    lines = lines_of(title)
    size = 150 if len(lines) == 1 else 132
    layers = []
    for n, ln in enumerate(lines):
        a, sz = K.fit_alpha(R.plain(ln), R.FONT_B, 0.5 * W, size)
        layers.append(K.make_layer(a, CREAM if n == 0 else RED, K.GLOW_RED, 1.0, sz, 70 + n, 0.95))
    tot = sum(L['th'] for L in layers) + 10 * (len(layers) - 1)
    y = H * 0.52 - tot / 2
    xc = W * (0.73 if right else 0.27)
    for L in layers:
        K.comp_layer(img, L, xc, y + L['th'] / 2, 1.0)
        y += L['th'] + 10
    ba, bs = K.fit_alpha('الدرب المظلم', R.FONT_B, 0.3 * W, 40)
    bh, bw = ba.shape[0] + 18, ba.shape[1] + 34
    bx = W - bw - 26 if right else 26
    by = 24
    cv2.rectangle(img, (bx, by), (bx + bw, by + bh), (150, 18, 14), -1)
    K.comp_layer(img, K.make_layer(ba, CREAM, (0, 0, 0), 0.0, bs, None, 0.5), bx + bw / 2, by + bh / 2, 1.0)
    path = path or os.path.join(ctx['od'], '%s_thumbnail.jpg' % E.slug(ep))
    cv2.imwrite(path, cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    E.log('thumbnail:', path)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ep')
    ap.add_argument('--title')
    ap.add_argument('--style', default='shadows', choices=['shadows', 'images'])
    ap.add_argument('--at', type=float)
    ap.add_argument('--out')
    a = ap.parse_args()
    make(a.ep, a.title, a.style, a.at, a.out)


if __name__ == '__main__':
    main()
