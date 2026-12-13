#!/usr/bin/env python3
"""Sound design for a narrated horror episode.

* Effects placed from the story's own words (Darija and fusha): a knock when someone knocks, a creak at the
  door, steps, running, wind, thunder, whispers, a scream, a hit on «فجأة», a heartbeat with fear, the lights
  dying, water drops at the well, a laugh.
* A mood for every caption unit (calm, tense, scare) and a dark music bed that follows it.
* The bed ducks under the voice; the final mix is set to YouTube loudness (-14 LUFS, peaks under -1 dB).

    python3 -I studio/sound.py VOICE_CLEAN.wav timeline.json OUT.wav
"""
import json
import math
import os
import re
import sys

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import sfx as A  # noqa: E402
import voice as V  # noqa: E402

SR = A.SR
CUES = [
    ('knock', ['دق', 'كيدق', 'كتدق', 'دقات', 'دقة', 'طرق', 'يطرق', 'تطرق', 'الطرق']),
    ('creak', ['الباب', 'باب', 'البيبان', 'تحل', 'انفتح', 'تفتح', 'تسد', 'انغلق']),
    ('run', ['جرى', 'كيجري', 'يجري', 'هرب', 'كيهرب', 'ركض', 'جريت', 'هربت', 'جرات', 'هربات']),
    ('steps', ['خطوات', 'خطوة', 'كيتمشى', 'تمشى', 'مشى', 'كيمشي', 'يمشي', 'كتمشي', 'دخل', 'دخلات', 'تقرب', 'تقربات']),
    ('wind', ['الريح', 'ريح', 'رياح', 'العجاج', 'كتصفر', 'صفير', 'العاصفة']),
    ('thunder', ['الرعد', 'رعد', 'البرق', 'برق', 'الشتا', 'المطر']),
    ('whisper', ['همس', 'كيهمس', 'كتهمس', 'وشوش', 'تعيط', 'كتعيط', 'كيعيط', 'تناديه', 'ينادي', 'نادى', 'نادات', 'صوت']),
    ('scream', ['صرخ', 'صرخة', 'صرخات', 'غوت', 'غوات', 'كيغوت', 'كتغوت', 'صياح']),
    ('hit', ['فجأة', 'بغتة', 'فجاة', 'فجأةً']),
    ('heart', ['قلبو', 'قلبي', 'قلبها', 'قلبه', 'خاف', 'خفت', 'خافت', 'الخوف', 'الرعب', 'ترعد', 'كيترعد', 'تخلع', 'تخلعت']),
    ('lights', ['طفا', 'كيطفا', 'انطفأ', 'تطفا', 'الظلام', 'ظلام', 'الظلمة', 'ظلمة']),
    ('drip', ['البير', 'بير', 'الما', 'الماء', 'قطرة', 'كيقطر']),
    ('laugh', ['ضحك', 'ضحكة', 'كتضحك', 'كيضحك', 'ضحكات']),
]
SCARE = ['فجأة', 'فجاة', 'صرخ', 'صرخة', 'غوات', 'عينيها', 'عينيه', 'حمرين', 'حمراء', 'الدم', 'دم', 'جنية', 'الجن', 'جن', 'غولة',
         'الغولة', 'عفريت', 'شيطان', 'قنديشة', 'ظهر', 'ظهرات', 'حافر', 'حوافر', 'ميت', 'ميتة', 'جثة', 'وجه', 'الجمر']
TENSE = ['خاف', 'قلبو', 'قلبي', 'ظلام', 'الظلام', 'صوت', 'دق', 'كيدق', 'همس', 'تقرب', 'الليل', 'ليلة', 'بوحدو', 'بوحدها', 'وحدو',
         'قديمة', 'مهجورة', 'المقبرة', 'القبور', 'البير', 'سمع', 'كتعيط', 'كيعيط', 'الريح', 'مظلم', 'خاوية']
PRIORITY = ['hit', 'scream', 'knock', 'creak', 'lights', 'laugh', 'thunder', 'run', 'whisper', 'heart', 'steps', 'drip', 'wind']
WORD = re.compile(r'[ء-يٱ-ۓ]+')


