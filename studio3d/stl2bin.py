#!/usr/bin/env python3
"""يحوّل نموذجًا منحوتًا STL إلى models/NAME.bin الخفيف.   python3 -I studio3d/stl2bin.py cat.stl [...]"""
import os, struct, sys
import numpy as np
for f in sys.argv[1:]:
    b = open(f, 'rb').read(); c = struct.unpack('<I', b[80:84])[0]
    d = np.frombuffer(b[84:], dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]), count=c)['v'].reshape(-1, 3)
    lo, hi = d.min(0), d.max(0); q = np.round((d - lo) / (hi - lo) * 65535).astype('<u2')
    u, i = np.unique(q, axis=0, return_inverse=True); i = i.reshape(-1).astype('<u4')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', os.path.splitext(os.path.basename(f))[0] + '.bin')
    open(out, 'wb').write(struct.pack('<II6f', len(u), len(i), *lo, *hi) + u.astype('<u2').tobytes() + b'\0' * ((-u.size * 2) % 4) + i.tobytes())
    print(out, len(u), 'points')
