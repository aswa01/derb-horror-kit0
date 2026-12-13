#!/usr/bin/env python3
"""Bake the story of silhouette/kandicha.py (every frame: the man's pose, the lantern, the woman, the camera,
the red light) into anim.json, so the Blender version moves exactly like the 2D film and its soundtrack.

    python3 -I blender/bake.py OUT_DIR
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'silhouette'))
sys.path.insert(0, ROOT)
import kandicha as S  # noqa: E402


def main(out_dir):
    fr = []
    for i in range(S.NF):
        t = i / S.FPS
        s, ln = S.STATES[i], S.LANT[i]
        bob, lean, af, ab = S.man_pose(s)
        ws = S.woman_state(t)
        cx, cy, z = S.camera(t, i)
        fr.append(dict(
            mx=round(s['x'], 3), fac=s['facing'], bob=round(bob, 3), lean=round(lean, 4), af=round(af, 4), ab=round(ab, 4),
            la=round(0.42 * s['amp'] + 0.45 * s['run'], 4), lift=round(9 * s['amp'] + 16 * s['run'], 3), phi=round(s['phi'], 4),
            trail=round(10 * s['amp'] + 26 * s['run'], 3),
            lh=bool(ln['held']), lx=round(ln['x'], 3), ly=round(ln['y'], 3), lr=round(ln['rot'], 4), lf=round(S.lantern_f(t, i), 4),
            wa=round(ws['alpha'], 4), wl=round(ws['lift'], 4), wst=round(ws['stretch'], 4), we=ws['eyes'], wj=bool(ws['jitter']),
            bk=round(0.55 + 0.28 * math.sin(t * 2 * math.pi / 1.7), 4),
            cx=round(cx, 2), cy=round(cy, 2), cz=round(z, 4),
            red=round(S.keyed(t, [(21.85, 0.0), (22.3, 1.0)]), 4), rv=round(S.reveal(t), 4)))
    tree = [[round(v, 2) for v in seg] for seg in S.TREE]
    data = dict(fps=S.FPS, frames=fr, tree=tree, palms=S.PALMS, houses=S.HOUSES, minaret=S.MINARET, moon=S.MOON,
                woman_x=S.WOMAN_X, far=[[round(x, 1), round(y, 1)] for x, y in zip(S.FAR_X[::3], S.FAR_Y[::3])],
                mid=[[round(x, 1), round(y, 1)] for x, y in zip(S.MID_X[::3], S.MID_Y[::3])],
                lant_hit=S.LANT_HIT)
    with open(os.path.join(out_dir, 'anim.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'))


if __name__ == '__main__':
    main(sys.argv[1])
