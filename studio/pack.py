"""Download the free videos and pictures chosen on the page for a story and put them in one ZIP, in scene order.

    python3 -I studio/pack.py packs/<name> OUTDIR

packs/<name>/pack.json: {"title": "...", "items": [{"scene": 1, "text": "...", "kind": "video|photo",
"source": "pexels|pixabay", "id": 123, "url": "https://...", "page": "https://...", "author": "..."}]}
Writes OUTDIR/<name>.zip with the files (01_video_pexels_123.mp4 ...), scenes.txt and credits.txt.
"""
import json
import os
import sys
import time
import urllib.request
import zipfile

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
MAX_BYTES = 400 * 1024 * 1024


def ext_of(item):
    path = item['url'].split('?')[0].lower()
    for e in ('.mp4', '.webm', '.mov', '.jpg', '.jpeg', '.png', '.webp'):
        if path.endswith(e):
            return e
    return '.mp4' if item.get('kind') == 'video' else '.jpg'


def fetch(url, dst, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(dst, 'wb') as f:
                n = 0
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    n += len(b)
                    if n > MAX_BYTES:
                        raise IOError('file too large')
                    f.write(b)
            return n
        except Exception as e:  # noqa: BLE001 - report and retry any network failure
            print('retry %d %s: %s' % (k + 1, url, e), flush=True)
            time.sleep(2 + 3 * k)
    return 0


def main(folder, outdir):
    spec = json.load(open(os.path.join(folder, 'pack.json'), encoding='utf-8'))
    name = os.path.basename(os.path.normpath(folder))
    work = os.path.join(outdir, name)
    os.makedirs(work, exist_ok=True)
    scenes, credits, got, missed = {}, [], [], []
    for it in spec.get('items', []):
        sc = int(it.get('scene', 0))
        fn = '%02d_%s_%s_%s%s' % (sc, it.get('kind', 'video'), it.get('source', 'web'), it.get('id', len(got)), ext_of(it))
        dst = os.path.join(work, fn)
        n = fetch(it['url'], dst)
        if not n:
            print('skipped', it['url'], flush=True)
            missed.append(it)
            if os.path.exists(dst):
                os.remove(dst)
            continue
        got.append(fn)
        scenes.setdefault(sc, [it.get('text', ''), []])[1].append(fn)
        who = it.get('author') or '?'
        site = {'pexels': 'Pexels', 'pixabay': 'Pixabay'}.get(it.get('source'), it.get('source', ''))
        credits.append('%s — %s %s / %s — %s' % (fn, 'Video by' if it.get('kind') == 'video' else 'Photo by', who, site, it.get('page', '')))
        print('ok %s (%.1f MB)' % (fn, n / 1048576), flush=True)
    with open(os.path.join(work, 'scenes.txt'), 'w', encoding='utf-8') as f:
        f.write('%s\n\n' % spec.get('title', name))
        for sc in sorted(scenes):
            text, files = scenes[sc]
            f.write('المشهد %d: %s\n' % (sc, text))
            for fn in files:
                f.write('    %s\n' % fn)
            f.write('\n')
    with open(os.path.join(work, 'credits.txt'), 'w', encoding='utf-8') as f:
        f.write('Free media from Pexels (pexels.com) and Pixabay (pixabay.com)\n\n' + '\n'.join(credits) + '\n')
    zpath = os.path.join(outdir, name + '.zip')
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_STORED) as z:
        for fn in sorted(os.listdir(work)):
            z.write(os.path.join(work, fn), fn)
    with open(os.path.join(outdir, 'title.txt'), 'w', encoding='utf-8') as f:
        f.write(spec.get('title') or name)
    with open(os.path.join(outdir, 'notes.md'), 'w', encoding='utf-8') as f:
        f.write('عدد الملفات: %d، وعدد المشاهد: %d. الملفات مرتبة حسب المشاهد، ومعها `scenes.txt` (نص كل مشهد) و`credits.txt` (المصادر).\n'
                % (len(got), len(scenes)))
        if missed:
            f.write('\nتعذر تحميل %d، ويمكن تحميلها من صفحاتها:\n\n' % len(missed))
            for it in missed:
                f.write('- المشهد %s: %s\n' % (it.get('scene', '?'), it.get('page') or it['url']))
    print('zip:', zpath, '%.1f MB' % (os.path.getsize(zpath) / 1048576), flush=True)
    if not got:
        raise SystemExit('no file could be downloaded')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
