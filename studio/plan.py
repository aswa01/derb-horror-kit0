"""Shot plan of a narrated episode.

auto() reads the story's words (Darija or fos7a) and writes one simple, editable shot per caption unit:
    {"start": 6.2, "end": 11.0, "text": "...", "place": "derb", "mood": "tense",
     "hero": "walk|run|stand|approach|enter|none", "target": "door", "with": ["oldwoman"],
     "events": ["door_open", "face", "eyes", "lights", "lightning"], "shot": "wide|medium|close"}
compile_plan() turns those intents into keyed shots for render.ShadowRenderer (16:9 or 9:16).
Times are story times: the voice starts at OFFSET seconds.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import library as L  # noqa: E402
import sound as SD  # noqa: E402

OFFSET, TAIL, LEAD = 1.0, 3.0, 0.25
WORD = re.compile(r'[ء-يٱ-ۓ]+')
QUOTE = re.compile(r'«[^»]*»?|"[^"]*"?|“[^”]*”?')

STRONG = dict(derb=['درب', 'زنقة', 'زقاق', 'حومة', 'دروب'],
              house=['حوش', 'بير', 'رياض'],
              room=['بيت', 'غرفة', 'شرجم', 'مراية', 'فراش', 'سرير', 'ناموسية'],
              cemetery=['مقبرة', 'قبور', 'قبر', 'ضريح', 'جبانة', 'مقابر'],
              valley=['واد', 'وادي', 'نهر', 'ساقية'],
              forest=['غابة', 'غابات', 'زيتون', 'جبل', 'شجر'])
HOUSE_WEAK = {'الدار', 'فالدار', 'للدار', 'لدار', 'بالدار', 'دارهم', 'دارو', 'دارها', 'دارنا', 'ديور', 'الديور'}
HOUSE_ADJ = {'قديمة', 'مهجورة', 'خاوية', 'كبيرة', 'صغيرة', 'خالية', 'مسكونة'}
VALLEY_WEAK = ['دوار', 'بادية', 'عروبية']

WOMAN = {'مرا', 'امرأة', 'مراة', 'عيشة', 'قنديشة', 'لالة', 'بنت', 'عروسة', 'سيدة', 'مرتو', 'مراتو', 'جنية', 'شيخة'}
OLD = {'عجوزة', 'عجوز', 'شارفة', 'شارف', 'جدة', 'جدتو', 'ميمتو', 'الحاجة'}
CHILD = {'طفل', 'طفلة', 'وليد', 'وليدة', 'الطفل'}
DJINN = ['جنون', 'عفريت', 'شيطان', 'غول', 'غولة', 'مسخ', 'شبح', 'الجن']
RUN = ['جرى', 'جرا', 'كيجري', 'يجري', 'هرب', 'كيهرب', 'يهرب', 'ركض', 'هربات', 'جرات', 'جريت', 'هربت']
STAND = ['وقف', 'تسمر', 'تجمد', 'تبلوكى', 'وقفات']
APPROACH = ['تقرب', 'تقربات', 'قرب', 'تقدم', 'تقدمات']
ENTER = ['دخل', 'دخلات', 'كيدخل', 'دخلو']
MOVE = ['كيدوز', 'يدوز', 'دوز', 'كيمشي', 'يمشي', 'مشى', 'كيدخل', 'يدخل']
OPEN = ['تحل', 'تحلات', 'انفتح', 'تفتح', 'تفتحات', 'فتح', 'فتحات', 'تحلو']
CLOSE = ['تسد', 'تسدات', 'انغلق', 'تغلق', 'سد', 'سدات']
FACE = ['وجه', 'وجهها', 'وجهو', 'الوجه']
EYES = ['عينيها', 'عينيه', 'عينين', 'عيون', 'عيونها', 'عينيو', 'عينو', 'عينها']
RED = ['حمرين', 'حمر', 'حمرا', 'كيشعلو', 'كتشعل', 'جمر', 'الجمر', 'كيضويو', 'ضاويين', 'كيلمعو']
LIGHT = ['الضو', 'ضو', 'الضوء', 'الفنار', 'فنار', 'الشمعة', 'شمعة', 'الضواو', 'الضوايات']
OUT = ['طفا', 'كيطفا', 'تطفا', 'انطفأ', 'طفات', 'كيشعل', 'ويشعل', 'كيطفى']
THUNDER = ['رعد', 'الرعد', 'برق', 'البرق']
SAID = ['قال', 'قالت', 'قاليه', 'جاوب', 'جاوبات', 'سولو', 'سولات', 'كتقول', 'كيقول', 'قالو', 'قالتلو']
CALL = ['صوت', 'كتعيط', 'كيعيط', 'تعيط', 'تناديه', 'كتنادي', 'كينادي', 'نادى', 'نادات', 'همس', 'كتهمس', 'كيهمس', 'صرخ', 'وشوش']
TARGETS = [('door', ['باب', 'الباب', 'البيبان']), ('well', ['بير']), ('mirror', ['مراية']), ('window', ['شرجم', 'نافذة', 'شباك']),
           ('grave', ['قبر', 'قبور']), ('tree', ['شجرة']), ('koubba', ['ضريح', 'قبة']), ('lantern', ['فنار'])]
TARGET_Y = dict(door=760, well=745, mirror=470, window=420, grave=860, tree=700, koubba=640, lantern=600, table=790,
                passage=700, woman=700, oldwoman=730, djinn=620)
CAM_X = dict(derb=(300, 2300), house=(600, 1500), room=(760, 1160), cemetery=(300, 2000), valley=(500, 2200), forest=(300, 2100))
FRAME_H = {'wide': (1.0, 560.0), 'medium': (1.28, 610.0), 'close': (1.7, 640.0)}
FRAME_V = {'wide': (0.82, 640.0), 'medium': (1.0, 660.0), 'close': (1.3, 680.0)}
WALK, RUNV = 85.0, 380.0


def words_of(text):
    return [(m.group(0), m.start()) for m in WORD.finditer(text)]


def has(words, kws):
    return any(SD.match(w, kws) for w, _ in words)


def has_exact(words, kws):
    return any(SD.stems(w) & kws or w in kws for w, _ in words)


def pos_of(text, words, kws, exact=False):
    """Fraction of the unit's text where the first matching word starts (to time an event with the voice)."""
    for w, p in words:
        if (exact and (SD.stems(w) & kws or w in kws)) or (not exact and SD.match(w, kws)):
            return p / max(1, len(text))
    return None


