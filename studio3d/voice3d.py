#!/usr/bin/env python3
"""يجهّز تسجيل الراوي: يحذف الجمل المعادة (الغلط)، ويكتم صوت النفَس، ويقصّر الصمت الطويل، ثم ينظّف الصوت.
  python3 -I studio3d/voice3d.py IN.(m4a|mp3|wav) OUT.wav [--keep 3,7] [--no-retakes] [--max-pause 1.4]
يكتب بجانب الناتج OUT.cuts.json: كل ما حُذف ووقته في التسجيل الأصلي.
طريقة الإعادة: حين يخطئ الراوي يصفّق مرة واحدة، ثم يعيد الجملة من أولها. الأداة تحذف من أول الجملة الخاطئة إلى ما بعد التصفيقة.
بلا تصفيق: تُحذف الإعادات الواضحة فقط، وتُعرض المشكوك فيها تحت suspects دون حذف (لحذفها: --also 1,3).
--keep: أرقام من قائمة الحذف يجب إبقاؤها (إعادة مقصودة في القصة)."""
import argparse, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'studio'))
import voice as V  # noqa: E402
import align as AL  # noqa: E402
import librosa  # noqa: E402
SR = V.SR


def feats(x):
    y = librosa.resample(x.astype(np.float32), orig_sr=SR, target_sr=16000)
    m = librosa.feature.mfcc(y=y, sr=16000, n_mfcc=20, hop_length=160, n_fft=512)[1:]
    m = np.vstack([m, librosa.feature.delta(m)])
    return (m - m.mean(1, keepdims=True)) / (m.std(1, keepdims=True) + 1e-6)


def match(q, f):
    """كلفة وجود المقطع q داخل f، وبداية التطابق (إطارات 10ms)."""
    if f.shape[1] < q.shape[1] * .6: return 9., 0
    D, wp = librosa.sequence.dtw(X=q, Y=f, metric='cosine', subseq=True, step_sizes_sigma=np.array([[1, 1], [1, 2], [2, 1]]))
    j = int(np.argmin(D[-1])); return float(D[-1, j] / q.shape[1]), int(wp[-1, 1]) if len(wp) else 0


def phrases(x, gap=.28):
    m, hop = AL.speech_mask(x); out = []
    for a, b in AL.runs(m):
        a, b = a * hop, b * hop
        if out and a - out[-1][1] < gap: out[-1][1] = b
        else: out.append([a, b])
    return [p for p in out if p[1] - p[0] > .25]


def claps(x):
    """أوقات التصفيق: ضربة حادة واسعة الطيف بين صمتين."""
    from scipy import signal
    y = signal.sosfilt(signal.butter(4, 1500, 'high', fs=SR, output='sos'), x); h = int(.005 * SR)
    d = 20 * np.log10(V.frame_rms(y, h) + 1e-9); top = np.percentile(d, 97); out = []
    for i in range(24, len(d) - 60):
        if d[i] < top + 3 or d[i] < d[i - 3:i + 4].max(): continue
        if d[i - 24:i - 3].mean() < d[i] - 24 and d[i + 24:i + 50].mean() < d[i] - 24:
            s = np.abs(np.fft.rfft(y[i * h:i * h + 1024] * np.hanning(1024)))[60:480] + 1e-9
            if np.exp(np.log(s).mean()) / s.mean() > .35 and (not out or i * .005 - out[-1] > .5): out.append(i * .005)
    return out


def clap_cuts(x, ph, cl):
    F = feats(x); seg = lambda a, b: F[:, int(a * 100):max(int(a * 100) + 1, int(b * 100))]; cuts = []
    x = x.copy()
    for c in cl: x[max(0, int((c - .1) * SR)):int((c + .22) * SR)] *= 1e-4
    ph = phrases(x)
    for c in cl:
        after = [p for p in ph if p[0] > c + .05]; before = [p for p in ph if p[0] < c - .1 and c - p[0] < 20][-4:]
        if not after or not before: cuts.append(dict(start=round(c - .08, 2), end=round(c + .25, 2), score=0, limit=0, clap=True)); continue
        a, b = after[0]; q = seg(a, a + min(1.6, b - a)); r = [(*match(q, seg(p[0], min(p[1], c - .05))), p) for p in before]
        s, off, p = min(r, key=lambda v: v[0]); st = p[0] + off / 100 if s < .34 else before[-1][0]
        cuts.append(dict(start=round(float(st), 2), end=round(float(a), 2), score=round(s, 3), limit=.34, clap=True))
    return cuts


