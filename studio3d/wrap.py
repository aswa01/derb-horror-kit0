#!/usr/bin/env python3
"""يركّب الحلقة كاملة: الهوك (اختياري)، المقدمة بالعنوان، القصة، الخاتمة.
  python3 -I studio3d/wrap.py --title "دار الكرا" --story story.mp4 [--hook hook.mp4] --out out/episode.mp4
الأحجام والإطارات والصوت تُوحَّد وحدها على مقاس فيديو القصة (أفقي 1920x1080 أو عمودي 1080x1920)."""
import argparse, json, os, subprocess
from fractions import Fraction
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)


def probe(p):
    s = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', p], capture_output=True, check=True).stdout)
    v = next(q for q in s['streams'] if q['codec_type'] == 'video')
    return v, any(q['codec_type'] == 'audio' for q in s['streams']), float(s['format']['duration'])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--title', required=True); ap.add_argument('--story', required=True)
    ap.add_argument('--hook'); ap.add_argument('--out', required=True); o = ap.parse_args()
    v = probe(o.story)[0]; vert = int(v['height']) > int(v['width']); fps = 30 if Fraction(v['avg_frame_rate']) > 27 else 24
    W, H = (1080, 1920) if vert else (1920, 1080)
    subprocess.run([os.path.join(HERE, 'brand.sh'), o.title, str(fps)] + (['v'] if vert else []), check=True)
    b = os.path.join(ROOT, 'out', 'brand', '%s' + ('_v' if vert else '') + '.mp4')
    parts = [p for p in (o.hook, b % 'intro', o.story, b % 'outro') if p]; a = []; f = ''
    for i, p in enumerate(parts):
        _, snd, d = probe(p); a += ['-i', p]
        f += f'[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:-1:-1,setsar=1,fps={fps},format=yuv420p[v{i}];'
        f += (f'[{i}:a]aresample=48000,aformat=channel_layouts=stereo,apad' if snd else 'anullsrc=r=48000:cl=stereo') + f',atrim=0:{d}[a{i}];'
    f += ''.join(f'[v{i}][a{i}]' for i in range(len(parts))) + f'concat=n={len(parts)}:v=1:a=1[v][a]'
    os.makedirs(os.path.dirname(os.path.abspath(o.out)), exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *a, '-filter_complex', f, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '19', '-preset', 'medium',
                    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', o.out], check=True)
    print(o.out)


if __name__ == '__main__':
    main()
