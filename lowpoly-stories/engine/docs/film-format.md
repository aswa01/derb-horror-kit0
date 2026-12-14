# Film file reference (`*.film.js`) — also the vocabulary used inside episode scenes

A film is one JavaScript module that exports a plain object. Everything is data: characters, what they do and when, the
camera, and the 2D motion graphics. Times are in **seconds**, positions in **meters**, angles in **degrees**.

```js
export default {
  title: 'كنز جدي',            // used for the output file name and the random seed
  format: 'shorts',            // shorts | reel | tiktok (1080x1920), youtube (1920x1080), square (1080x1080)
  fps: 30,
  duration: 24,                // optional; default = end of the last event + 1 s
  set: { type: 'village', time: 'day', props: [ ... ] },
  cast: { anas: { ... }, jeddi: { ... } },
  script: [ [t, who, action, params], ... ],
  camera: [ [t, shot, params], ... ],
  graphics: [ [t, type, params], ... ],
  sfx: [ [t, name], ... ],     // extra sound effects (graphics, footsteps and jumps already make sounds)
  music: 'music.mp3', musicVolume: 0.25,   // optional, path relative to the film file
  captions: 'shorts',          // big word-by-word captions, or false to hide them
  dof: 1,                      // background blur strength multiplier (0 or false = everything sharp)
}
```

## World layout

- The ground is the XZ plane, Y is up. `at: [x, z]` places things on the ground.
- The "audience side" is **+Z**: group shots look from +Z toward -Z, and `face: 0` means facing the audience.
- `face` / yaw: 0 = toward +Z, 90 = toward +X, -90 = toward -X, 180 = away from the audience.
- Keep the action within about 6 m of the origin; set dressing (houses, palms, trees) is placed around it.

## The look

Faceted **low-poly 3D**: every surface is made of few flat-shaded polygons with simple colors, soft shadows and a
filmic tone curve. Night sets get moonlight, stars and fog. Close-ups softly blur the background (depth of field):
change it per shot with `dof: 0..1`, for the whole film with `dof: 0.5` or `dof: false`, or set `dofRange`.
Long stories are written as **episodes** (many scenes timed to a narration): see `episode-format.md`.

## Cast

```js
cast: {
  anas: { at: [-2.6, 2.4], face: 80, skin: '#c68e6a', hair: 'short', beard: 'stubble', top: 'tshirt', topColor: '#c0392b', pants: '#2b3a55' },
}
```

| field | values |
|---|---|
| `at`, `face` | start position `[x, z]` and facing in degrees |
| `height` | meters, default 1.75 (child 1.2) |
| `build` | `slim` \| `normal` \| `heavy` |
| `age` | `adult` \| `old` (white hair, slight stoop) \| `child` |
| `sex` | `m` \| `f` |
| `head` | head size multiplier (1 = default) |
| `skin`, `eyes` | colors |
| `hair` | `short` \| `buzz` \| `bald` \| `long` \| `bun` \| `ponytail` \| `curly` \| `afro` |
| `hairColor`, `beardColor`, `browColor` | colors |
| `beard` | `none` \| `stubble` \| `full` \| `goatee` \| `mustache` |
| `top` | `tshirt` \| `shirt` \| `long` \| `jacket` \| `hoodie` \| `vest` \| `robe` (djellaba) \| `dress` |
| `topColor`, `top2Color` (jacket lining / shirt detail), `pants`, `shoes` | colors |
| `hat` | `none` \| `fez` \| `turban` \| `cap` \| `hood` \| `hijab` |
| `hatColor`, `glasses: true`, `glassesColor` | |
| `hidden: true` | starts invisible (use the `show` action) |

## Script actions

Each entry is `[time, who, action, params]` (or an object `{ t, who, do, ...params }`).
For `say`, the text can be the 4th element: `[3.2, 'anas', 'say', 'السلام عليكم', { emotion: 'happy' }]`.

### Moving

| action | params |
|---|---|
| `walk` | `to: [x, z]` or `path: [[x,z], [x,z], ...]`, `speed` (m/s, default 1.25), `face` / `faceTo` (degrees, a name, or `[x,z]`) to turn after arriving, `lead: 'L'\|'R'` |
| `run` | same as walk, default speed 3 m/s, arms pump |
| `turn` | `to`: degrees, a character name, `[x, z]`, `'camera'` (= face the audience) or `'back'`; `dur` optional |
| `place` | `at: [x, z]`, `face`: teleport (for scene changes) |
| `jump` | `height` (m, default 0.45), `dur` (s, default 1) |
| `sit` / `crouch` / `stand` | `dur`. `sit` lowers the hips ~0.37 m behind the feet: put a `chair` prop there |
| `hide` / `show` | visibility |