def old_here(ws):
    for k, (w, _) in enumerate(ws):
        if SD.stems(w) & (OLD - {'الحاجة'}):
            return True
        if w == 'الحاجة':
            prv = ws[k - 1][0] if k else ''
            nxt = ws[k + 1][0] if k + 1 < len(ws) else ''
            if prv not in ('هاد', 'داك', 'شي', 'هادي', 'ديك') and nxt not in ('اللي', 'لي', 'هادي', 'ديال', 'هاد'):
                return True
    return False


def detect(text):
    """What a caption unit says: places, people, the hero's action, targets and events (quotes are ignored)."""
    outside = QUOTE.sub(' ', text)
    ws, wa = words_of(outside), words_of(text)
    d = dict(places=[], chars=set(), act=None, target=None, events=[], said=False, call=False, quote=bool(QUOTE.search(text)))
    for name, kws in STRONG.items():
        if has(ws, kws):
            d['places'].append(name)
    tok = [w for w, _ in ws]
    weak_house = any(w in HOUSE_WEAK for w in tok) or any(w == 'دار' and k + 1 < len(tok) and tok[k + 1] in HOUSE_ADJ
                                                         for k, w in enumerate(tok))
    d['house_weak'] = weak_house
    d['enter'] = has(ws, ENTER)
    d['valley_weak'] = has(ws, VALLEY_WEAK)
    if has_exact(ws, WOMAN):
        d['chars'].add('woman')
    if old_here(ws):
        d['chars'].add('oldwoman')
    if has_exact(ws, CHILD) or ('صغير' in tok and ('ولد' in tok or 'دري' in tok)):
        d['chars'].add('child')
    if has(ws, DJINN) or 'الجن' in tok or 'جن' in tok:
        d['chars'].add('djinn')
    neg = 'ما بقاش' in outside or 'ما بقاتش' in outside or 'عمرو ما' in outside or 'ما عاودش' in outside
    if neg and has(ws, MOVE):
        d['act'] = 'none'
    elif has(ws, RUN):
        d['act'] = 'run'
    elif has(ws, APPROACH):
        d['act'] = 'approach'
    elif has(ws, ENTER):
        d['act'] = 'enter'
    elif has(ws, STAND):
        d['act'] = 'stand'
    for name, kws in TARGETS:
        if has(ws, kws):
            d['target'] = name
            break
    door = has(ws, ['باب', 'الباب', 'البيبان'])
    p = pos_of(outside, ws, OPEN)
    if door and p is not None:
        d['events'].append(('door_open', p))
    p = pos_of(outside, ws, CLOSE)
    if door and p is not None:
        d['events'].append(('door_close', p))
    p = pos_of(outside, ws, FACE)
    if p is not None:
        d['events'].append(('face', p))
    p = pos_of(outside, ws, EYES)
    if p is not None and has(ws, RED):
        d['events'].append(('eyes', p))
    p = pos_of(outside, ws, OUT)
    if p is not None and has(ws, LIGHT):
        d['events'].append(('lights', p))
    p = pos_of(outside, ws, THUNDER)
    if p is not None:
        d['events'].append(('lightning', p))
    d['said'] = d['quote'] and has(ws, SAID)
    d['call'] = has(ws, CALL)
    d['quote_pos'] = None
    m = QUOTE.search(text)
    if m:
        d['quote_pos'] = (m.start() / max(1, len(text)), m.end() / max(1, len(text)))
    del wa
    return d


