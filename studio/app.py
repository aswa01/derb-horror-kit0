"""One command for the automatic montage (run by .github/workflows/montage.yml for each episode sent from the page).

    python3 -I studio/app.py inbox/<name>

The folder holds story.txt and the voice; optional: title.txt, style.txt (shadows, motion or images), images/.
Makes the episode, the Short and the thumbnail, then gathers them with the subtitles in out/<name>/release/,
with title.txt (the title used) and notes.md (the release text).
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import episode as E  # noqa: E402
import plan as PL  # noqa: E402
import short as SH  # noqa: E402
import thumbnail as TH  # noqa: E402

STYLES = ('shadows', 'motion', 'images')
TAGS = '#الدرب_المظلم #قصص_رعب #قصص_مغربية #رعب #حكايات'


def read(ep, name):
    p = os.path.join(ep, name)
    return open(p, encoding='utf-8').read().strip() if os.path.exists(p) else ''


def main(ep):
    name = E.slug(ep)
    style = read(ep, 'style.txt') or 'shadows'
    if style not in STYLES:
        style = 'shadows'
    if style == 'images' and not os.path.isdir(os.path.join(ep, 'images')):
        style = 'shadows'
    title = read(ep, 'title.txt')
    ctx = E.prepare(ep, title=title or None)
    if not title:
        title = PL.auto_title(ctx['plan'])
        ctx['plan']['title'] = title
    E.log('title:', title, '| style:', style)
    path, srt, _ = E.build(ep, title, style, ctx=ctx)
    short = SH.build(ep, title, 'shadows' if style == 'motion' else style, ctx=ctx)
    thumb = TH.make(ep, title, 'images' if style == 'images' else 'shadows', ctx=ctx)
    rel = os.path.join(ctx['od'], 'release')
    os.makedirs(rel, exist_ok=True)
    for src, dst in ((path, 'episode.mp4'), (short, 'short.mp4'), (thumb, 'thumbnail.jpg'), (srt, 'subtitles.srt')):
        shutil.copy(src, os.path.join(rel, '%s_%s' % (name, dst)))
    with open(os.path.join(rel, 'title.txt'), 'w', encoding='utf-8') as f:
        f.write(title)
    first = ctx['tl'][0]['text'] if ctx['tl'] else ''
    minutes = (ctx['dur'] + E.INTRO_DUR + E.OUTRO_DUR) / 60
    with open(os.path.join(rel, 'notes.md'), 'w', encoding='utf-8') as f:
        f.write('**%s** (%.1f دقيقة)\n\n' % (title, minutes))
        f.write('- الحلقة: `%s_episode.mp4`\n- الشورت: `%s_short.mp4`\n- الصورة المصغرة: `%s_thumbnail.jpg`\n'
                '- الترجمة ليوتيوب: `%s_subtitles.srt`\n\n' % (name, name, name, name))
        f.write('وصف مقترح ليوتيوب:\n\n> %s ...\n>\n> %s\n' % (first, TAGS))
    E.log('release ready:', rel)


if __name__ == '__main__':
    main(sys.argv[1])
