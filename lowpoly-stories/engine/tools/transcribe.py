#!/usr/bin/env python3
"""Low-Poly Stories - turn a narration recording into a timed transcript (for scenes and word-by-word captions).

  python tools/transcribe.py story.mp3                      # Whisper speech-to-text (Arabic by default)
  python tools/transcribe.py story.mp3 --script story.txt   # you already have the text: time it to the voice
  python tools/transcribe.py --from-txt story.transcript.txt # after fixing words in the .txt (keep the [times])
  options: --model small|medium|turbo|large-v3 (default: the best one already downloaded, else small)
           --no-whisper (with --script: align by pauses only, no model download)
           --lang ar   --out story.transcript.json   --models-dir <folder>

Writes <audio>.transcript.json (segments + words with times), <audio>.transcript.txt (readable, one line per
segment with times) and <audio>.srt (subtitles). Models come from the sherpa-onnx GitHub releases on first use.
"""
import argparse, json, os, re, shutil, subprocess, sys, tarfile, tempfile, urllib.request
import numpy as np

REL = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/'
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODELS = os.environ.get('LOWPOLY_MODELS') or os.path.join(os.path.expanduser('~'), '.lowpoly-stories', 'models')


def ffmpeg_bin():
    if os.environ.get('FFMPEG_PATH'):
        return os.environ['FFMPEG_PATH']
    if shutil.which('ffmpeg'):
        return 'ffmpeg'
    local = os.path.join(HERE, '..', 'node_modules', 'ffmpeg-static', 'ffmpeg.exe' if os.name == 'nt' else 'ffmpeg')
    if os.path.exists(local):
        return local
    sys.exit('ffmpeg not found: run `npm install` in the engine folder or install ffmpeg')


def load_audio(path):
    r = subprocess.run([ffmpeg_bin(), '-v', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True)
    if r.returncode != 0:
        sys.exit('could not read audio: ' + r.stderr.decode(errors='ignore'))
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def download(name, models_dir):
    os.makedirs(models_dir, exist_ok=True)
    url = REL + name
    dst = os.path.join(models_dir, name)
    print(f'downloading {name} ...', flush=True)
    with urllib.request.urlopen(url) as resp, open(dst + '.part', 'wb') as f:
        shutil.copyfileobj(resp, f, 1 << 20)
    os.replace(dst + '.part', dst)
    if name.endswith('.tar.bz2'):
        with tarfile.open(dst) as t:
            t.extractall(models_dir)
        os.remove(dst)


def find_whisper(models_dir, want):
    order = [want] if want else ['turbo', 'large-v3', 'medium', 'small']
    for size in order:
        d = os.path.join(models_dir, f'sherpa-onnx-whisper-{size}')
        if os.path.isdir(d):
            return size, d
    size = want or 'small'
    download(f'sherpa-onnx-whisper-{size}.tar.bz2', models_dir)
    return size, os.path.join(models_dir, f'sherpa-onnx-whisper-{size}')


def model_files(d, size):
    pick = lambda kind: next((os.path.join(d, f) for f in [f'{size}-{kind}.int8.onnx', f'{size}-{kind}.onnx'] if os.path.exists(os.path.join(d, f))), None)
    return pick('encoder'), pick('decoder'), os.path.join(d, f'{size}-tokens.txt')


def vad_segments(audio, models_dir, sr=16000):
    import sherpa_onnx
    vpath = os.path.join(models_dir, 'silero_vad.onnx')
    if not os.path.exists(vpath):
        download('silero_vad.onnx', models_dir)
    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = vpath
    cfg.silero_vad.min_silence_duration = 0.28
    cfg.silero_vad.min_speech_duration = 0.2
    cfg.silero_vad.max_speech_duration = 20
    cfg.sample_rate = sr
    vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=600)
    win = cfg.silero_vad.window_size
    segs = []
    i = 0
    while i < len(audio):
        vad.accept_waveform(audio[i:i + win])
        i += win
        while not vad.empty():
            s = vad.front
            segs.append([s.start / sr, (s.start + len(s.samples)) / sr])
            vad.pop()
    vad.flush()
    while not vad.empty():
        s = vad.front
        segs.append([s.start / sr, (s.start + len(s.samples)) / sr])
        vad.pop()
    # pad a little and merge tiny gaps
    out = []
    for a, b in segs:
        a = max(0.0, a - 0.06); b = min(len(audio) / sr, b + 0.08)
        if out and a - out[-1][1] < 0.18:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


