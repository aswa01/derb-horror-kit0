"""Full montage of a narrated horror episode from the voice recording and the story text (free, no Blender).

    python3 -I studio/episode.py build  EPDIR --title "عنوان الحلقة" [--style shadows|motion|images] [--raw] [--no-captions]
    python3 -I studio/episode.py stills EPDIR [out.jpg]        one picture per shot, to check the plan before rendering
    python3 -I studio/episode.py plan   EPDIR                  (re)write EPDIR/plan.json from the story

EPDIR holds story.txt and the voice (any audio file, voice.* preferred); optional: plan.json (edited shot plan),
title.txt, images/ (for --style images). Everything made goes to out/<EPDIR name>/:
episode video with the titled intro and the subscribe outro, subtitles.srt (YouTube timing), mix.wav, voice_clean.wav.
"""
import argparse
import bisect
import hashlib
import json
import os
import subprocess
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import align as AL  # noqa: E402
import plan as PL  # noqa: E402
import render as R  # noqa: E402
import sound as SD  # noqa: E402
import voice as V  # noqa: E402

FPS = 30
SIZES = {False: (1920, 1080), True: (1080, 1920)}
INTRO_DUR, OUTRO_DUR = 6.0, 5.0
AUDIO_EXT = ('.wav', '.mp3', '.m4a', '.aac', '.ogg', '.opus', '.flac', '.mp4', '.webm', '.amr', '.3gp', '.mov')
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.webp')


def log(*a):
    print(*a, flush=True)


def out_dir(ep):
    d = os.path.join(ROOT, 'out', os.path.basename(os.path.normpath(ep)))
    os.makedirs(d, exist_ok=True)
    return d


def slug(ep):
    return os.path.basename(os.path.normpath(ep))


def find_voice(ep):
    files = sorted(f for f in os.listdir(ep) if f.lower().endswith(AUDIO_EXT))
    if not files:
        raise SystemExit('no voice recording in %s' % ep)
    pref = [f for f in files if f.lower().startswith('voice')]
    return os.path.join(ep, (pref or files)[0])


def episode_title(ep, given=None, plan=None):
    if given:
        return given
    p = os.path.join(ep, 'title.txt')
    if os.path.exists(p):
        return open(p, encoding='utf-8').read().strip()
    return (plan or {}).get('title') or 'الدرب المظلم'


