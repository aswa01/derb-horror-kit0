"""Vertical Short (1080x1920, under a minute) cut from the strongest part of an episode.

    python3 -I studio/short.py EPDIR [--title "..."] [--style shadows|motion|images] [--from S --to E] [--hook "..."]

The window is chosen from the story's moods and events and ends on a scare; a hook line opens it and an end card
«القصة كاملة على القناة» closes it. Output: out/<EPDIR name>/<name>_short.mp4
"""
import argparse
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import episode as E  # noqa: E402
import render as R  # noqa: E402
from library import S  # noqa: E402

K = S.K
A = E.SD.A
W, H = 1080, 1920
END_CARD = 3.5
MOOD_SCORE = dict(calm=0.0, tense=1.0, scare=3.0)


def best_window(ctx, lo=26.0, hi=50.0):
    """(start, end, i, j) in story time: consecutive caption units, ending on the strongest scare."""
    units, moods = E.story_units(ctx), ctx['moods']
    ev = [t for s in ctx['plan']['shots'] for t in s.get('_t', {}).values()]
    sc = [MOOD_SCORE[m] + 1.5 * sum(1 for t in ev if u['start'] - 0.3 <= t <= u['stop'] + 0.3) for u, m in zip(units, moods)]
    best = None
    for i in range(len(units)):
        for j in range(i, len(units)):
            t0, t1 = max(0.0, units[i]['start'] - 0.6), units[j]['stop'] + 1.6
            if j + 1 < len(units):
                t1 = min(t1, units[j + 1]['start'] - E.PL.LEAD - 0.05)
            if t1 - t0 > hi:
                break
            if t1 - t0 < lo and j + 1 < len(units):
                continue
            score = sum(sc[i:j + 1]) + (3.0 if moods[j] == 'scare' else 0.0) - 0.02 * (t1 - t0)
            if best is None or score > best[0]:
                best = (score, t0, t1, i, j)
    if best is None:
        return 0.0, min(hi, ctx['plan']['duration']), 0, len(units) - 1
    return best[1:]


def hook_text(ctx, i, j, given=None):
    if given:
        return given
    if ctx['plan'].get('hook'):
        return ctx['plan']['hook']
    for s in ctx['plan']['shots']:
        if s.get('creature'):
            q = E.PL.QUOTE.search(s['text'])
            if q and i <= next((k for k, u in enumerate(ctx['tl']) if u['text'] in s['text']), -1) <= j:
                return q.group(0).strip('«»"“”').strip()
    return ctx['plan'].get('title') or 'الدرب المظلم'


def text_layer(txt, font, maxw, size, col, gcol, gamt, wear=None):
    a, sz = K.fit_alpha(R.plain(txt), font, maxw, size)
    return K.make_layer(a, col, gcol, gamt, sz, wear, 0.9)


def build(ep, title=None, style='shadows', t_from=None, t_to=None, hook=None, ctx=None):
    ctx = ctx or E.prepare(ep, title=title)
    if t_from is None:
        t0, t1, i, j = best_window(ctx)
    else:
        t0, t1 = float(t_from), float(t_to)
        us = E.story_units(ctx)
        i = next((k for k, u in enumerate(us) if u['stop'] > t0), 0)
        j = max(k for k, u in enumerate(us) if u['start'] < t1)
    st = E.Story(ctx, style, True, True)
    hk = text_layer(hook_text(ctx, i, j, hook), R.FONT_B, 0.86 * W, 120, (0.95, 0.92, 0.86), K.GLOW_RED, 0.95, 61)
    c1 = text_layer('القصة كاملة على القناة', R.FONT_B, 0.86 * W, 110, (0.95, 0.92, 0.86), K.GLOW_RED, 0.8, 62)
    c2 = text_layer('الدرب المظلم', R.FONT_B, 0.7 * W, 150, (0.86, 0.13, 0.10), K.GLOW_RED, 0.95, 63)
    c3 = text_layer('اشترك حتى ما تفوتك حتى حكاية', R.FONT_M, 0.8 * W, 58, (0.88, 0.71, 0.40), (0.55, 0.36, 0.10), 0.35)
    n_story = int(round((t1 - t0) * E.FPS))
    n_card = int(round(END_CARD * E.FPS))
    last = {}

    def frame(k):
        if k < n_story:
            t = t0 + k / E.FPS
            img = st.frame(t)
            u = k / E.FPS
            if u < 3.2:
                v = R.ease(u / 0.25) * (1 - R.ease((u - 2.7) / 0.5))
                K.comp_layer(img, hk, W / 2, H * 0.2, v, 2 if u < 0.4 else 0, 1.0 + 0.08 * (1 - R.ease(u / 0.4)))
            if k == n_story - 1:
                last['img'] = st.frame(t1, captions=False)
            return img
        if 'img' not in last:
            last['img'] = st.frame(t1, captions=False)
        u = (k - n_story) / E.FPS
        img = cv2.convertScaleAbs(last['img'], alpha=1 - 0.72 * R.ease(u / 0.6))
        K.comp_layer(img, c1, W / 2, H * 0.40, R.ease((u - 0.2) / 0.4))
        K.comp_layer(img, c2, W / 2, H * 0.40 + 190, K.flick(u - 0.7) * R.ease((u - 0.7) / 0.1), 2 if u < 1.0 else 0)
        K.comp_layer(img, c3, W / 2, H * 0.40 + 330, R.ease((u - 1.3) / 0.4))
        return img

    mix = ctx['mix']
    a0, a1 = int(t0 * A.SR), int(t1 * A.SR)
    body = mix[a0:a1].astype(np.float32).copy()
    nf = int(0.12 * A.SR)
    body[:nf] *= np.linspace(0, 1, nf)[:, None]
    tail = mix[a1:a1 + int(END_CARD * A.SR)].astype(np.float32).copy()
    tail = np.concatenate([tail, np.zeros((int(END_CARD * A.SR) - len(tail), 2), np.float32)])
    tail *= np.linspace(1, 0, len(tail))[:, None] ** 2
    card = A.st(A.stinger(END_CARD, seed=5, screech=0.35, boom=1.0)).astype(np.float32)
    card *= 0.5 / (np.abs(card).max() + 1e-9)
    tail[:len(card)] += card[:len(tail)]
    audio = np.concatenate([body, tail])
    import pyloudnorm as pyln
    lufs = pyln.Meter(A.SR).integrated_loudness(audio.astype(np.float64))
    if np.isfinite(lufs):
        audio = audio * 10 ** ((-14.0 - lufs) / 20)
    audio = E.V.limit(audio.astype(np.float64), -1.0).astype(np.float32)
    path = os.path.join(ctx['od'], '%s_short%s.mp4' % (E.slug(ep), '' if style == 'shadows' else '_' + style))
    audio = E.fit(audio, int(round((n_story + n_card) / E.FPS * A.SR)))
    E.encode(path, W, H, n_story + n_card, frame, audio, label='short')
    E.log('short: story %.1f-%.1f s (%.0f s + end card)' % (t0, t1, t1 - t0))
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ep')
    ap.add_argument('--title')
    ap.add_argument('--style', default='shadows', choices=['shadows', 'motion', 'images'])
    ap.add_argument('--from', dest='t_from', type=float)
    ap.add_argument('--to', dest='t_to', type=float)
    ap.add_argument('--hook')
    a = ap.parse_args()
    build(a.ep, a.title, a.style, a.t_from, a.t_to, a.hook)


if __name__ == '__main__':
    main()
