#!/usr/bin/env python3
"""يصوّر فيلمًا من films/ إلى MP4.
  python3 -I studio3d/render.py intro --title "الدقة الثالثة" [--v] [--out out/intro.mp4] [--audio x.wav]
  python3 -I studio3d/render.py FILM --stills 1,5,9        -> صورة واحدة فيها لقطات للمراجعة
التصوير على قطع من 15 ثانية؛ إن انقطع، أعد الأمر نفسه فيكمل من حيث توقف (وللبدء من جديد احذف الملفات *.pN.mp4).
--v = عمودي 9:16، والافتراضي أفقي 16:9."""
import argparse, base64, functools, http.server, os, subprocess, sys, threading, urllib.parse
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = os.environ.get('CHROME_PATH') or next((p for p in ('/opt/pw-browsers/chromium',) if os.path.exists(p)), None)


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def serve():
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=HERE))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]


def opened(p, url):
    b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
                          executable_path=CHROME)
    g = b.new_page()
    g.on('pageerror', lambda m: print('page error:', m, file=sys.stderr))
    g.on('console', lambda m: print('page:', m.text[:300], file=sys.stderr) if m.type == 'error' else None)
    g.goto(url)
    g.wait_for_function('window.ready', timeout=120000)
    return b, g


def frame(g, t):
    return base64.b64decode(g.evaluate("t=>{draw(t);return document.getElementById('o').toDataURL('image/jpeg',.94)}", t).split(',')[1])


def part(a):
    url, i0, i1, fps, out = a
    if os.path.exists(out): return out
    from playwright.sync_api import sync_playwright
    port = serve()
    with sync_playwright() as p:
        b, g = opened(p, url.replace('PORT', str(port)))
        ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', str(fps), '-i', '-',
                               '-vf', 'hqdn3d=1.5:1.5:3:3', '-c:v', 'libx264', '-crf', '20', '-preset', 'fast', '-pix_fmt', 'yuv420p', '-f', 'mp4', out + '.tmp'], stdin=subprocess.PIPE)
        for i in range(i0, i1):
            ff.stdin.write(frame(g, i / fps))
        ff.stdin.close(); ff.wait(); b.close()
    os.replace(out + '.tmp', out); print('done', os.path.basename(out), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('film'); ap.add_argument('--title', default=''); ap.add_argument('--series', default=''); ap.add_argument('--v', action='store_true')
    ap.add_argument('--out'); ap.add_argument('--audio'); ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--stills'); ap.add_argument('--workers', type=int, default=min(4, os.cpu_count() or 2))
    ap.add_argument('--ss', type=float, default=1.0, help='دقة المشهد ثلاثي الأبعاد: 0.667 أسرع')
    o = ap.parse_args()
    w, h = (1080, 1920) if o.v else (1920, 1080)
    url = f'http://127.0.0.1:PORT/player.html?film={o.film}&w={w}&h={h}&ss={o.ss}&title={urllib.parse.quote(o.title)}&series={urllib.parse.quote(o.series)}'
    out = o.out or os.path.join(HERE, '..', 'out', o.film + ('_v' if o.v else '') + '.mp4')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, g = opened(p, url.replace('PORT', str(serve())))
        dur = g.evaluate('dur')
        if o.stills:
            ts = [float(x) for x in o.stills.split(',')]
            for i, t in enumerate(ts):
                open(f'{out}.{i}.jpg', 'wb').write(frame(g, t))
            c = min(len(ts), 6 if o.v else 4)
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{out}.%d.jpg', '-vf', f'scale={300 if o.v else 480}:-1,tile={c}x{-(-len(ts) // c)}', '-frames:v', '1', out + '.jpg'], check=True)
            for i in range(len(ts)): os.remove(f'{out}.{i}.jpg')
            print(out + '.jpg'); b.close(); return
        b.close()
    n = round(dur * o.fps); k = max(1, o.workers)
    m = max(k, -(-n // (o.fps * 15))); cuts = [round(n * i / m) for i in range(m + 1)]
    with ProcessPoolExecutor(k) as ex:
        parts = list(ex.map(part, [(url, cuts[i], cuts[i + 1], o.fps, f'{out}.p{i}.mp4') for i in range(m)]))
    open(out + '.txt', 'w').write(''.join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    a = ['-i', o.audio, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '192k', '-t', str(dur)] if o.audio else []
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', out + '.txt', *a, '-c:v', 'copy', '-movflags', '+faststart', out], check=True)
    for p in parts + [out + '.txt']: os.remove(p)
    print(out)


if __name__ == '__main__':
    main()
