"""Shared plumbing for the style versions of «عيشة قنديشة»: the story itself (world, camera, characters,
timing) lives in silhouette/kandicha.py; each style module only decides how a frame looks and sounds."""
import ctypes
import os
import subprocess
import sys

import cairocffi as cairo
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (ROOT, os.path.join(ROOT, 'silhouette')):
    if p not in sys.path:
        sys.path.insert(0, p)
import kandicha as S  # noqa: E402
import scene as K     # noqa: E402
import sfx as A       # noqa: E402

W, H, FPS, NF, DUR = S.W, S.H, S.FPS, S.NF, S.DUR
FONTS = os.path.join(ROOT, 'fonts')
F_CAIRO_B, F_CAIRO_M = K.FB, K.FM
F_AMIRI = os.path.join(FONTS, 'Amiri-700.ttf')
F_RUQAA = os.path.join(FONTS, 'ArefRuqaa-700.ttf')
F_LALEZAR = os.path.join(FONTS, 'Lalezar-400.ttf')
F_RAKKAS = os.path.join(FONTS, 'Rakkas-400.ttf')

CAPTIONS = ['في ليلة مقمرة، كان سعيد عائدًا وحده إلى الدوار', 'فسمع امرأة تناديه باسمه من جهة الوادي',
            'كانت جميلة، فاقترب منها، ولم ينظر إلى قدميها', 'يقولون إنها ما زالت تنادي كل من يمشي وحده']
CAP_TIMES = [(t0, t1) for t0, t1, _ in S.CAPS]
TITLE, BRAND = 'عيشة قنديشة', 'الدرب المظلم'

_lib = ctypes.CDLL(os.path.join(HERE, 'libstyles.so'))
_U8 = np.ctypeslib.ndpointer(dtype=np.uint8, flags='C_CONTIGUOUS')
_i, _f = ctypes.c_int, ctypes.c_float
_lib.paper_layer.argtypes = [_i, _i, _U8, _U8, ctypes.c_void_p, _f, _U8, _i, _i, _f, _f, _f, _f, _f, _i, _i]
_lib.paper_layer.restype = None


def paper_layer(canvas, layer, shadow, sk, tex, ta, tbx, tby, tk, ek, ex, ey):
    sp = shadow.ctypes.data if shadow is not None else None
    _lib.paper_layer(canvas.shape[1], canvas.shape[0], canvas, layer, sp, sk, tex, tex.shape[1], tex.shape[0],
                     ta, tbx, tby, tk, ek, ex, ey)


def lib():
    return _lib


def new_surface(w=W, h=H):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    return s, cairo.Context(s)


def clear(ctx):
    ctx.save()
    ctx.identity_matrix()
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.paint()
    ctx.restore()
    ctx.set_operator(cairo.OPERATOR_OVER)


def bgra(surf):
    """The surface's pixels as an (h, w, 4) uint8 view: B, G, R, A, premultiplied."""
    surf.flush()
    return np.frombuffer(surf.get_data(), np.uint8).reshape(surf.get_height(), surf.get_width(), 4)


def text_mask(txt, font, size):
    return K.text_alpha(txt, font, size)


def frame_time(i, fps_anim=None):
    """Output frame -> (story time, story frame index). fps_anim < 30 holds poses like stop motion."""
    t = i / FPS
    if fps_anim:
        t = np.floor(t * fps_anim + 1e-6) / fps_anim
    return float(t), min(int(round(t * FPS)), NF - 1)


def run(render, soundtrack, argv=None):
    argv = argv or sys.argv[1:]
    action = argv[0]
    if action == 'test':
        out, ts = argv[1], [float(v) for v in argv[2:]]
        tiles = [cv2.resize(render(min(int(round(t * FPS)), NF - 1)), (480, 270), interpolation=cv2.INTER_AREA) for t in ts]
        rows = (len(tiles) + 2) // 3
        sheet = np.zeros((rows * 270, 3 * 480, 3), np.uint8)
        for j, im in enumerate(tiles):
            sheet[(j // 3) * 270:(j // 3 + 1) * 270, (j % 3) * 480:(j % 3 + 1) * 480] = im
        cv2.imwrite(out, cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif action == 'still':
        im = render(min(int(round(float(argv[2]) * FPS)), NF - 1))
        cv2.imwrite(argv[1], cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    elif action == 'audio':
        A.save_wav(argv[1], soundtrack())
    elif action == 'render':
        out = argv[1]
        crf = argv[2] if len(argv) > 2 else '22'
        tmp_v, tmp_a = out + '.video.mp4', out + '.audio.wav'
        A.save_wav(tmp_a, soundtrack())
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                              '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', crf, '-pix_fmt', 'yuv420p', tmp_v],
                             stdin=subprocess.PIPE)
        for i in range(NF):
            p.stdin.write(np.ascontiguousarray(render(i)).tobytes())
        p.stdin.close()
        p.wait()
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp_v, '-i', tmp_a, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                        '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', out], check=True)
        os.remove(tmp_v)
        os.remove(tmp_a)