NOSTRIP = {'كبير', 'كبيرة', 'كبار', 'فين', 'باش', 'فاش', 'كيفاش', 'لاش', 'بلاد', 'بلاصة', 'كلشي', 'كاين', 'كاينة', 'بزاف', 'فوق', 'لور'}


def stems(w):
    out = {w}
    for p in ('و', 'ف', 'ب', 'ل', 'ك'):
        if w.startswith(p) and len(w) > 3 and w not in NOSTRIP:
            out.add(w[1:])
    for p in ('لل', 'ول', 'فل', 'بل'):
        if w.startswith(p) and len(w) > 4:
            out.add(w[2:])
    for v in list(out):
        if v.startswith('ال') and len(v) > 4:
            out.add(v[2:])
    return out


def match(word, kws):
    for s in stems(word):
        for k in kws:
            if s == k or (s.startswith(k) and len(s) - len(k) <= 2 and len(k) >= 3):
                return True
    return False


def analyse(units):
    """Effects [(time, name)] and a mood per unit, from the words of each caption unit."""
    cues, moods, last = [], [], {}
    for i, u in enumerate(units):
        words = [(m.group(0), m.start()) for m in WORD.finditer(u['text'])]
        n = max(1, len(u['text']))
        sc = sum(match(w, SCARE) for w, _ in words)
        te = sum(match(w, TENSE) for w, _ in words)
        moods.append('scare' if sc >= 1 and sc + te >= 2 else ('tense' if sc + te >= 1 else 'calm'))
        found = []
        for name, kws in CUES:
            for w, pos in words:
                if match(w, kws):
                    found.append((PRIORITY.index(name), name, u['start'] + (u['stop'] - u['start']) * pos / n))
                    break
        found.sort()
        used = 0
        for _, name, t in found:
            if used >= 2 or t - last.get(name, -99) < 6.0:
                continue
            cues.append((round(t, 2), name))
            last[name] = t
            used += 1
    for i in range(1, len(moods)):
        if moods[i - 1] == 'scare' and moods[i] == 'calm':
            moods[i] = 'tense'
    return cues, moods


# ------------------------------------------------------------------ effects
def step(seed, heavy=False):
    d = 0.16
    x = A.lp(A.white(d, seed), 900 if heavy else 650) * A.expdec(d, 0.035, 0.004)
    x = x + A.thump(85, 45, d, 0.04, seed + 1) * (0.5 if heavy else 0.3)
    return x / (np.max(np.abs(x)) + 1e-9)


def steps(n, gap, seed, heavy=False):
    out = np.zeros(A.N(n * gap + 0.4))
    for k in range(n):
        s = step(seed + k, heavy) * (0.75 + 0.25 * ((k + 1) % 2))
        i = A.N(k * gap)
        out[i:i + len(s)] += s
    return A.reverb(out, wet=0.18, rt=0.9)


def knock(seed):
    out = np.zeros(A.N(1.4))
    for k, tt in enumerate((0.0, 0.26, 0.52)):
        th = A.thump(190, 95, 0.18, 0.035, seed + k) + A.bp(A.white(0.18, seed + 10 + k), 300, 2500) * A.expdec(0.18, 0.01) * 0.6
        i = A.N(tt)
        out[i:i + len(th)] += th
    return A.reverb(out / (np.abs(out).max() + 1e-9), wet=0.35, rt=1.4)


def drip(seed):
    out = np.zeros(A.N(2.2))
    r = A.R(seed)
    for k, tt in enumerate((0.0, 0.7, 1.5)):
        d = 0.12
        t = A.tt(d)
        f = r.uniform(900, 1400) * (1 + 1.4 * np.exp(-t / 0.012))
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * A.expdec(d, 0.03, 0.001)
        i = A.N(tt)
        out[i:i + len(x)] += x * r.uniform(0.6, 1.0)
    return A.reverb(out, wet=0.55, rt=2.2, damp=6000)


