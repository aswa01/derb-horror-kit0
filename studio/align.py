#!/usr/bin/env python3
"""Time the story text against the narration, without speech recognition.

The text is cut into caption units (sentences, long ones split at commas). The recording is scanned for
pauses. Each unit's share of the text predicts how much speech it takes, and a dynamic programme picks the
pauses that best fit those predictions (long pauses preferred at sentence ends). Works for Darija and fusha.

    python3 -I studio/align.py VOICE.wav story.txt OUT_DIR      -> timeline.json, subtitles.srt
"""
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voice as V  # noqa: E402

SR = V.SR
END = '.!?؟…'
LETTERS = re.compile(r'[ء-ي٠-٩ڤگٱ-ۓa-zA-Z0-9]')


def units_from_text(text, max_chars=78):
    """Caption units with their weight (letter count), sentence-end flag and whether they hold a «quote»."""
    text = text.replace('\r', '')
    raw = []
    for para in [p.strip() for p in text.split('\n') if p.strip()]:
        buf, depth = '', 0
        for k, ch in enumerate(para):
            buf += ch
            depth += (ch in '«“') - (ch in '»”')
            nxt = para[k + 1] if k + 1 < len(para) else ' '
            prv = para[k - 1] if k else ' '
            ellipsis = ch == '…' or (ch == '.' and (nxt == '.' or prv == '.'))
            if ch in END and depth <= 0 and not ellipsis and nxt in ' »”"\t':
                raw.append((buf.strip(), True))
                buf = ''
        if buf.strip():
            raw.append((buf.strip(), True))
    raw = [(t, e) for t, e in raw if LETTERS.search(t)]
    units = []
    for t, end in raw:
        pieces = [t]
        while any(len(p) > max_chars for p in pieces):
            out = []
            for p in pieces:
                if len(p) <= max_chars:
                    out.append(p)
                    continue
                mid = len(p) // 2
                cut = [m.end() for m in re.finditer('[،,؛;:]', p)]
                cut = [c for c in cut if 12 < c < len(p) - 12]
                if not cut:
                    cut = [m.start() for m in re.finditer(' ', p) if 12 < m.start() < len(p) - 12]
                if not cut:
                    out.append(p)
                    continue
                c = min(cut, key=lambda v: abs(v - mid))
                out += [p[:c].strip(), p[c:].strip()]
            if out == pieces:
                break
            pieces = out
        for k, p in enumerate(pieces):
            units.append(dict(text=p, end=end if k == len(pieces) - 1 else False,
                              w=max(1, len(LETTERS.findall(p))), quote='«' in p or '»' in p or '"' in p))
    return units


def speech_mask(x, hop_s=0.01):
    hop = int(hop_s * SR)
    db = 20 * np.log10(V.frame_rms(x, hop))
    floor, top = np.percentile(db, 8), np.percentile(db, 97)
    thr = max(floor + 6.0, floor + 0.28 * (top - floor))
    m = db > thr
    m = _fill(m, ~m, int(0.14 / hop_s))
    m = ~_fill(~m, m, int(0.07 / hop_s))
    return m, hop_s


def _fill(mask, gaps, n):
    """Close runs of `gaps` shorter than n frames that sit between True runs of mask."""
    m = mask.copy()
    i, L = 0, len(m)
    while i < L:
        if not m[i]:
            j = i
            while j < L and not m[j]:
                j += 1
            if 0 < i and j < L and (j - i) < n:
                m[i:j] = True
            i = j
        else:
            i += 1
    return m


def runs(mask):
    """(start, end) index pairs of the True runs."""
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def onsets(x, min_gap=0.12):
    """Times (s) where speech starts again after a pause of at least min_gap."""
    m, hop = speech_mask(x)
    out, prev = [], -1e9
    for a, b in runs(m):
        if (a - prev) * hop >= min_gap:
            out.append(a * hop)
        prev = b
    return out