Walking uses a footstep planner: feet stay planted, heel-strike and toe-off are animated, and big direction changes turn
in place first. Movements of one character never overlap: a new walk starts after the previous one ends.

### Gestures (upper body)

`[t, who, gesture, { dur, hand: 'R'|'L', at }]`. Default durations are about 1.5-2.5 s; gestures blend in and out.

| gesture | what it looks like |
|---|---|
| `wave` | hand raised, waving |
| `point` | points with the index finger at `at` (`[x,y,z]` or `'name'` / `'name.hand'`) |
| `reach` | reaches toward `at` with an open hand |
| `talk` | small explanatory hand beats (added automatically while speaking) |
| `palmsUp` | "what?" / explaining, palms up |
| `shrug` | shoulders up, palms up, head tilt |
| `handsHips`, `armsCross` | stances |
| `think` | hand on chin, eyes up |
| `facepalm` | hand on face |
| `headScratch` | scratches the head, confused |
| `celebrate`, `fistPump`, `victory` | joy |
| `clap` | claps |
| `scared` | hands up in front of the face, leaning back |
| `cry` | hands on face, shaking |
| `angryFist` | shakes a fist |
| `holdOut` | offers something with both hands |
| `phone` (looks at a phone in the hand), `call` (phone at the ear), `heart` (hand on chest), `stop`, `hush` |
| `nod`, `shake` (head no), `bow`, `lookAround`, `laugh` |

### Face and speech

| action | params |
|---|---|
| `say` | text (Arabic/Darija or any language), `dur` (auto from the text if omitted), `emotion`, `gesture` (`false` to disable the automatic talking hands, or a gesture name; `at` for `point`), `to` (who they talk to), `audio` (a voice file: the mouth then follows its loudness and the file is mixed into the video), `caption: false` |
| `emotion` | `is`: `neutral` `happy` `laugh` `sad` `angry` `surprised` `scared` `thinking` `disgust` `smirk` `tired` `confident` `shocked`; `dur` (omit to keep it), `amount` (0-1) |
| `lookAt` | `target`: a name, `'name.hand'`, `[x,y,z]`, `[x,z]`, `'camera'` (looks into the lens), `null` (free idle glances), `'auto'` (default: look at whoever speaks) |

Blinking, breathing, idle sway and eye darts are automatic.

### Holding and props

| action | params |
|---|---|
| `hold` | `prop` (any prop type, e.g. `phone`, `cup`, `teaGlass`, `book`, `sword`, `lantern`, `key`, `coin`, `bag`), `hand`, `scale` |
| `drop` / `release` | stops holding (`prop` to choose which) |

Props with an `id` in `set.props` can be animated with `[t, id, action, params]`:
`open` / `close` (chest lid), `move` `{ to: [x,z], y, dur }`, `spin` `{ speed }`, `hide`, `show`.

## Sets

`set: 'studio'` or `set: { type, time, props, ... }`

| type | description |
|---|---|
| `studio` | infinite cyclorama; `color` |
| `street` | sidewalk, road, building facades, street lamps, trees |
| `room` | interior: walls, window, sofa, rug, plant, lamp; `wall`, `floor` colors, `furnish: false` |
| `village` | Moroccan earth houses with crenellations and arched doors, palms, well, pots, Atlas mountains |
| `souk` | like village with market stalls |
| `desert` | dunes, rocks, palms, a camel (`camel: false` to remove) |
| `forest` | grass, trees, bushes, rocks |
| `night-street` | street at night |

`time`: `day` \| `sunset` \| `night`. Other options: `sky: [top, bottom]`, `ground`, `fog: [near, far] | false`, `light`, `ambient`.

Props: `{ type, at: [x, z], rot, scale, color, id, y, ... }`. Types: table, chair, stool, sofa, box, crate, chest (`open: true`),
phone, cup, teaGlass, teapot, lantern, tree, palm, bush, rock, cactus, car, bench, lamp (`on: true`), sign (`text`),
ball, book, sword, bag, pot, well, door, fence, bed, tv, laptop, plant, rug, stall, coin, key, camel, moon.

## Camera

`[t, shot, params]` - each shot lasts until the next one (hard cut), or blends with `blend: seconds`.

