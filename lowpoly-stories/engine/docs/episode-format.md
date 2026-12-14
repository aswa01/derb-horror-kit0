# Episode file reference (`*.episode.js`)

An episode turns **one narration recording** into a video made of many short low-poly 3D **scenes**. Each scene is a small
film (set, cast, script, camera, graphics) whose times are **local** (0 = the start of the scene). The episode adds the
voice, the word-by-word captions from the transcript, global graphics and sounds. The film-level vocabulary (characters,
actions, gestures, emotions, camera shots, graphics, props) is in `film-format.md`; this file covers what is specific to episodes.

```js
export default {
  title: 'البئر الملعونة',
  format: 'youtube',              // youtube 1920x1080 (episode) | shorts 1080x1920 | square
  fps: 24,
  narration: 'story.mp3',         // the voice, mixed at full volume (path relative to this file)
  transcript: 'story.transcript.json',   // from tools/transcribe.py: captions + timing
  ambience: 'night',              // auto | night | wind | horror | drone | none  (ducked under the voice)
  music: 'music.mp3',             // optional bed, looped and ducked under the voice (musicVolume: 0.14)
  tail: 3,                        // seconds of picture after the voice ends
  cast: {                         // looks, defined once and reused in every scene
    ahmed: { skin: '#b07a55', hair: 'short', beard: 'stubble', top: 'jacket', topColor: '#3b4252', pants: '#2b2f36' },
    woman: { sex: 'f', hair: 'long', top: 'dress', topColor: '#e9eef2', skin: '#cfd6da', glow: '#cfe3ff' },
  },
  scenes: [
    { t: 0,   set: { type: 'road', time: 'night' },
      cast: { ahmed: { at: [0.6, -7], face: 0 } },               // who is in this scene, where, facing where
      script: [[0.2, 'ahmed', 'walk', { to: [0.6, 1.5] }]],     // local times
      camera: [[0, 'follow', { on: 'ahmed', frame: 'full', angle: 10 }]],
      graphics: [] },
    { t: 4.5, transition: 'fade', set: { ... }, cast: { ... }, script: [ ... ], camera: [ ... ] },
  ],
  graphics: [[0.3, 'title', { text: 'البئر الملعونة', sub: 'حكاية من الدرب المظلم' }]],   // global times
  sfx: [[9.9, 'step'], [28.85, 'boom']],                                                 // global times
  theme: { capHi: '#ff5a4a', accent: '#a11414', titleBg: '#7a1010' },                    // caption/graphics colors
  vignette: 0.5, grain: 0.07,
}
```

## Scenes

- A scene starts at `t` (seconds, in narration time) and lasts until the next scene's `t`. The last one lasts until the
  end of the voice plus `tail`.
- Start each scene at (or just before) the transcript segment it illustrates. One scene per sentence or beat (3-8 s) works well.
  Merge very short sentences, and split long ones (more than 10 s) into two shots.
- `cast` in a scene lists only the people visible in it, with `at` and `face`. Their looks come from the episode `cast`,
  and any field given here overrides it (for example a different `top` for a flashback).
- `set` takes everything from `film-format.md` plus `time`. Props with an `id` can be animated from the scene script.
- `transition: 'fade'` dips to black into this scene, and `fadeColor` changes the color. The default is a hard cut.
- `dof` (0-1) sets the background blur for this scene (episode default 0.6).
- Scenes are built only when the render reaches them, so episodes can be long.

## Low-poly sets and props

Sets: `road`, `field` (path, tall grass, a lonely house), `cemetery`, `oldhouse` (dark abandoned room), `cave`
(torches), `village`, `souk`, `street`, `room`, `forest`, `desert`, `studio`.
`time`: `day`, `dusk`, `sunset`, `night`. Night has moonlight, stars, fog and lit windows.

Horror props:
- `deadTree`, `grave`, `crow`, `coffin`, `grass`, `oldHouse` (`lit: true`);
- light sources: `candle`, `torch`, `campfire`;
- figures: `ghost` (floating white figure, `glow`, `opacity`) and `shadowFigure` (dark hooded figure with glowing `eyes`).

The props in `film-format.md` (well, lantern, chest…) are available too. Give a prop an `id` to `show` / `hide` / `move` /
`spin` it from the script. A `ghost` with an id floats gently.

Characters: everything in `film-format.md`, plus `glow: '#color'` for glowing eyes (possessed people, jinn) and
`eyeWhite` to darken the eyes.

## Speech inside scenes

The narrator's voice is the soundtrack. When the story quotes a character, make that character's mouth move with
`say` on the quoted words, with `caption: false` because the captions already show the narration. Take `t` and `dur`
from the transcript words: `[2.55, 'ahmed', 'say', 'من أنت؟', { dur: 0.75, caption: false, emotion: 'scared' }]`.

## Captions

Captions come from the transcript (one caption line per segment). The active word is colored with `theme.capHi`.
16:9 shows 5 words per caption page, smaller and lower; 9:16 shows 3 bigger words. Other options are `captionSize`,
`captionY` (0-1) and `captionWords`. Use `captions: false` to hide them. The `.srt` file next to the transcript can be uploaded to YouTube as subtitles.

## Rendering

```
node render.mjs story.episode.js --sheet --scale 0.5 --n 24          # quick check (contact sheet)
node render.mjs story.episode.js                                      # 16:9 episode with sound
node render.mjs story.episode.js --format shorts --from 12 --to 58 --out "short.mp4"   # vertical Short
```

The same file renders both formats: the camera reframes for 9:16 by itself. The Short should start on a strong moment
and end on a cliffhanger, plus a `lowerThird` such as «الحلقة كاملة على القناة».

Speed:
- On a GPU (your PC with Claude Code) a 15-minute episode takes minutes.
- In a cloud sandbox without a GPU it runs at about 2 frames/s at 1080p, or about 7 frames/s with `--scale 0.5`.
- For long episodes in the cloud, render 720p (`--scale 0.667`) in parts with `--from/--to`, then join them with ffmpeg concat.

Other flags:
- `--no-ambience`, `--no-music`, `--no-sfx` and `--no-narration` drop parts of the sound;
- `--no-dof` skips the blur pass;
- `--crf 20` gives smaller files.