def unit_time(u, frac):
    return u['start'] + (u['stop'] - u['start']) * frac


def auto(units, moods, voice_dur, title=''):
    """Editable intents, one shot per caption unit."""
    total = OFFSET + voice_dur + TAIL
    shots, place, present, seen_ghost = [], None, set(), None
    for i, u in enumerate(units):
        d = detect(u['text'])
        start = 0.0 if i == 0 else round(u['start'] + OFFSET - LEAD, 2)
        new = None
        strong = [p for p in d['places'] if not (p == 'house' and d['quote'] and not d['enter'])]
        if strong:
            order = ['cemetery', 'room', 'house', 'forest', 'valley', 'derb']
            if 'house' in strong and place == 'derb' and not d['enter']:
                strong = [p for p in strong if p != 'house'] or ['derb']
            new = sorted(strong, key=order.index)[0]
        elif d['house_weak'] and (d['enter'] or place is None):
            new = 'house'
        elif d['valley_weak'] and place is None:
            new = 'valley'
        if new is None:
            new = place or 'derb'
        if new != place:
            present = set()
        place = new
        arrived = d['chars'] - present
        if d['chars']:
            present = set(d['chars'])
        elif not d['said']:
            present = {c for c in present if c == 'oldwoman'}
        events = [e for e, _ in d['events']]
        if 'face' in events or ('eyes' in events and place in ('house', 'room')):
            present.discard('woman')
            if 'face' not in events:
                events.append('face')
        if 'woman' in present and d['call'] and not d['said']:
            present.discard('woman')
        if present & {'woman', 'djinn'} or 'face' in events:
            seen_ghost = 'djinn' if 'djinn' in present else 'woman'
        same = bool(shots) and shots[-1]['place'] == place
        act = d['act']
        if act is None:
            if same and shots[-1]['hero'] == 'none':
                act = 'none'
            elif d['said'] or moods[i] == 'scare':
                act = 'stand'
            elif 'oldwoman' in arrived:
                act = 'approach'
            else:
                act = 'walk'
        target = d['target']
        if 'oldwoman' in arrived or (d['said'] and 'oldwoman' in present):
            target = 'oldwoman'
        if target == 'well' and place != 'house':
            target = None
        if target == 'mirror' and place != 'room':
            target = None
        if target is None and 'oldwoman' in present:
            target = 'oldwoman'
        if 'face' in events and place == 'house':
            target = 'well'
        if 'face' in events and place == 'room':
            target = 'mirror'
        sh = dict(start=start, end=None, text=u['text'], place=place, mood=moods[i], hero=act, target=target,
                  **{'with': sorted(present)}, events=sorted(set(events)), shot=None)
        sh['_t'] = {e: round(unit_time(u, p) + OFFSET, 2) for e, p in d['events']}
        if 'face' in events and 'face' not in sh['_t']:
            sh['_t']['face'] = sh['_t'].get('eyes', round(unit_time(u, 0.4) + OFFSET, 2))
        if d['quote_pos'] and d['call'] and not d['said']:
            sh['creature'] = [round(unit_time(u, d['quote_pos'][0]), 2), round(u['stop'], 2)]
        shots.append(sh)
    for k, sh in enumerate(shots):
        sh['end'] = shots[k + 1]['start'] if k + 1 < len(shots) else round(total, 2)
    merged = []
    for sh in shots:
        if merged and sh['end'] - sh['start'] < 1.2 and sh['place'] == merged[-1]['place']:
            merged[-1]['end'] = sh['end']
            merged[-1]['text'] += ' ' + sh['text']
            merged[-1]['events'] = sorted(set(merged[-1]['events']) | set(sh['events']))
            merged[-1]['_t'].update(sh['_t'])
            continue
        merged.append(sh)
    shots = merged
    prev = None
    for k, sh in enumerate(shots):
        if sh['place'] != (prev or {}).get('place'):
            sh['shot'] = 'wide'
        elif sh['mood'] == 'scare' and (sh['events'] or sh['target']):
            sh['shot'] = 'close'
        elif sh['hero'] == 'approach' or 'oldwoman' in sh['with']:
            sh['shot'] = 'medium'
        elif sh['hero'] == 'run':
            sh['shot'] = 'wide'
        else:
            sh['shot'] = 'medium' if prev['shot'] == 'wide' else 'wide'
        prev = sh
    if shots:
        last = shots[-1]
        last['ending'] = seen_ghost or 'woman'
        if last['hero'] == 'walk':
            last['hero'] = 'stand'
    return dict(title=title, offset=OFFSET, duration=round(total, 2), shots=shots)