| shot | framing |
|---|---|
| `extreme` | eyes |
| `closeup` | head and shoulders |
| `medium` | waist up |
| `cowboy` | mid-thigh up |
| `full` | whole body |
| `follow` | tracks a moving character (`frame: 'full'|'medium'`) |
| `twoShot` | two characters, camera across the line between them (`side: 'other'` for the reverse) |
| `ots` | over the shoulder of `from` looking at `on` (`side: 'left'|'right'`) |
| `wide` | everyone, from the audience side |
| `establish` | wide and high, opening shot |
| `top` | from above |
| `static` | `pos: [x,y,z]`, `look: [x,y,z]` or `'name.part'`, `fov` |

Common params: `on` (a name, a list of names, or `'all'`), `dof` (background blur 0-1 for this shot), `angle` (degrees around the subject: 0 = in front of the face,
positive = toward the subject's left), `world` (absolute direction instead), `height` (+ meters up, negative = low angle),
`level: 'low'|'high'`, `fov`, `dutch` (roll degrees), `shake` (0-1 handheld), `offset` (sideways meters), `lock: true`
(do not follow movement), `move` with `amount`:

`pushIn`, `pullOut`, `orbit` (degrees), `dollyLeft`, `dollyRight`, `craneUp`, `craneDown`, `zoomIn`, `zoomOut`, `tiltUp`, `tiltDown`.

Camera effects (do not cut): `[t, 'shake', { amount, dur }]` (impact shake + thud), `[t, 'punch', { amount: 1.15, dur }]` (quick zoom-in).
Single-subject shots are aimed at where the face looks; the camera never enters buildings.

## Motion graphics

`[t, type, params]`, all with `dur`. Anchors (`on`, `to`) can be `'name'` (head), `'name.top'`, `'name.face'`,
`'name.chest'`, `'name.handR'`, `'name.feet'`, a prop id, a world point `[x,y,z]`, or a screen point `[0..1, 0..1]`.

| type | params |
|---|---|
| `title` | `text`, `sub`, `at: 'top'|'center'|'bottom'|[x,y]`, `size`, `color`, `bg`, `tilt` |
| `caption` | `text`, `who` (manual caption; spoken lines already get captions) |
| `label` | `on`, `text`, `side` - name tag with a leader line |
| `arrow` | `to`, `from: [x,y]` (screen), `label`, `color`, `bend`, `width` |
| `circle` | `on`, `r`, `color` - hand-drawn circle |
| `icon` | `on` or `at: [x,y]`, `emoji` (😱 ❗ ❤️ 💡 💰 🔥 ⭐ 🤦 ...), `size`, `dx`, `dy` |
| `counter` | `from`, `to`, `prefix`, `suffix`, `label`, `decimals`, `arabicDigits: true`, `at: [x,y]`, `count` (seconds) |
| `lowerThird` | `text`, `sub` |
| `slam` | `text` - huge word slamming in (pair with a camera `shake`) |
| `box` | `text`, `at: [x,y]` - fact card |
| `image` | `src` (relative to the film), `at`, `w` |
| `flash` | `color` |
| `fade` | `dir: 'in'|'out'`, `color` |

Film-level: `progress: true` (top progress bar), `letterbox: true`, `vignette: false`, `theme: { accent, capHi, ... }`,
`captionSize` (fraction of the frame width, default 0.085), `captionY` (0-1), `captionWords` (words per caption page).

## Sound

Every graphic makes a fitting sound (title whoosh, icon pop, counter ticks and ding, slam boom, flash hit), footsteps
and jumps make sounds, and camera shakes thud. Extra sounds: `sfx: [[t, name], ...]` with
`whoosh swish pop click tick ding boom thud hit step stepRun riser magic cash gasp heartbeat`.
Disable a graphic's sound with `sfx: false`, all footsteps with `footsteps: false`, everything with `--no-sfx`.
Voices: `say` with `audio: 'voices/line1.wav'` (lip-sync follows the file). Music: `music: 'track.mp3'`.

## Command line

```
node render.mjs film.film.js [--format shorts|youtube|square]
                             [--out out.mp4] [--sheet [--n 12]] [--frame 120]
                             [--scale 0.5] [--from 2 --to 6] [--fps 30]
                             [--no-sfx] [--no-dof] [--music file] [--gpu|--no-gpu] [--crf 18] [--preset veryfast]
```

`--sheet` writes a contact sheet JPEG (fast, use it to check framing before a full render). `--scale 0.5` renders
at half size for drafts.