def retakes(x, ph):
    F = feats(x); seg = lambda a, b: F[:, int(a * 100):max(int(a * 100) + 1, int(b * 100))]
    n = len(ph); rng = np.random.default_rng(0); cuts = []; i = 0
    for j in range(1, n):
        a, b = ph[j]; L = min(1.5, b - a)
        if L < .55: continue
        q = seg(a, a + L)
        far = [k for k in range(n) if abs(k - j) > 5]
        base = [match(q, seg(*ph[k]))[0] for k in rng.permutation(far)[:14]]
        base = [v for v in base if v < 9]
        lo = (np.median(base) - 3.2 * 1.4826 * np.median(np.abs(np.array(base) - np.median(base)))) if len(base) > 5 else .33
        thr = min(.36, max(.2, lo), .72 * np.median(base) if base else .36)
        for k in range(j - 1, max(-1, j - 4), -1):
            if a - ph[k][1] > 15: break
            c, s = match(q, seg(*ph[k]))
            if c < thr:
                cuts.append(dict(start=round(float(ph[k][0] + s / 100), 2), end=round(float(a), 2), score=round(c, 3), limit=round(float(thr), 3))); break
    out = []
    for c in cuts:                       # ادمج الإعادات المتتالية
        if out and c['start'] < out[-1]['end'] + .05: out[-1]['end'] = max(c['end'], out[-1]['end']); out[-1]['start'] = min(c['start'], out[-1]['start'])
        else: out.append(c)
    return out


def debreath(x):
    """يخفض ما بين الكلام: النفَس والبلع والطقطقة، دون لمس أول الحروف وآخرها."""
    y = librosa.resample(x.astype(np.float32), orig_sr=SR, target_sr=16000); hop = 160
    fr = librosa.util.frame(np.pad(y, (0, 640)), frame_length=640, hop_length=hop); w = fr - fr.mean(0)
    f = np.abs(np.fft.rfft(w, 1280, axis=0)) ** 2; ac = np.fft.irfft(f, axis=0); per = ac[53:230].max(0) / (ac[0] + 1e-9)
    db = 10 * np.log10((w ** 2).mean(0) + 1e-12); top = np.percentile(db, 95)
    voiced = (per > .45) & (db > top - 32); core = AL._fill(voiced, ~voiced, 9)
    keep = np.zeros(len(core), bool)
    for a, b in AL.runs(core):
        if b - a >= 4: keep[max(0, a - 14):b + 16] = True      # 0.14 ث للحروف المهموسة قبل الصوت وبعده
    keep = AL._fill(keep, ~keep, 6)
    g = np.where(keep, 1., .06); k = np.hanning(9); g = np.convolve(np.pad(g, 4, 'edge'), k / k.sum(), 'valid')
    return x * np.interp(np.arange(len(x)) / SR, np.arange(len(g)) * hop / 16000, g), keep


def splice(x, cuts, fade=.02):
    out = []; p = 0; f = int(fade * SR)
    for a, b in cuts:
        s = x[p:int(a * SR)].copy()
        if len(s) > f: s[-f:] *= np.linspace(1, 0, f)
        out.append(s); p = int(max(0, b - .04) * SR)
    out.append(x[p:]); return np.concatenate(out)


def shorten(x, mx):
    m, hop = AL.speech_mask(x); r = AL.runs(m); c = []
    for (a, b), (d, e) in zip(r, r[1:]):
        g = (d - b) * hop
        if g > mx: c.append((b * hop + mx / 2, d * hop - mx / 2 + .04))
    return splice(x, c)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--keep', default=''); ap.add_argument('--also', default='')
    ap.add_argument('--no-retakes', action='store_true'); ap.add_argument('--max-pause', type=float, default=1.4); o = ap.parse_args()
    x = V.load(o.src); n0 = len(x) / SR; ph = phrases(x); cl = claps(x); cuts = clap_cuts(x, ph, cl); sus = []
    if not o.no_retakes:
        for c in retakes(x, ph):
            if any(c['start'] < d['end'] and c['end'] > d['start'] for d in cuts): continue
            (cuts if c['score'] < .2 else sus).append(c)
    cuts += [sus[int(v) - 1] for v in o.also.split(',') if v]; cuts.sort(key=lambda c: c['start'])
    kp = {int(v) for v in o.keep.split(',') if v}; use = [c for i, c in enumerate(cuts, 1) if i not in kp]; mg = []
    for c in use:
        if mg and c['start'] < mg[-1][1]: mg[-1][1] = max(mg[-1][1], c['end'])
        else: mg.append([c['start'], c['end']])
    json.dump(dict(original=round(n0, 2), claps=len(cl), cuts=[dict(n=i, **c, kept=i in kp) for i, c in enumerate(cuts, 1)], suspects=[dict(n=i, **c) for i, c in enumerate(sus, 1)]), open(os.path.splitext(o.out)[0] + '.cuts.json', 'w'), indent=1)
    x = splice(x, mg); x = shorten(x, o.max_pause); y = V.clean(x); y, _ = debreath(y); V.save(o.out, y)
    print(f'{n0:.1f}s -> {len(y) / SR:.1f}s, claps {len(cl)}, removed {len(use)}, suspects {len(sus)}')
    for t, L in (('cut', cuts), ('suspect', sus)):
        for i, c in enumerate(L, 1): print(f"  {t} {i}: {c['start']:.2f} -> {c['end']:.2f}  score {c['score']}{' (clap)' if c.get('clap') else ''}")