# ------------------------------------------------------------------ compile
_PLACES = {}


def place_obj(name):
    if name not in _PLACES:
        _PLACES[name] = L.make_place(name)
    return _PLACES[name]


def target_x(pl, name, others):
    if name in others:
        return others[name]
    return pl.spots.get(name)


def clamp(v, a, b):
    return max(a, min(b, v))


def compile_plan(plan, vertical=False, cues=()):
    """Render shots (keys, camera, characters) from the intents."""
    FR = FRAME_V if vertical else FRAME_H
    out, hero_x, door, prev_place = [], {}, {}, None
    for k, s in enumerate(plan['shots']):
        name = s['place']
        pl = place_obj(name)
        d = max(0.3, s['end'] - s['start'])
        lo, hi = pl.x_range
        act = s.get('hero', 'walk')
        tmap = s.get('_t', {})

        def u_at(t, default=0.5):
            return default if t is None else clamp((t - s['start']) / d, 0.02, 0.98)
        new_place = name != prev_place
        x0 = pl.spots['start'] if new_place or name not in hero_x else hero_x[name]
        if x0 > hi - 250:
            x0 = pl.spots['start']
        if act == 'none' and new_place:
            x0 = pl.spots.get('door', pl.spots['mid']) - 170
        others = {}
        tname = s.get('target')
        tx = pl.spots.get(tname) if tname in pl.spots else None
        if 'oldwoman' in s.get('with', []):
            ox = tx + 260 if tx is not None else x0 + (330 if act in ('stand', 'approach') else 330 + WALK * d)
            others['oldwoman'] = clamp(ox, lo + 300, hi - 100)
        if 'woman' in s.get('with', []):
            others['woman'] = clamp(pl.spots.get('woman', x0 + 620), lo + 300, hi)
        if 'djinn' in s.get('with', []):
            others['djinn'] = clamp(x0 + 640, lo + 300, hi)
        if tx is None and tname in others:
            tx = others[tname]
        ease = 'lin'
        if act == 'run':
            if new_place:
                x0 = lo - 120
            x1 = min(x0 + RUNV * d, max(x0 + 300, pl.spots['mid'] + 350))
            uc = (x1 - x0) / (RUNV * d)
            keys = [(0, x0), (1, x1)] if uc > 0.97 else [(0, x0), (uc, x1), (1, x1)]
        elif act == 'stand' or act == 'none':
            if tx is not None and abs(tx - x0) < 120:
                x0 = tx - 170
            keys = [(0, x0), (1, x0)]
            x1 = x0
        elif act == 'approach' and tx is not None:
            stop = tx - 170 if tx >= x0 else tx + 170
            reach = WALK * d * 0.75
            if abs(stop - x0) > reach:
                x0 = stop - reach if stop > x0 else stop + reach
            keys, x1, ease = [(0, x0), (0.78, stop), (1, stop)], stop, 'out'
        else:
            if act == 'enter' and new_place:
                x0 = pl.spots['start'] - 60
            x1 = x0 + WALK * d
            keys = [(0, x0), (1, x1)]
            if tx is not None and tx > x0 - 60:
                stop = tx - 170
                if stop - x0 < 40:
                    x1, keys = x0, [(0, x0), (1, x0)]
                elif stop < x1:
                    uc = (stop - x0) / (WALK * d)
                    x1, keys, ease = stop, [(0, x0), (uc, stop), (1, stop)], 'out'
        hero_x[name] = x1
        facing = 1 if x1 >= x0 else -1
        if act in ('stand', 'none') and tx is not None:
            facing = 1 if tx >= x0 else -1
        chars = []
        hit = [t for t, nm in cues if nm in ('hit', 'scream') and s['start'] <= t + plan.get('offset', OFFSET) < s['end']]
        uh = u_at(hit[0] + plan.get('offset', OFFSET)) if hit else None
        if act != 'none':
            hero = dict(who=plan.get('hero', 'man'), path=keys, ease=ease, facing=facing, act='run' if act == 'run' else 'walk')
            if uh is not None:
                hero['flinch'] = [(0, 0.0), (max(0.0, uh - 0.02), 0.0), (min(1.0, uh + 0.05), 1.0), (1, 0.55)]
            elif s.get('mood') != 'calm' and tname in ('door', 'well', 'mirror') and act in ('approach', 'stand'):
                hero['raise'] = [(0, 0.0), (0.6, 0.8), (1, 0.8)]
            chars.append(hero)
        fresh = new_place or k == 0
        for who, x in others.items():
            prev_with = plan['shots'][k - 1].get('with', []) if k else []
            ch = dict(who=who, x=x, facing=-1 if x > x1 else 1)
            if who not in prev_with or fresh:
                ch['alpha'] = [(0, 0.0), (0.22, 1.0)]
            if who == 'woman' and 'eyes' in s.get('events', []):
                ch['eyes'] = True
            if who == 'djinn':
                ch['reach'] = [(0, 0.0), (1, 1.0)]
            chars.append(ch)
        if s.get('ending'):
            gx = clamp(x1 + 560, lo + 400, hi)
            g = dict(who=s['ending'], x=gx, facing=-1, alpha=[(0, 0.0), (0.55, 0.0), (0.85, 0.85), (1, 0.85)])
            if s['ending'] == 'woman':
                g['eyes'] = True
            chars.append(g)
        shot = dict(place=name, start=s['start'], end=s['end'], mood=s.get('mood', 'calm'), chars=chars)
        ev = s.get('events', [])
        if 'door_open' in ev:
            ud = u_at(tmap.get('door_open'))
            shot['door'] = [(0, 1.0 if door.get(name) else 0.0), (max(0.0, ud - 0.02), 1.0 if door.get(name) else 0.0), (min(1.0, ud + 0.16), 1.0)]
            door[name] = True
        elif 'door_close' in ev:
            ud = u_at(tmap.get('door_close'))
            shot['door'] = [(0, 1.0), (ud, 1.0), (min(1.0, ud + 0.08), 0.0)]
            door[name] = False
        elif door.get(name):
            shot['door'] = [(0, 1.0)]
        if 'face' in ev:
            uf = u_at(tmap.get('face'))
            shot['face'] = [(0, 0.0), (max(0.0, uf - 0.12), 0.0), (min(1.0, uf + 0.04), 1.0)]
            shot['face_rise'] = [(0, 0.2), (max(0.0, uf - 0.12), 0.2), (min(1.0, uf + 0.25), 1.0)]
        if 'lights' in ev:
            shot['flicker'] = True
        if s.get('red'):
            shot['red'] = float(s['red'])
        frame = s.get('shot') or 'wide'
        z, cy = FR[frame]
        cxlo, cxhi = (lo + 220, hi - 220) if vertical else CAM_X.get(name, (lo + 900, hi - 900))
        if frame == 'close' and tx is not None:
            ty = TARGET_Y.get(tname, 700)
            cx0 = cx1 = clamp(tx - (40 if not vertical else 0), cxlo, cxhi)
            cy = ty + (20 if not vertical else 60)
            zz = [z, z + 0.12]
        elif frame == 'medium':
            if tx is not None and not vertical:
                cx0 = clamp((keys[0][1] + tx) / 2, cxlo, cxhi)
                cx1 = clamp((x1 + tx) / 2, cxlo, cxhi)
            else:
                cx0 = clamp(keys[0][1] + 140 * facing, cxlo, cxhi)
                cx1 = clamp(x1 + 140 * facing, cxlo, cxhi)
            zz = [z, z + 0.06]
        else:
            look = 60 if vertical else 220
            cx0 = clamp(keys[0][1] + look * facing, cxlo, cxhi)
            cx1 = clamp(x1 + look * facing, cxlo, cxhi)
            if act == 'run' and not vertical:
                cx0, cx1 = clamp(keys[0][1] + 500, cxlo, cxhi), clamp(x1 - 200, cxlo, cxhi)
            zz = [z, z + 0.03]
        if s.get('ending'):
            zz = [z, z + 0.18]
        cam = [(0, (cx0, cy, zz[0])), (1, (cx1, cy, zz[1]))]
        if uh is not None:
            uh2 = min(0.99, uh + 0.03)
            zh = zz[0] + (zz[1] - zz[0]) * uh
            ch_ = cx0 + (cx1 - cx0) * uh
            cam = [(0, (cx0, cy, zz[0])), (uh, (ch_, cy, zh)), (uh2, (ch_, cy - 10, zh + 0.22)), (1, (cx1, cy - 14, zz[1] + 0.27))]
        shot['cam'] = cam
        shot['cam_ease'] = 'lin' if frame == 'wide' and act in ('walk', 'enter', 'run') and uh is None else 'both'
        out.append(shot)
        prev_place = name
    return out


