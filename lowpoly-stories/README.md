# Low-Poly Stories

**تعطيه صوتك وهو يحكي القصة، فيصنع لك فيديو ثلاثي الأبعاد بأسلوب Low-Poly.** يفرّغ الصوت إلى نص، ويقسّم القصة
إلى مشاهد مضبوطة على كلماتك، ويحرّك الشخصيات في أماكن مثل الطريق ليلًا والمقبرة والبيت المهجور والقرية والكهف،
ويضيف ترجمة كلمة بكلمة وأجواء صوتية. يُخرج حلقة يوتيوب 16:9 وShort عموديًا 9:16 من الملف نفسه.

**Give it a voice recording of a story and get a low-poly 3D animated video.** It transcribes the narration, times
scenes to the words, animates characters in faceted low-poly sets, and adds word-by-word captions, ambience and sound
effects. One episode file renders both a 16:9 YouTube episode and a 9:16 Short.

![Frames from the sample episode](engine/docs/preview.jpg)

## Quick start

Requirements: Node.js 18+, Python 3.9+, Google Chrome or Microsoft Edge.

```bash
cd engine
npm install
pip install -r requirements.txt
node render.mjs examples/sample/story.episode.js --sheet --scale 0.5                    # quick look at the sample

# with your own recording:
python tools/transcribe.py stories/my-story/story.mp3 --script stories/my-story/story.txt   # or without --script (Whisper)
node render.mjs stories/my-story/story.episode.js                                    # 16:9 episode with sound
node render.mjs stories/my-story/story.episode.js --format shorts --from 12 --to 58 --out short.mp4   # 9:16 Short
```

The sample in `engine/examples/sample/` has the transcript and the episode file but not the audio: put any narration
there as `story.wav`, or render it as it is (no voice, the captions still play).

- `tools/transcribe.py`: offline speech-to-text (Whisper via sherpa-onnx; the models download once from GitHub) with
  voice-activity detection. It writes a timed transcript (`.json`, `.txt`) and `.srt` subtitles. With `--script`, it
  places your exact text on your voice.
- `*.episode.js`: scenes timed to the narration. See [docs/episode-format.md](engine/docs/episode-format.md) and
  [docs/film-format.md](engine/docs/film-format.md).
- `skill/lowpoly-stories/SKILL.md`: the Claude skill. You send the audio, and Claude transcribes, directs the scenes and renders.
- `docs/guide-ar.pdf`: an illustrated Arabic guide.

## Use with Claude Code

افتح مجلد المستودع في Claude Code (`cd derb-horror-kit0` ثم `claude`)، فتُحمَّل الـSkill وحدها من
`.claude/skills/lowpoly-stories/`. ضع تسجيلك في `lowpoly-stories/engine/stories/<اسم-القصة>/` واطلب الفيديو. مجلد
`stories/` والفيديوهات لا تُرفع إلى GitHub.

- Open the repository folder in Claude Code (`cd derb-horror-kit0`, then `claude`): the skill loads from
  `.claude/skills/lowpoly-stories/`. Put your recording in `lowpoly-stories/engine/stories/<story>/` and ask for the
  video. `stories/` and rendered videos are not committed.
- To use it from any folder instead, copy `skill/lowpoly-stories/SKILL.md` and the `engine/` folder together into
  `~/.claude/skills/lowpoly-stories/` (Windows: `C:\Users\<you>\.claude\skills\lowpoly-stories\`).

## License

MIT. Dependencies (three.js, playwright-core, sherpa-onnx, the Cairo font, ffmpeg-static) and the Whisper models keep their own licenses.
