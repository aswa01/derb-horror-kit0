#!/usr/bin/env python3
"""Clean a narration recording for the channel.

Removes rumble and the microphone's hiss and hum, warms and clears the voice (EQ), evens it out
(compression), sets it to a steady loudness, and can give the creature's lines a deeper, echoing voice.

    python3 -I studio/voice.py IN.(wav|mp3|m4a|ogg|opus|mp4) OUT.wav
"""
import os
import subprocess
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100


def load(path):
    """Any audio or video file -> mono float32 at 44.1 kHz."""
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).astype(np.float64)


def load_stereo(path):
    """Any audio file -> stereo float32 (n, 2) at 44.1 kHz."""
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).reshape(-1, 2)


def save(path, x):
    x = np.asarray(x)
    if x.ndim == 1:
        x = x[:, None]
    wavfile.write(path, SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))


def biquad(kind, f0, gain_db=0.0, q=0.707):
    """RBJ cookbook biquad as one SOS section."""
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    c = np.cos(w)
    if kind == 'peak':
        b = [1 + al * A, -2 * c, 1 - al * A]
        a = [1 + al / A, -2 * c, 1 - al / A]
    elif kind == 'highshelf':
        s = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) + (A - 1) * c + s), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - s)]
        a = [(A + 1) - (A - 1) * c + s, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - s]
    else:
        raise ValueError(kind)
    b, a = np.array(b) / a[0], np.array(a) / a[0]
    return np.concatenate([b, a])[None, :]


def frame_rms(x, hop):
    n = len(x) // hop
    return np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)


def quiet_profile(x, seconds=1.0):
    """The quietest stretches of the recording (room tone between sentences), for the noise profile."""
    hop = int(0.05 * SR)
    r = frame_rms(x, hop)
    order = np.argsort(r)
    take = order[:max(4, int(seconds / 0.05))]
    if r[take].mean() > 0.05:
        return None
    return np.concatenate([x[i * hop:(i + 1) * hop] for i in sorted(take)])


def compress(x, thr_db=-24.0, ratio=3.0, knee=8.0, att=0.006, rel=0.18):
    hop = 128
    env = 20 * np.log10(frame_rms(x, hop))
    over = env - thr_db
    gr = np.where(over <= -knee / 2, 0.0,
                  np.where(over >= knee / 2, over * (1 - 1 / ratio), (1 - 1 / ratio) * (over + knee / 2) ** 2 / (2 * knee)))
    ka, kr = np.exp(-hop / (att * SR)), np.exp(-hop / (rel * SR))
    sm = np.empty_like(gr)
    g = 0.0
    for i, v in enumerate(gr):
        k = ka if v > g else kr
        g = k * g + (1 - k) * v
        sm[i] = g
    t = (np.arange(len(sm)) + 0.5) * hop
    gain = 10 ** (-np.interp(np.arange(len(x)), t, sm) / 20)
    return x * gain


def limit(x, ceiling_db=-1.0, look=0.004):
    """Look-ahead peak limiter: unity gain below the ceiling, smooth gain dips around the peaks."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    c = 10 ** (ceiling_db / 20)
    ax = np.max(np.abs(x), axis=1) if x.ndim == 2 else np.abs(x)
    if ax.max() <= c:
        return x
    need = np.minimum(1.0, c / (ax + 1e-12))
    L = max(1, int(look * SR))
    g = uniform_filter1d(minimum_filter1d(need, 2 * L + 1), L)
    g = np.minimum(g, need)
    y = x * (g[:, None] if x.ndim == 2 else g)
    return np.clip(y, -c, c)


def loudness(x, target=-16.0):
    import pyloudnorm as pyln
    meter = pyln.Meter(SR)
    lufs = meter.integrated_loudness(x)
    if not np.isfinite(lufs):
        return x
    return x * 10 ** ((target - lufs) / 20)


def clean(x, target_lufs=-16.0):
    import noisereduce as nr
    x = x - np.mean(x)
    x = signal.sosfilt(signal.butter(4, 75, 'high', fs=SR, output='sos'), x)
    prof = quiet_profile(x)
    if prof is not None:
        x = nr.reduce_noise(y=x, sr=SR, y_noise=prof, stationary=True, prop_decrease=0.85, n_fft=2048)
    sos = np.vstack([biquad('peak', 250, -2.5, 1.0), biquad('peak', 3200, 3.0, 0.9), biquad('highshelf', 9000, 1.5)])
    x = signal.sosfilt(sos, x)
    x = compress(x)
    x = loudness(x, target_lufs)
    return limit(x, -1.0)


def creature(x, ranges, fade=0.06):
    """Deeper, echoing voice on [(start_s, end_s), ...] — the djinn or the ghost speaking."""
    import librosa
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import sfx as A
    y = x.copy()
    for a, b in ranges:
        i0, i1 = max(0, int((a - 0.1) * SR)), min(len(x), int((b + 0.25) * SR))
        seg = x[i0:i1]
        low = librosa.effects.pitch_shift(seg.astype(np.float32), sr=SR, n_steps=-4).astype(np.float64)
        wet = A.reverb(0.55 * seg + 0.75 * low, wet=0.6, rt=2.4, damp=5000)[:, 0]
        wet = wet[:len(seg) + int(1.2 * SR)]
        env = np.ones(len(seg))
        nf = int(fade * SR)
        env[:nf] = np.linspace(0, 1, nf)
        env[-nf:] = np.linspace(1, 0, nf)
        y[i0:i1] = seg * (1 - env) + wet[:len(seg)] * env
        tail = wet[len(seg):]
        j1 = min(len(y), i1 + len(tail))
        y[i1:j1] += tail[:j1 - i1] * np.linspace(1, 0, j1 - i1) * 0.8
    return limit(y, -1.0)


if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    save(out, clean(load(src)))