def syllables(w):
    n = len(re.sub(r'[^\w]', '', w))
    return max(1, round(n / 2.3))


def spread_words(text, t0, t1):
    words = [w for w in text.split() if w.strip()]
    if not words:
        return []
    syl = [syllables(w) for w in words]
    tot = sum(syl)
    gap = min(0.06, (t1 - t0) * 0.02)
    span = max(0.1, (t1 - t0) - gap * (len(words) - 1))
    t = t0
    out = []
    for w, s in zip(words, syl):
        d = span * s / tot
        out.append({'w': w, 't0': round(t, 3), 't1': round(t + d, 3)})
        t += d + gap
    return out


def split_sentences(text):
    text = re.sub(r'\s+', ' ', text.strip())
    parts = re.split(r'(?<=[.!?؟…:])\s+|\n+', text)
    return [p.strip() for p in parts if p.strip()]


def align_script(script, segs):
    """Time a known script onto the speech segments: sentences are matched to segments by length, then words
    are spread inside their segment by syllables."""
    sents = split_sentences(script)
    if not segs:
        return []
    lens = [sum(syllables(w) for w in s.split()) for s in sents]
    durs = [b - a for a, b in segs]
    total_l, total_d = sum(lens), sum(durs)
    # cumulative positions on the speech axis
    cum_d = np.cumsum([0] + durs)
    def speech_to_time(x):  # x in seconds of speech -> real time
        k = int(np.searchsorted(cum_d, x, side='right') - 1)
        k = min(max(k, 0), len(segs) - 1)
        return segs[k][0] + (x - cum_d[k])
    out = []
    acc = 0
    for s, l in zip(sents, lens):
        x0 = acc / total_l * total_d; acc += l; x1 = acc / total_l * total_d
        a, b = speech_to_time(x0), speech_to_time(x1 - 1e-6)
        # snap to nearest segment edges when close (sentences usually end at pauses)
        for sa, sb in segs:
            if abs(a - sa) < 0.35: a = sa
            if abs(b - sb) < 0.35: b = sb
        out.append({'t0': round(a, 3), 't1': round(max(b, a + 0.2), 3), 'text': s})
    return out


def transcribe(audio, segs, size, d, lang):
    import sherpa_onnx
    enc, dec, tok = model_files(d, size)
    rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=enc, decoder=dec, tokens=tok, language=lang, task='transcribe', num_threads=max(1, (os.cpu_count() or 2)))
    out = []
    for k, (a, b) in enumerate(segs):
        st = rec.create_stream()
        st.accept_waveform(16000, audio[int(a * 16000):int(b * 16000)])
        rec.decode_stream(st)
        text = st.result.text.strip()
        print(f'  [{a:7.2f} - {b:7.2f}] {text}', flush=True)
        if text:
            out.append({'t0': round(a, 3), 't1': round(b, 3), 'text': text})
    return out


AR_NORM = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ة': 'ه', 'ى': 'ي', 'ؤ': 'و', 'ئ': 'ي'})


def norm(t):
    t = re.sub(r'[\u064B-\u0652\u0640]', '', t)  # harakat + tatweel
    return re.sub(r'[^\w]', '', t.translate(AR_NORM).lower())