def laugh(seed):
    out = np.zeros(A.N(2.4))
    for k in range(5):
        d = 0.16
        t = A.tt(d)
        f0 = 230 - 12 * k
        src = (np.mod(np.cumsum(np.full(len(t), f0)) / SR, 1.0) < 0.08).astype(float) + 0.4 * A.white(d, seed + k)
        y = sum(A.reson(src, f, 8) * g for f, g in zip((700, 1200, 2600), (1.0, 0.6, 0.3)))
        y = y * np.sin(np.pi * t / d) ** 2
        i = A.N(0.05 + k * 0.24)
        out[i:i + len(y)] += y / (np.abs(y).max() + 1e-9) * (1 - 0.12 * k)
    return A.reverb(out, wet=0.6, rt=2.6, damp=5000)


def effect(name, seed):
    if name == 'knock':
        return knock(seed), 0.0
    if name == 'creak':
        return A.creak(1.6, seed), 0.0
    if name == 'steps':
        return steps(4, 0.55, seed), 0.0
    if name == 'run':
        return steps(9, 0.27, seed, True), 0.0
    if name == 'wind':
        w = A.wind(4.5, seed, 0.6)
        return w * np.sin(np.pi * np.linspace(0, 1, len(w)))[:, None], -0.5
    if name == 'thunder':
        return A.thunder(5.0, seed), -0.2
    if name == 'whisper':
        return A.whisper(2.6, seed), 0.0
    if name == 'scream':
        return A.stinger(2.8, seed, screech=1.0, boom=0.6), 0.0
    if name == 'hit':
        sw = A.reverse_swell(1.0, seed)
        hit = A.stinger(2.4, seed + 1, screech=0.35, boom=1.0)
        out = np.zeros((len(sw) + len(hit), 2))
        out[:len(sw)] += A.st(sw)
        out[len(sw) - A.N(0.05):len(sw) - A.N(0.05) + len(hit)] += A.st(hit)
        return out, -1.0
    if name == 'heart':
        return A.heartbeat(4.0, 82, 118, seed), 0.0
    if name == 'lights':
        x = np.zeros((A.N(1.6), 2))
        A.place(x, A.buzz(0.5, seed), 0.0, 0.5)
        A.place(x, A.lantern_off(1.0, seed + 1), 0.45, 0.8)
        return x, 0.0
    if name == 'drip':
        return drip(seed), 0.0
    if name == 'laugh':
        return laugh(seed), 0.0
    raise KeyError(name)


GAIN = dict(knock=0.55, creak=0.4, steps=0.32, run=0.4, wind=0.35, thunder=0.5, whisper=0.32, scream=0.55, hit=0.75,
            heart=0.5, lights=0.45, drip=0.3, laugh=0.35)


# ------------------------------------------------------------------ music bed
def mood_curves(units, moods, total, offset, rate=20):
    n = int(total * rate) + 1
    lvl = np.zeros(n)
    tense = np.zeros(n)
    for u, m in zip(units, moods):
        a, b = int((u['start'] + offset) * rate), int((u['stop'] + offset + 1.0) * rate)
        lvl[a:b] = np.maximum(lvl[a:b], {'calm': 0.0, 'tense': 0.55, 'scare': 1.0}[m])
        tense[a:b] = np.maximum(tense[a:b], 1.0 if m != 'calm' else 0.0)
    k = np.exp(-1 / (2.5 * rate))
    lvl = signal.lfilter([1 - k], [1, -k], lvl)
    tense = signal.lfilter([1 - k], [1, -k], tense)
    return lvl, tense


def tile_into(buf, loop, env, rate, gain):
    """Add a looping stereo layer into buf, shaped by an envelope sampled at `rate` Hz."""
    n = len(loop)
    chunk = SR * 10
    for c in range(0, len(buf), chunk):
        idx = np.arange(c, min(len(buf), c + chunk))
        e = np.interp(idx / SR, np.arange(len(env)) / rate, env) * gain
        if e.max() <= 1e-4:
            continue
        buf[idx] += loop[idx % n] * e[:, None]


