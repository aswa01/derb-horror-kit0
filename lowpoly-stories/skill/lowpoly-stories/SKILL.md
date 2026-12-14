---
name: lowpoly-stories
description: Turn a voice recording of a story (Arabic/Darija or any language) into a low-poly 3D animated video, as a 16:9 YouTube episode and/or a 9:16 Short. It transcribes the audio, times scenes to the words, animates the characters in faceted low-poly sets (horror nights, villages, roads, cemeteries…), and adds word-by-word captions and sound. Use when the user sends narration audio and wants a 3D low-poly story video.
---

# Low-Poly Stories

The user sends **only the audio** of a story they recorded, and optionally its text. You return a finished low-poly 3D
video in which the scenes follow the narration, with word-by-word captions, ambience and effects. It works for horror
episodes (5-15 min, 16:9) and for Shorts (9:16, under 60 s).

The engine is in `engine/` next to this file (in the derb-horror-kit0 repository: `lowpoly-stories/engine/`). References:
- `engine/docs/episode-format.md`: the episode file (scenes timed to the voice), sets, props, rendering, speed. Read it first.
- `engine/docs/film-format.md`: characters, actions, gestures, emotions, camera shots, graphics.
- `engine/examples/sample/`: a complete example made from a 33 s narration (audio, transcript, episode file).

## 1. Setup (once per machine or session)

1. Copy the engine to a working folder; never edit the skill's own copy.
   - Linux/macOS: `cp -r <skill-dir>/engine ./lowpoly && cd lowpoly`
   - Windows: `Copy-Item -Recurse <skill-dir>\engine .\lowpoly`
2. Run `npm install`. It installs three.js, playwright-core, the Cairo Arabic font and ffmpeg.
3. Run `pip install sherpa-onnx numpy`. This is the offline speech-to-text; on Linux add `--break-system-packages` if pip asks.
   The Whisper and voice-detection models download once from the sherpa-onnx GitHub releases into `~/.lowpoly-stories/models`.
4. You need Chrome or Edge. If neither is installed, run `npx playwright-core install chromium`.
5. Check: `node render.mjs examples/sample/story.episode.js --sheet --scale 0.5` writes a JPEG.

## 2. Transcribe the voice

Put the audio (mp3, wav, m4a, ogg/opus voice notes…) in a folder for this story, e.g. `stories/<slug>/`.

- **If the story text exists**, because the user gave it or it was written earlier, save it as `story.txt` and run
  `python tools/transcribe.py stories/<slug>/story.mp3 --script stories/<slug>/story.txt`.
  The text is placed exactly on the voice, so the captions are correct.
- **If there is only audio**, run `python tools/transcribe.py stories/<slug>/story.mp3` (Whisper `small` by default).
  Darija is hard for speech recognition. Read `story.transcript.txt`, fix wrong words by meaning, keeping every
  `[start - end]`, then rebuild the timings with `python tools/transcribe.py --from-txt stories/<slug>/story.transcript.txt`.
  On a strong PC, `--model medium` or `--model turbo` is more accurate.

Outputs:
- `story.transcript.json`: segments and words with times, used by the episode;
- `story.transcript.txt`: easy to read;
- `story.srt`: YouTube subtitles.

## 3. Direct the story (the creative part: you do it)

Read `story.transcript.txt` from start to end and make a scene list. Each line becomes a scene that starts at the
segment's start time. Merge very short lines and split lines longer than ~10 s. For every scene decide:

- **set and time of day.** Horror is mostly `night`. Keep the same place until the story moves.
- **who is visible** and where. Define each character's look once in the episode `cast`, so they look the same in every scene.
- **what they do**, matching the words exactly:
  - walking → `walk`;
  - fear → `emotion scared` or `scared`;
  - he turned → `turn`;
  - he saw her → `lookAt`, then `emotion shocked`;
  - she vanished → `hide` with a `flash` and a `boom`.
- **the shot.** Vary it every scene:
  - `establish` / `wide` to open a place;
  - `follow` for walking;
  - `closeup` for reactions;
  - `twoShot` / `ots` for encounters;
  - `static` for reveals.

  Use `rel: 'body'` on close-ups when the character is looking around.
- **effects, sparingly:**
  - a `title` at the start;
  - `circle` / `arrow` on key things;
  - `sfx` on key beats: `step`, `boom`, `riser` before a reveal, `heartbeat`, `whoosh`, `gasp`;
  - a closing `lowerThird` (e.g. «اشترك في القناة»).

Pick the episode title yourself from the story, unless the user gives one. Quoted lines get a `say` with `caption: false`
so the character's mouth moves on the quoted words (see the reference).

Write `stories/<slug>/story.episode.js`, using `examples/sample/story.episode.js` as the model.

## 4. Check, then render

1. Run `node render.mjs stories/<slug>/story.episode.js --sheet --scale 0.5 --n 24` and look at the image. Check that:
   - faces are visible in close-ups;
   - nobody is cut off;
   - the action matches the words in the captions;
   - nothing blocks the camera;
   - it is not too dark.

   Fix and repeat.
2. Episode (16:9): `node render.mjs stories/<slug>/story.episode.js --out "stories/<slug>/<title>.mp4"`.
3. Short (9:16): `node render.mjs stories/<slug>/story.episode.js --format shorts --from <a> --to <b> --out "stories/<slug>/<title> short.mp4"`.
   Choose a gripping 30-58 s stretch that starts on a hook, and add a closing `lowerThird` such as «الحلقة كاملة على القناة» if needed.

Speed:
- With a GPU (Claude Code on the user's PC), a 15-min episode takes minutes.
- In a cloud sandbox without a GPU it is about 2 frames/s at 1080p. Shorts are fine there.
- Long episodes in the cloud:
  - tell the user the expected time first;
  - render at 720p (`--scale 0.667`) in parts with `--from/--to`, then join the parts with ffmpeg concat;
  - or suggest rendering on the PC.

## 5. Deliver

Give the MP4(s) and the `.srt`. Say in one line which scenes or shots can be tweaked if they want changes.
Re-rendering only one part is cheap with `--from/--to`.

## Troubleshooting

- Captions out of sync: check the `[times]` in `story.transcript.txt`, fix them, then run `--from-txt`.
- `pip install sherpa-onnx` fails for your Python version: use Python 3.10-3.12.
- Model download blocked: the models live on github.com/k2-fsa/sherpa-onnx/releases (`asr-models`); download them manually into `~/.lowpoly-stories/models`.
- Too dark: use `time: 'dusk'` instead of `night`, or lower `vignette`.
- Arabic text shows boxes: `npm install` did not finish (`node_modules/@fontsource/cairo`).