def fx_events(plan, cues):
    """Visual effects in story time from the sound cues and the shots' events."""
    off = plan.get('offset', OFFSET)
    fx = []
    for t, name in cues:
        t += off
        if name == 'hit':
            fx += [(t, 'flash'), (t, 'shake'), (t, 'glitch')]
        elif name == 'scream':
            fx += [(t, 'shake'), (t, 'glitch')]
        elif name == 'thunder':
            fx.append((t, 'lightning'))
    for s in plan['shots']:
        for ev in s.get('events', []):
            if ev == 'lights':
                fx.append((s.get('_t', {}).get('lights', (s['start'] + s['end']) / 2), 'lights'))
            if ev == 'lightning' and 'lightning' in s.get('_t', {}):
                fx.append((s['_t']['lightning'], 'lightning'))
    return sorted(fx)


PLACE_AR = dict(derb='الدرب', house='الحوش', room='البيت', cemetery='المقبرة', valley='الواد', forest='الغابة')
OBJECT_AR = dict(well='بير', door='باب', mirror='مراية', window='شرجم', tree='شجرة', koubba='ضريح', lantern='فنار')
BEING_AR = dict(djinn='جن', woman='مرا', oldwoman='عجوزة', child='ولد')


def auto_title(plan):
    """A short title from the strongest moment of the plan (used when no title is given), e.g. «بير الحوش»."""
    rank = {'face': 4, 'eyes': 3, 'door_open': 2}
    best, score = None, -1
    for s in plan['shots']:
        v = max([rank.get(e, 0) for e in s.get('events', [])] + [0]) + (1 if s.get('mood') == 'scare' else 0)
        if v > score:
            best, score = s, v
    if best is None:
        return 'الدرب المظلم'
    place = PLACE_AR.get(best['place'], 'الدرب')
    if best.get('target') in OBJECT_AR:
        return '%s %s' % (OBJECT_AR[best['target']], place)
    for who in ('djinn', 'woman', 'oldwoman', 'child'):
        if who in best.get('with', []) or best.get('ending') == who:
            return '%s %s' % (BEING_AR[who], place)
    return 'ليلة %s' % place


def creature_ranges(plan):
    return [tuple(s['creature']) for s in plan['shots'] if s.get('creature')]


def save(plan, path):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)


def load(path):
    return json.load(open(path, encoding='utf-8'))
