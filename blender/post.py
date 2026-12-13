#!/usr/bin/env python3
"""Finish the Blender render of «عيشة قنديشة»: scale to 1080p, add bloom, the flash and glitch of the scare,
the fades, film grain, the Arabic captions and title, and the soundtrack — all shared with the 2D film.

    python3 -I blender/post.py render_3d_0001-0900.mp4 OUT.mp4
"""
import math
import os
import subprocess
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'styles'))
import common as C  # noqa: E402
from common import A, K, S, H, W  # noqa: E402


def bloom(img):
    q = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
    hot = np.clip(q - 150.0, 0, None)
    b = cv2.GaussianBlur(hot, (0, 0), 5) * 0.8 + cv2.GaussianBlur(hot, (0, 0), 16) * 0.7
    return cv2.add(img, cv2.resize(np.clip(b, 0, 255), (W, H), interpolation=cv2.INTER_LINEAR).astype(np.uint8))


_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
SCRIM = np.clip(1.25 - np.sqrt(((_xx - W / 2) / (W * 0.42)) ** 2 + ((_yy - 0.47 * H) / (H * 0.30)) ** 2), 0, 1).astype(np.float32)
SCRIM = 0.55 + 0.45 * SCRIM


def finish(img, i):
    t = i / C.FPS
    img = bloom(img)
    g = S.sm(t / 0.8) * S.keyed(t, [(25.8, 1.0), (26.6, 0.6)]) * (1 - S.sm((t - 29.3) / 0.7))
    if g < 0.999:
        img = cv2.convertScaleAbs(img, alpha=g)
    if 23.38 <= t < 23.62:
        img = K.do_glitch(img, 1 - (t - 23.38) / 0.24, i)
    if t >= 21.88:
        fl = 0.35 * math.exp(-(t - 21.88) / 0.06) * 255
        if fl > 0.5:
            img = cv2.add(img, (fl, fl, fl, 0))
    img = np.ascontiguousarray(img)
    rr = np.random.RandomState((i // 2) * 31 + 7)
    K._lib.post_pass(W, H, img, S.VIG, S.GRAIN, 1024, 1024, int(rr.randint(1024)), int(rr.randint(1024)), float(max(0.35, g)) * 0.8)
    for t0, t1, L in S.CAPS:
        if t0 <= t <= t1:
            v = S.sm((t - t0) / 0.5) * (1 - S.sm((t - (t1 - 0.5)) / 0.5))
            K.comp_layer(img, L, W / 2, 0.105 * H, v, blur=5 * (1 - S.sm((t - t0) / 0.5)))
    u = t - 27.6
    if u > -0.4:
        k = S.sm((u + 0.4) / 0.6)
        img[:] = (img.astype(np.float32) * (1 - 0.72 * k * SCRIM)[..., None]).astype(np.uint8)
    if u >= 0:
        fade = 1 - S.sm((t - 29.3) / 0.7)
        K.comp_layer(img, S.TITLE, W / 2, 0.44 * H, K.flick(u) * fade, int(round(10 * (1 - S.sm(u / 0.5)) + 1)),
                     1.06 - 0.06 * S.sm(u / 0.5))
        K.comp_layer(img, S.SUB, W / 2, 0.44 * H + 150, S.sm((u - 0.5) / 0.5) * fade)
    return img


def main(src, out):
    cap = cv2.VideoCapture(src)
    tmp_v, tmp_a = out + '.video.mp4', out + '.audio.wav'
    A.save_wav(tmp_a, S.soundtrack())
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(C.FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', tmp_v],
                         stdin=subprocess.PIPE)
    last = None
    for i in range(C.NF):
        ok, fr = cap.read()
        if ok:
            fr = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
            if fr.shape[1] != W:
                fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4)
            last = fr
        img = finish(last.copy(), i)
        p.stdin.write(img.tobytes())
    p.stdin.close()
    p.wait()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp_v, '-i', tmp_a, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac',
                    '-b:a', '256k', '-shortest', '-movflags', '+faststart', out], check=True)
    os.remove(tmp_v)
    os.remove(tmp_a)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