def snap(t, ons, before=0.6, after=0.4):
    """Move an estimated time to the nearest speech onset close to it (or keep it)."""
    c = [o for o in ons if t - before <= o <= t + after]
    return min(c, key=lambda o: abs(o - t)) if c else t


def align(x, units):
    m, hop = speech_mask(x)
    sp = runs(m)
    if not sp:
        raise SystemExit('no speech found in the recording')
    t0, t1 = sp[0][0] * hop, sp[-1][1] * hop
    cum = np.concatenate([[0], np.cumsum(m)]) * hop
    T = cum[sp[-1][1]] - cum[sp[0][0]]
    cands = []
    for (a, b), (c, d) in zip(sp, sp[1:]):
        cands.append(dict(s=cum[c] - cum[sp[0][0]], start=b * hop, end=c * hop, L=(c - b) * hop))
    step = int(0.5 / hop)
    for a, b in sp:
        for k in range(a + step, b - step, step):
            cands.append(dict(s=cum[k] - cum[sp[0][0]], start=k * hop, end=k * hop, L=0.0))
    cands.sort(key=lambda c: c['start'])
    w = np.array([u['w'] for u in units], float)
    E = T * np.cumsum(w)[:-1] / w.sum()
    N, M = len(units) - 1, len(cands)
    if N == 0:
        return [dict(units[0], start=t0, stop=t1)]
    s = np.array([c['s'] for c in cands])
    L = np.array([c['L'] for c in cands])
    INF = 1e18
    D = np.full((N, M), INF)
    back = np.zeros((N, M), int)
    for i in range(N):
        sig = 0.9 + 0.035 * E[i]
        bonus = (2.2 if units[i]['end'] else 1.2) * np.log1p(L / 0.2)
        cost = ((s - E[i]) / sig) ** 2 - bonus + np.where(L > 0, 0.0, 3.0)
        if i == 0:
            D[0] = cost
        else:
            prev = D[i - 1]
            best = np.minimum.accumulate(prev)
            arg = np.zeros(M, int)
            cur, ci = INF, 0
            for j in range(M):
                if prev[j] < cur:
                    cur, ci = prev[j], j
                arg[j] = ci
            D[i, 1:] = cost[1:] + best[:-1]
            back[i, 1:] = arg[:-1]
    j = int(np.argmin(D[N - 1]))
    pick = [j]
    for i in range(N - 1, 0, -1):
        j = back[i, j]
        pick.append(j)
    pick = pick[::-1]
    out = []
    start = t0
    for i, u in enumerate(units):
        if i < N:
            c = cands[pick[i]]
            out.append(dict(u, start=round(start, 3), stop=round(c['start'], 3)))
            start = c['end']
        else:
            out.append(dict(u, start=round(start, 3), stop=round(t1, 3)))
    return out


def srt_time(t):
    ms = int(round(t * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def two_lines(t, n=44):
    if len(t) <= n:
        return t
    sp = [m.start() for m in re.finditer(' ', t)]
    if not sp:
        return t
    c = min(sp, key=lambda v: abs(v - len(t) / 2))
    return t[:c] + '\n' + t[c + 1:]


def write_srt(path, timeline, offset=0.0):
    with open(path, 'w', encoding='utf-8') as f:
        for k, u in enumerate(timeline, 1):
            f.write('%d\n%s --> %s\n%s\n\n' % (k, srt_time(u['start'] + offset), srt_time(u['stop'] + offset + 0.25),
                                               two_lines(u['text'])))


def main(voice_path, story_path, out_dir):
    x = V.load(voice_path)
    units = units_from_text(open(story_path, encoding='utf-8').read())
    tl = align(x, units)
    os.makedirs(out_dir, exist_ok=True)
    json.dump(dict(duration=len(x) / SR, units=tl), open(os.path.join(out_dir, 'timeline.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    write_srt(os.path.join(out_dir, 'subtitles.srt'), tl)
    return tl


if __name__ == '__main__':
    main(*sys.argv[1:4])