def bed(total, units, moods, offset, start, stop, rate=20):
    buf = np.zeros((A.N(total), 2), np.float32)
    lvl, tense = mood_curves(units, moods, total, offset, rate)
    t = np.arange(len(lvl)) / rate
    on = np.clip((t - start) / 3.0, 0, 1) * np.clip((stop - t) / 3.0, 0, 1)
    drone = A.make_loop(lambda d: A.drone(d, 5, 46.25), 24.0, 3.0).astype(np.float32)
    wind = A.make_loop(lambda d: A.wind(d, 6, 0.4), 20.0, 3.0).astype(np.float32)
    pulse = A.make_loop(lambda d: A.tension_loop(d, 100, 7), 16.0, 2.0).astype(np.float32)
    box = A.make_loop(lambda d: A.music_box(d, 8), 12.0, 2.0).astype(np.float32)
    tile_into(buf, drone, on * (0.20 + 0.18 * lvl), rate, 1.0)
    tile_into(buf, wind, on * (0.10 + 0.06 * lvl), rate, 1.0)
    tile_into(buf, pulse, on * np.clip(tense - 0.15, 0, 1) * (0.10 + 0.08 * lvl), rate, 1.0)
    first = np.clip((t - start) / 2.0, 0, 1) * np.clip((start + 22 - t) / 4.0, 0, 1)
    tile_into(buf, box, first * 0.06, rate, 1.0)
    return buf


def duck(voice_st, total, rate=100, depth=0.72):
    """Gain curve (per sample) that dips the bed while the voice speaks."""
    hop = SR // rate
    mono = voice_st[:, 0] if voice_st.ndim == 2 else voice_st
    r = V.frame_rms(np.pad(mono, (0, max(0, A.N(total) - len(mono))))[:A.N(total)], hop)
    act = (20 * np.log10(r) > -42).astype(float)
    ka, kr = np.exp(-1 / (0.06 * rate)), np.exp(-1 / (0.6 * rate))
    g, out = 0.0, np.empty_like(act)
    for i, v in enumerate(act):
        k = ka if v > g else kr
        g = k * g + (1 - k) * v
        out[i] = g
    curve = 1 - depth * out
    return np.interp(np.arange(A.N(total)) / SR, (np.arange(len(curve)) + 0.5) / rate, curve).astype(np.float32)


def mix(voice, units, total, offset, seed=1, creature=None):
    """Full soundtrack (stereo): voice placed at `offset` seconds, effects, bed with ducking, mastered."""
    import pyloudnorm as pyln
    cues, moods = analyse(units)
    v = np.zeros((A.N(total), 2), np.float32)
    vv = voice.astype(np.float32)
    i0 = A.N(offset)
    n = max(0, min(len(vv), A.N(total) - i0))
    v[i0:i0 + n] = vv[:n, None]
    start, stop = offset - 1.0, offset + len(vv) / SR + 2.0
    b = bed(total, units, moods, offset, start, stop)
    b *= duck(v, total)[:, None]
    fx = np.zeros((A.N(total) + A.N(8), 2), np.float32)
    for k, (t, name) in enumerate(cues):
        x, lead = effect(name, seed * 1000 + k)
        A.place(fx, A.st(x), max(0.0, t + offset + lead), GAIN[name], ((k % 3) - 1) * 0.25)
    out = v + b + fx[:A.N(total)]
    meter = pyln.Meter(SR)
    lufs = meter.integrated_loudness(out.astype(np.float64))
    if np.isfinite(lufs):
        out = out * 10 ** ((-14.0 - lufs) / 20)
    out = V.limit(out.astype(np.float64), -1.0)
    return out, cues, moods


def main(voice_path, timeline_path, out_path, offset=1.0):
    voice = V.load(voice_path)
    tl = json.load(open(timeline_path, encoding='utf-8'))
    total = offset + len(voice) / SR + 3.0
    out, cues, moods = mix(voice, tl['units'], total, offset)
    V.save(out_path, out)
    return cues, moods


if __name__ == '__main__':
    cues, moods = main(*sys.argv[1:4])
    print('effects:', cues)
    print('moods:', moods)