def prepare(ep, raw=False, replan=False, title=None):
    """Voice cleanup -> caption timing -> shot plan -> soundtrack. Returns everything the renderers need."""
    od = out_dir(ep)
    t0 = time.time()
    x = V.load(find_voice(ep))
    y = x if raw else V.clean(x)
    dur = len(y) / V.SR
    units = AL.units_from_text(open(os.path.join(ep, 'story.txt'), encoding='utf-8').read())
    tl = AL.align(y, units)
    json.dump(dict(duration=dur, units=tl), open(os.path.join(od, 'timeline.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    cues, moods = SD.analyse(tl)
    pp = os.path.join(ep, 'plan.json')
    plan = None
    if os.path.exists(pp) and not replan:
        plan = PL.load(pp)
        if abs(plan.get('voice', -9) - dur) > 0.5:
            log('plan.json was made for another recording: writing a new one')
            plan = None
    if plan is None:
        plan = PL.auto(tl, moods, dur, title or '')
        plan['voice'] = round(dur, 2)
        PL.save(plan, pp)
    if title:
        plan['title'] = title
    ranges = PL.creature_ranges(plan)
    if ranges:
        ons = AL.onsets(y)
        y = V.creature(y, [(AL.snap(a, ons), b) for a, b in ranges])
    V.save(os.path.join(od, 'voice_clean.wav'), y)
    mix, cues, moods = SD.mix(y, tl, plan['duration'], plan['offset'])
    V.save(os.path.join(od, 'mix.wav'), mix)
    log('voice %.1f s, %d lines, %d shots, %d sound effects (%.0f s)' % (dur, len(tl), len(plan['shots']), len(cues), time.time() - t0))
    return dict(ep=ep, od=od, plan=plan, tl=tl, cues=cues, moods=moods, mix=mix, dur=dur)


def story_units(ctx):
    off = ctx['plan']['offset']
    return [dict(u, start=u['start'] + off, stop=u['stop'] + off) for u in ctx['tl']]


def assign_images(ep, shots):
    folder = os.path.join(ep, 'images')
    imgs = sorted(f for f in os.listdir(folder) if f.lower().endswith(IMAGE_EXT)) if os.path.isdir(folder) else []
    if not imgs:
        raise SystemExit('style images: put the pictures in %s (01.jpg, 02.jpg ...)' % folder)
    moves = ['push', 'left', 'pull', 'right']
    for k, s in enumerate(shots):
        s.setdefault('image', imgs[min(len(imgs) - 1, k * len(imgs) // len(shots))])
        s.setdefault('move', moves[k % 4])
    return folder


class Story:
    """Frames of the story part (story time 0 = first frame after the intro)."""

    def __init__(self, ctx, style='shadows', vertical=False, captions=True, size=None):
        self.ctx, self.style = ctx, style
        W, H = size or SIZES[vertical]
        plan = ctx['plan']
        self.shots = PL.compile_plan(plan, vertical, ctx['cues'])
        for s, p in zip(self.shots, plan['shots']):
            for k in ('image', 'move'):
                if k in p:
                    s[k] = p[k]
        self.fx = PL.fx_events(plan, ctx['cues'])
        self.units = story_units(ctx)
        if style == 'motion':
            self.r = R.MotionRenderer(W, H)
        elif style == 'images':
            self.r = R.ImageRenderer(W, H, assign_images(ctx['ep'], self.shots))
        else:
            self.r = R.ShadowRenderer(W, H)
        self.cap = R.Captions(W, H, vertical) if captions and style != 'motion' else None
        self.starts = [s['start'] for s in self.shots]
        self.total = plan['duration']

    def shot_index(self, t):
        return max(0, min(len(self.shots) - 1, bisect.bisect_right(self.starts, t) - 1))

    def frame(self, t, captions=True):
        k = self.shot_index(t)
        sh = self.shots[k]
        if self.style == 'motion':
            img = self.r.frame(sh, t, self.fx, k, self.units, SD.SCARE)
        else:
            img = self.r.frame(sh, t, self.fx, k)
        g = min(1.0, t / 0.8, (self.total - t) / 1.2)
        if k > 0 and self.shots[k - 1]['place'] != sh['place']:
            g = min(g, (t - sh['start']) / 0.3)
        if k + 1 < len(self.shots) and self.shots[k + 1]['place'] != sh['place']:
            g = min(g, (sh['end'] - t) / 0.3)
        if g < 0.999:
            img = cv2.convertScaleAbs(img, alpha=max(0.0, g))
        if self.cap and captions:
            self.cap.draw(img, self.units, t)
        return img


def kit_part(mode, vertical, title, od):
    """Intro (with the episode title) or outro of the channel kit, video + sound, cached."""
    orient = 'v' if vertical else 'h'
    if mode == 'intro':
        tag = hashlib.md5(title.encode('utf-8')).hexdigest()[:8]
        vid, wav = os.path.join(od, 'intro_%s_%s.mp4' % (orient, tag)), os.path.join(od, 'intro.wav')
    else:
        kd = os.path.join(ROOT, 'out', 'kit')
        os.makedirs(kd, exist_ok=True)
        vid, wav = os.path.join(kd, 'outro_%s.mp4' % orient), os.path.join(kd, 'outro.wav')
    env = dict(os.environ, DERB_TITLE=title)
    if not os.path.exists(vid):
        log('rendering the %s ...' % mode)
        subprocess.run(['python3', '-I', 'scene.py', mode, orient, 'render', vid], cwd=ROOT, env=env, check=True)
    if not os.path.exists(wav):
        subprocess.run(['python3', '-I', 'sfx.py', mode, wav], cwd=ROOT, check=True)
    return vid, wav


def fit(x, n):
    x = x.astype(np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    if len(x) >= n:
        return x[:n]
    return np.concatenate([x, np.zeros((n - len(x), x.shape[1]), np.float32)])


def encode(path, W, H, n, frame_fn, audio, pre=None, post=None, crf=22, label="video"):
    """One x264 encode: [pre.mp4] + rendered frames + [post.mp4], with the given stereo audio (44.1 kHz)."""
    wav = path + '.audio.wav'
    V.save(wav, audio)
    cmd = ['ffmpeg', '-v', 'error', '-y']
    ins = []
    if pre:
        cmd += ['-i', pre]
        ins.append('pre')
    cmd += ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-thread_queue_size', '64', '-i', 'pipe:0']
    ins.append('raw')
    if post:
        cmd += ['-i', post]
        ins.append('post')
    cmd += ['-i', wav]
    parts = ''.join('[%d:v]setsar=1,fps=%d,format=yuv420p[v%d];' % (k, FPS, k) for k in range(len(ins)))
    if len(ins) > 1:
        fc = parts + ''.join('[v%d]' % k for k in range(len(ins))) + 'concat=n=%d:v=1:a=0[v]' % len(ins)
    else:
        fc = parts.replace('[v0];', '[v];')
    cmd += ['-filter_complex', fc, '-map', '[v]', '-map', '%d:a' % len(ins), '-c:v', 'libx264', '-preset', 'veryfast',
            '-crf', str(crf), '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    try:
        for i in range(n):
            p.stdin.write(np.ascontiguousarray(frame_fn(i)).tobytes())
            if i and i % 600 == 0:
                el = time.time() - t0
                log('%s: %d/%d frames, %.0f s left' % (label, i, n, el / i * (n - i)))
    finally:
        p.stdin.close()
        p.wait()
    os.remove(wav)
    if p.returncode:
        raise SystemExit('ffmpeg failed')
    log('%s: %s (%.0f s)' % (label, path, time.time() - t0))


def build(ep, title=None, style='shadows', raw=False, captions=True, replan=False, ctx=None):
    ctx = ctx or prepare(ep, raw, replan, title)
    title = episode_title(ep, title, ctx['plan'])
    od = ctx['od']
    intro, intro_wav = kit_part('intro', False, title, od)
    outro, outro_wav = kit_part('outro', False, title, od)
    st = Story(ctx, style, False, captions)
    n = int(round(st.total * FPS))
    audio = np.concatenate([fit(V.load_stereo(intro_wav), V.SR * 6), fit(ctx['mix'], int(round(n / FPS * V.SR))),
                            fit(V.load_stereo(outro_wav), V.SR * 5)])
    name = '%s_episode%s.mp4' % (slug(ep), '' if style == 'shadows' else '_' + style)
    path = os.path.join(od, name)
    encode(path, 1920, 1080, n, lambda i: st.frame(i / FPS), audio, intro, outro, label='episode')
    srt = os.path.join(od, 'subtitles.srt')
    AL.write_srt(srt, ctx['tl'], INTRO_DUR + ctx['plan']['offset'])
    return path, srt, ctx


def stills(ep, path=None, title=None, style='shadows', vertical=False):
    ctx = prepare(ep, title=title)
    st = Story(ctx, style, vertical, True, (480, 270) if not vertical else (270, 480))
    tiles = []
    for k, s in enumerate(st.shots):
        ts = sorted(set([0.5 * (s['start'] + s['end'])] + [t for t in ctx['plan']['shots'][k].get('_t', {}).values()]))
        t = ts[-1] + 0.6 if len(ts) > 1 else ts[0]
        img = st.frame(min(t, s['end'] - 0.05), captions=False)
        cv2.putText(img, '%d %s %.1fs' % (k + 1, s['place'], s['start']), (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(img)
    cols = 4
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    path = path or os.path.join(ctx['od'], 'stills.jpg')
    cv2.imwrite(path, cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    log('stills:', path)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('action', choices=['build', 'stills', 'plan'])
    ap.add_argument('ep')
    ap.add_argument('out', nargs='?')
    ap.add_argument('--title')
    ap.add_argument('--style', default='shadows', choices=['shadows', 'motion', 'images'])
    ap.add_argument('--raw', action='store_true', help='keep the voice as it is (no cleanup)')
    ap.add_argument('--no-captions', action='store_true')
    ap.add_argument('--replan', action='store_true', help='write a new plan.json even if one exists')
    ap.add_argument('--vertical', action='store_true')
    a = ap.parse_args()
    if a.action == 'build':
        build(a.ep, a.title, a.style, a.raw, not a.no_captions, a.replan)
    elif a.action == 'stills':
        stills(a.ep, a.out, a.title, a.style, a.vertical)
    else:
        prepare(a.ep, a.raw, True, a.title)
        log('plan:', os.path.join(a.ep, 'plan.json'))


if __name__ == '__main__':
    main()