def align_with_hyp(script, hyp):
    """Map every word of the known script to a speech segment using the (imperfect) Whisper text of each segment,
    then spread the words inside their segment. Robust to recognition errors because it matches characters."""
    import difflib
    words = [w for w in re.sub(r'\s+', ' ', script).split(' ') if w.strip()]
    if not hyp or not words:
        return []
    hchars, hseg = [], []
    for k, h in enumerate(hyp):
        for ch in norm(h['text']):
            hchars.append(ch); hseg.append(k)
    schars, sword = [], []
    for i, w in enumerate(words):
        for ch in norm(w):
            schars.append(ch); sword.append(i)
    owner = [None] * len(schars)
    sm = difflib.SequenceMatcher(None, schars, hchars, autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for j in range(n):
            owner[a + j] = hseg[b + j]
    # fill gaps by interpolation between known neighbours
    known = [i for i, o in enumerate(owner) if o is not None]
    if not known:
        return []
    for i in range(len(owner)):
        if owner[i] is None:
            prev = max([k for k in known if k < i], default=None)
            nxt = min([k for k in known if k > i], default=None)
            if prev is None: owner[i] = owner[nxt]
            elif nxt is None: owner[i] = owner[prev]
            else: owner[i] = owner[prev] if (i - prev) <= (nxt - i) else owner[nxt]
    seg_of_word = []
    for i in range(len(words)):
        votes = [owner[j] for j in range(len(schars)) if sword[j] == i]
        seg_of_word.append(max(set(votes), key=votes.count) if votes else (seg_of_word[-1] if seg_of_word else 0))
    for i in range(1, len(seg_of_word)):  # keep it monotonic
        seg_of_word[i] = max(seg_of_word[i], seg_of_word[i - 1])
    out = []
    for k, h in enumerate(hyp):
        ws = [words[i] for i in range(len(words)) if seg_of_word[i] == k]
        if ws:
            out.append({'t0': h['t0'], 't1': h['t1'], 'text': ' '.join(ws), 'heard': h['text']})
    return out


def read_txt(path):
    segs = []
    for line in open(path, encoding='utf-8'):
        m = re.match(r'\s*\[\s*([\d.]+)\s*-\s*([\d.]+)\s*\]\s*(.*)', line)
        if m and m.group(3).strip():
            segs.append({'t0': float(m.group(1)), 't1': float(m.group(2)), 'text': m.group(3).strip()})
    return segs


def fmt_srt(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f'{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('audio', nargs='?')
    ap.add_argument('--script')
    ap.add_argument('--from-txt')
    ap.add_argument('--no-whisper', action='store_true')
    ap.add_argument('--model')
    ap.add_argument('--lang', default='ar')
    ap.add_argument('--out')
    ap.add_argument('--models-dir', default=DEFAULT_MODELS)
    a = ap.parse_args()
    if a.from_txt:  # rebuild word timings after hand-fixing the text
        segments = read_txt(a.from_txt)
        old = json.load(open(a.from_txt.replace('.transcript.txt', '.transcript.json'), encoding='utf-8')) if os.path.exists(a.from_txt.replace('.transcript.txt', '.transcript.json')) else {}
        a.audio = a.audio or old.get('audio', 'audio')
        dur = old.get('duration', segments[-1]['t1'] if segments else 0)
        segs = old.get('speech', [])
        method = old.get('method', 'manual') + '+fixed'
        a.out = a.out or a.from_txt.replace('.transcript.txt', '.transcript.json')
    else:
        if not a.audio:
            sys.exit('give an audio file')
        audio = load_audio(a.audio)
        dur = len(audio) / 16000
        print(f'audio {dur:.1f}s, finding speech ...', flush=True)
        segs = vad_segments(audio, a.models_dir)
        print(f'{len(segs)} speech segments')
    if a.from_txt:
        pass
    elif a.script and a.no_whisper:
        segments = align_script(open(a.script, encoding='utf-8').read(), segs)
        method = 'script-aligned-pauses'
    elif a.script:
        size, d = find_whisper(a.models_dir, a.model)
        print(f'whisper {size} (to place the script words) ...', flush=True)
        hyp = transcribe(audio, segs, size, d, a.lang)
        segments = align_with_hyp(open(a.script, encoding='utf-8').read(), hyp) or align_script(open(a.script, encoding='utf-8').read(), segs)
        method = f'script-aligned-whisper-{size}'
    else:
        size, d = find_whisper(a.models_dir, a.model)
        print(f'whisper {size} ...', flush=True)
        segments = transcribe(audio, segs, size, d, a.lang)
        method = f'whisper-{size}'
    words = []
    for s in segments:
        s['words'] = spread_words(s['text'], s['t0'], s['t1'])
        words += s['words']
    base = a.out[:-len('.transcript.json')] if a.out and a.out.endswith('.transcript.json') else os.path.splitext(a.audio)[0]
    for s in segments: s.pop('heard', None)
    out = a.out or base + '.transcript.json'
    json.dump({'audio': os.path.basename(a.audio), 'duration': round(dur, 3), 'language': a.lang, 'method': method,
               'speech': [[round(x, 3), round(y, 3)] for x, y in segs], 'segments': segments, 'words': words},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(base + '.transcript.txt', 'w', encoding='utf-8') as f:
        for s in segments:
            f.write(f"[{s['t0']:7.2f} - {s['t1']:7.2f}] {s['text']}\n")
    with open(base + '.srt', 'w', encoding='utf-8') as f:
        for k, s in enumerate(segments, 1):
            f.write(f"{k}\n{fmt_srt(s['t0'])} --> {fmt_srt(s['t1'])}\n{s['text']}\n\n")
    print(f'-> {out}\n-> {base}.transcript.txt\n-> {base}.srt  ({method})')


if __name__ == '__main__':
    main()
